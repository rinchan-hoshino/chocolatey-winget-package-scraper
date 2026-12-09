from __future__ import annotations

import asyncio
import urllib.parse
from typing import Any

import httpx

from .models import USER_AGENT, clean_summary, parse_tags, utc_now_iso

WINGET_BASE_URL = "https://api.winget.run/v2/packages"
WINGET_HEADERS = {
    "Accept": "application/json",
    "User-Agent": USER_AGENT,
}


def _non_empty(val: Any) -> str | None:
    if val is None:
        return None
    s = str(val).strip()
    return s if s else None


def normalize_winget_package(raw: dict[str, Any], scraped_at: str | None = None) -> dict[str, Any] | None:
    """Normalize a single api.winget.run package object into the unified schema."""
    package_id = _non_empty(raw.get("Id"))
    if not package_id:
        return None

    latest = raw.get("Latest") or {}
    versions = raw.get("Versions") or []
    version = str(versions[0]).strip() if versions else ""
    title = _non_empty(latest.get("Name")) or package_id
    publisher = _non_empty(latest.get("Publisher")) or ""
    summary = clean_summary(latest.get("Description"))
    license_url = _non_empty(latest.get("LicenseUrl"))
    license_name = _non_empty(latest.get("License")) or license_url
    homepage = _non_empty(latest.get("Homepage"))
    tags = parse_tags(latest.get("Tags"))
    published_at = _non_empty(raw.get("CreatedAt")) or _non_empty(raw.get("createdAt"))
    updated_at = _non_empty(raw.get("UpdatedAt")) or _non_empty(raw.get("updatedAt"))

    return {
        "source": "winget",
        "packageId": package_id,
        "title": title,
        "version": version,
        "publisher": publisher,
        "summary": summary,
        "downloadCount": None,
        "versionDownloadCount": None,
        "isApproved": None,
        "isPrerelease": None,
        "scanStatus": None,
        "validationStatus": None,
        "license": license_name,
        "licenseUrl": license_url,
        "homepage": homepage,
        "packageUrl": f"https://winget.run/pkg/{urllib.parse.quote(package_id)}",
        "tags": tags,
        "dependencies": [],
        "dependencyCount": 0,
        "packageSizeBytes": None,
        "packageHash": None,
        "publishedAt": published_at,
        "updatedAt": updated_at,
        "scrapedAt": scraped_at or utc_now_iso(),
        "sourceMeta": {
            "versionCount": len(versions),
            "iconUrl": _non_empty(raw.get("IconUrl")),
        },
    }


def sort_winget_items(items: list[dict[str, Any]], sort_by: str) -> list[dict[str, Any]]:
    """Stably sort Winget items within the fetched window."""
    if sort_by == "recent":
        return sorted(
            items,
            key=lambda x: (x.get("updatedAt") or "", x.get("packageId", "").lower()),
            reverse=True,
        )
    if sort_by == "name":
        return sorted(
            items,
            key=lambda x: ((x.get("title") or "").lower(), (x.get("packageId") or "").lower()),
        )
    return list(items)


async def _get_with_retry(
    client: httpx.AsyncClient,
    url: str,
    params: dict[str, Any],
    retries: int = 3,
) -> httpx.Response:
    last_exc: Exception | None = None
    for attempt in range(retries):
        try:
            resp = await client.get(url, params=params, headers=WINGET_HEADERS)
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                await asyncio.sleep(1.0 * (2**attempt))
                continue
            resp.raise_for_status()
            return resp
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            last_exc = exc
            if attempt < retries - 1:
                await asyncio.sleep(1.0 * (2**attempt))
                continue
            raise
    if last_exc:
        raise last_exc
    raise RuntimeError("Unexpected retry loop exit")


async def fetch_winget_packages(
    client: httpx.AsyncClient,
    *,
    limit: int,
    search_query: str = "",
    sort_by: str = "downloads",
) -> list[dict[str, Any]]:
    """Fetch up to `limit` normalized packages from api.winget.run/v2/packages."""
    if limit <= 0:
        return []

    query_clean = (search_query or "").strip()
    # When sorting a search result window, fetch a slightly wider window (up to 100) for better ordering.
    fetch_target = limit
    if query_clean and sort_by in ("recent", "name"):
        fetch_target = min(max(limit, 50), 200)

    collected: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    scraped_at = utc_now_iso()
    page = 0
    page_size = min(100, max(fetch_target, 20))

    while len(collected) < fetch_target:
        params: dict[str, Any] = {
            "take": page_size,
            "page": page,
        }
        if query_clean:
            params["query"] = query_clean
            params["ensureContains"] = "true"

        resp = await _get_with_retry(client, WINGET_BASE_URL, params)
        payload = resp.json()
        packages = payload.get("Packages") or []
        if not packages:
            break

        for raw in packages:
            norm = normalize_winget_package(raw, scraped_at=scraped_at)
            if not norm:
                continue
            key = norm["packageId"].lower()
            if key in seen_ids:
                continue
            seen_ids.add(key)
            collected.append(norm)
            if len(collected) >= fetch_target:
                break

        total = payload.get("Total")
        if len(packages) < page_size or (isinstance(total, int) and (page + 1) * page_size >= total):
            break
        page += 1

    sorted_items = sort_winget_items(collected, sort_by)
    return sorted_items[:limit]
