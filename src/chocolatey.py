from __future__ import annotations

import asyncio
import re
import urllib.parse
import xml.etree.ElementTree as ET
from typing import Any

import httpx

from .models import USER_AGENT, clean_summary, parse_dependencies, parse_tags, utc_now_iso

CHOCO_BASE_URL = "https://community.chocolatey.org/api/v2"
CHOCO_HEADERS = {
    "Accept": "application/atom+xml, application/xml",
    "User-Agent": USER_AGENT,
}

ATOM_NS = {
    "a": "http://www.w3.org/2005/Atom",
    "m": "http://schemas.microsoft.com/ado/2007/08/dataservices/metadata",
    "d": "http://schemas.microsoft.com/ado/2007/08/dataservices",
}

_ENTRY_ID_RE = re.compile(r"Packages\(Id='([^']+)'")

_ORDERBY_MAP = {
    "downloads": "DownloadCount desc",
    "recent": "Published desc",
    "name": "Id asc",
}


def _to_int(val: str | None) -> int | None:
    if val is None or val == "":
        return None
    try:
        return int(val)
    except ValueError:
        return None


def _to_bool(val: str | None) -> bool | None:
    if val is None or val == "":
        return None
    lower = val.strip().lower()
    if lower == "true":
        return True
    if lower == "false":
        return False
    return None


def _non_empty(val: str | None) -> str | None:
    if val is None:
        return None
    stripped = val.strip()
    return stripped if stripped else None


def build_chocolatey_url(
    search_query: str = "",
    sort_by: str = "downloads",
    only_approved: bool = False,
    scan_status_filter: str = "all",
    include_prerelease: bool = False,
    top: int = 100,
) -> str:
    """Build a Chocolatey OData v2 URL with strict %20 space encoding."""
    filters: list[str] = [
        "IsAbsoluteLatestVersion eq true" if include_prerelease else "IsLatestVersion eq true"
    ]
    if only_approved:
        filters.append("IsApproved eq true")
    if scan_status_filter and scan_status_filter != "all":
        safe_status = scan_status_filter.replace("'", "''")
        filters.append(f"PackageScanStatus eq '{safe_status}'")

    orderby = _ORDERBY_MAP.get(sort_by, "DownloadCount desc")
    page_size = max(1, min(int(top), 100))

    params: dict[str, str] = {
        "$filter": " and ".join(filters),
        "$orderby": orderby,
        "$top": str(page_size),
    }

    query_clean = (search_query or "").strip()
    if query_clean:
        escaped_q = query_clean.replace("'", "''")
        params = {
            "searchTerm": f"'{escaped_q}'",
            "targetFramework": "''",
            "includePrerelease": "true" if include_prerelease else "false",
            **params,
        }
        endpoint = f"{CHOCO_BASE_URL}/Search()"
    else:
        endpoint = f"{CHOCO_BASE_URL}/Packages()"

    # Chocolatey OData v2 rejects '+' in $orderby/$filter with HTTP 406; use %20.
    encoded = urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
    return f"{endpoint}?{encoded}"


def parse_chocolatey_feed(
    xml_text: str,
    scraped_at: str | None = None,
) -> tuple[list[dict[str, Any]], str | None]:
    """Parse a Chocolatey OData v2 Atom XML feed into unified records and optional next URL."""
    ts = scraped_at or utc_now_iso()
    root = ET.fromstring(xml_text)

    next_url: str | None = None
    for link in root.findall("a:link", ATOM_NS):
        if link.attrib.get("rel") == "next":
            href = link.attrib.get("href", "").strip()
            if href:
                next_url = urllib.parse.urljoin(f"{CHOCO_BASE_URL}/", href)
                break

    items: list[dict[str, Any]] = []
    for entry in root.findall("a:entry", ATOM_NS):
        props = entry.find("m:properties", ATOM_NS)
        if props is None:
            continue

        def prop(name: str) -> str | None:
            el = props.find(f"d:{name}", ATOM_NS)
            if el is None or el.text is None:
                return None
            return el.text

        package_id = _non_empty(entry.findtext("a:title", default="", namespaces=ATOM_NS))
        if not package_id:
            package_id = _non_empty(prop("Id"))
        if not package_id:
            raw_entry_id = entry.findtext("a:id", default="", namespaces=ATOM_NS)
            m = _ENTRY_ID_RE.search(raw_entry_id)
            if m:
                package_id = m.group(1)
        if not package_id:
            continue

        version = _non_empty(prop("Version")) or ""
        title = _non_empty(prop("Title")) or package_id

        author_name = _non_empty(
            entry.findtext("a:author/a:name", default="", namespaces=ATOM_NS)
        )
        publisher = (
            author_name
            or _non_empty(prop("Authors"))
            or _non_empty(prop("Owners"))
            or ""
        )

        raw_summary = (
            _non_empty(entry.findtext("a:summary", default="", namespaces=ATOM_NS))
            or _non_empty(prop("Summary"))
            or _non_empty(prop("Description"))
        )
        summary = clean_summary(raw_summary)

        license_url = _non_empty(prop("LicenseUrl"))
        deps = parse_dependencies(prop("Dependencies"))
        tags = parse_tags(prop("Tags"))

        pkg_url = (
            f"https://community.chocolatey.org/packages/{urllib.parse.quote(package_id)}/{urllib.parse.quote(version)}"
            if version
            else f"https://community.chocolatey.org/packages/{urllib.parse.quote(package_id)}"
        )

        updated_at = _non_empty(
            entry.findtext("a:updated", default="", namespaces=ATOM_NS)
        ) or _non_empty(prop("LastUpdated"))

        record: dict[str, Any] = {
            "source": "chocolatey",
            "packageId": package_id,
            "title": title,
            "version": version,
            "publisher": publisher,
            "summary": summary,
            "downloadCount": _to_int(prop("DownloadCount")),
            "versionDownloadCount": _to_int(prop("VersionDownloadCount")),
            "isApproved": _to_bool(prop("IsApproved")),
            "isPrerelease": _to_bool(prop("IsPrerelease")),
            "scanStatus": _non_empty(prop("PackageScanStatus")),
            "validationStatus": _non_empty(prop("PackageValidationResultStatus")),
            "license": license_url,
            "licenseUrl": license_url,
            "homepage": _non_empty(prop("ProjectUrl")),
            "packageUrl": pkg_url,
            "tags": tags,
            "dependencies": deps,
            "dependencyCount": len(deps),
            "packageSizeBytes": _to_int(prop("PackageSize")),
            "packageHash": _non_empty(prop("PackageHash")),
            "publishedAt": _non_empty(prop("Published")),
            "updatedAt": updated_at,
            "scrapedAt": ts,
            "sourceMeta": {
                "packageStatus": _non_empty(prop("PackageStatus")),
                "packageHashAlgorithm": _non_empty(prop("PackageHashAlgorithm")),
                "packageScanResultDate": _non_empty(prop("PackageScanResultDate")),
                "owners": _non_empty(prop("Owners")),
                "projectSourceUrl": _non_empty(prop("ProjectSourceUrl")),
                "packageSourceUrl": _non_empty(prop("PackageSourceUrl")),
                "docsUrl": _non_empty(prop("DocsUrl")),
                "bugTrackerUrl": _non_empty(prop("BugTrackerUrl")),
            },
        }
        items.append(record)

    return items, next_url


async def _get_with_retry(client: httpx.AsyncClient, url: str, retries: int = 3) -> httpx.Response:
    last_exc: Exception | None = None
    for attempt in range(retries):
        try:
            resp = await client.get(url, headers=CHOCO_HEADERS)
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


async def fetch_chocolatey_packages(
    client: httpx.AsyncClient,
    *,
    limit: int,
    search_query: str = "",
    sort_by: str = "downloads",
    only_approved: bool = False,
    scan_status_filter: str = "all",
    include_prerelease: bool = False,
) -> list[dict[str, Any]]:
    """Fetch up to `limit` normalized packages from Chocolatey OData v2."""
    if limit <= 0:
        return []

    page_size = min(100, max(limit, 20))
    next_url: str | None = build_chocolatey_url(
        search_query=search_query,
        sort_by=sort_by,
        only_approved=only_approved,
        scan_status_filter=scan_status_filter,
        include_prerelease=include_prerelease,
        top=page_size,
    )

    collected: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str]] = set()
    scraped_at = utc_now_iso()
    max_pages = max(3, (limit // 20) + 5)

    for _ in range(max_pages):
        if not next_url or len(collected) >= limit:
            break
        resp = await _get_with_retry(client, next_url)
        page_items, next_url = parse_chocolatey_feed(resp.text, scraped_at=scraped_at)
        if not page_items:
            break

        for item in page_items:
            # Local guard for strict compliance with filters
            if only_approved and item.get("isApproved") is not True:
                continue
            if scan_status_filter != "all" and item.get("scanStatus") != scan_status_filter:
                continue
            key = (item["packageId"].lower(), item["version"])
            if key in seen_keys:
                continue
            seen_keys.add(key)
            collected.append(item)
            if len(collected) >= limit:
                break

    return collected[:limit]
