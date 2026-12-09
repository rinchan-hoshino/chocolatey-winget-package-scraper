from __future__ import annotations

import asyncio
from typing import Any

import httpx
from apify import Actor

from .chocolatey import fetch_chocolatey_packages
from .models import allocate_initial_quotas, merge_with_backfill, utc_now_iso
from .winget import fetch_winget_packages

VALID_SOURCES = {"both", "chocolatey", "winget"}
VALID_SORTS = {"downloads", "recent", "name"}
VALID_SCAN_FILTERS = {"all", "NotFlagged", "Flagged", "Exempted", "Unknown"}


async def run_scraper(actor_input: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Execute scraping according to validated actor input and return (items, run_summary)."""
    source = str(actor_input.get("source") or "both").strip().lower()
    if source not in VALID_SOURCES:
        source = "both"

    search_query = str(actor_input.get("searchQuery") or "").strip()

    sort_by = str(actor_input.get("sortBy") or "downloads").strip().lower()
    if sort_by not in VALID_SORTS:
        sort_by = "downloads"

    only_approved = bool(actor_input.get("onlyApproved", False))

    scan_status_filter = str(actor_input.get("scanStatusFilter") or "all").strip()
    if scan_status_filter not in VALID_SCAN_FILTERS:
        scan_status_filter = "all"

    include_prerelease = bool(actor_input.get("includePrerelease", False))

    try:
        max_items = int(actor_input.get("maxItems", 30))
    except (TypeError, ValueError):
        max_items = 30
    max_items = max(1, min(max_items, 2000))

    choco_quota, winget_quota = allocate_initial_quotas(
        max_items=max_items,
        source=source,
        scan_status_filter=scan_status_filter,
    )

    choco_items: list[dict[str, Any]] = []
    winget_items: list[dict[str, Any]] = []
    errors: list[str] = []

    timeout = httpx.Timeout(25.0, connect=10.0)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        tasks: list[tuple[str, Any]] = []
        if choco_quota > 0:
            tasks.append(
                (
                    "chocolatey",
                    fetch_chocolatey_packages(
                        client,
                        limit=choco_quota,
                        search_query=search_query,
                        sort_by=sort_by,
                        only_approved=only_approved,
                        scan_status_filter=scan_status_filter,
                        include_prerelease=include_prerelease,
                    ),
                )
            )
        if winget_quota > 0:
            tasks.append(
                (
                    "winget",
                    fetch_winget_packages(
                        client,
                        limit=winget_quota,
                        search_query=search_query,
                        sort_by=sort_by,
                    ),
                )
            )

        if tasks:
            results = await asyncio.gather(*(t[1] for t in tasks), return_exceptions=True)
            for (name, _), res in zip(tasks, results):
                if isinstance(res, Exception):
                    errors.append(f"{name}: {type(res).__name__}: {res}")
                elif name == "chocolatey":
                    choco_items = res
                else:
                    winget_items = res

        # Shortfall backfill when source == "both" and one catalog returned fewer than its quota
        if source == "both" and scan_status_filter == "all":
            choco_shortfall = choco_quota - len(choco_items)
            winget_shortfall = winget_quota - len(winget_items)

            if winget_shortfall > 0 and len(choco_items) >= choco_quota and not any(
                e.startswith("chocolatey:") for e in errors
            ):
                try:
                    choco_items = await fetch_chocolatey_packages(
                        client,
                        limit=max_items - len(winget_items),
                        search_query=search_query,
                        sort_by=sort_by,
                        only_approved=only_approved,
                        scan_status_filter=scan_status_filter,
                        include_prerelease=include_prerelease,
                    )
                except Exception as exc:
                    errors.append(f"chocolatey_backfill: {type(exc).__name__}: {exc}")
            elif choco_shortfall > 0 and len(winget_items) >= winget_quota and not any(
                e.startswith("winget:") for e in errors
            ):
                try:
                    winget_items = await fetch_winget_packages(
                        client,
                        limit=max_items - len(choco_items),
                        search_query=search_query,
                        sort_by=sort_by,
                    )
                except Exception as exc:
                    errors.append(f"winget_backfill: {type(exc).__name__}: {exc}")

    merged = merge_with_backfill(
        choco_items=choco_items,
        winget_items=winget_items,
        max_items=max_items,
        choco_quota=choco_quota,
        winget_quota=winget_quota,
    )

    choco_final = sum(1 for x in merged if x["source"] == "chocolatey")
    winget_final = sum(1 for x in merged if x["source"] == "winget")

    summary = {
        "source": source,
        "searchQuery": search_query,
        "sortBy": sort_by,
        "onlyApproved": only_approved,
        "scanStatusFilter": scan_status_filter,
        "includePrerelease": include_prerelease,
        "maxItems": max_items,
        "initialQuotas": {"chocolatey": choco_quota, "winget": winget_quota},
        "returnedCounts": {
            "total": len(merged),
            "chocolatey": choco_final,
            "winget": winget_final,
        },
        "errors": errors,
        "completedAt": utc_now_iso(),
    }
    return merged, summary


async def main() -> None:
    async with Actor:
        actor_input = await Actor.get_input() or {}
        Actor.log.info(
            "Starting Chocolatey & Winget Windows Package Scraper",
            extra={"input": actor_input},
        )
        items, summary = await run_scraper(actor_input)

        if items:
            batch_size = 100
            for i in range(0, len(items), batch_size):
                await Actor.push_data(items[i : i + batch_size])

        await Actor.set_value("RUN_SUMMARY", summary)
        Actor.log.info(
            f"Completed run: total={summary['returnedCounts']['total']} "
            f"(chocolatey={summary['returnedCounts']['chocolatey']}, "
            f"winget={summary['returnedCounts']['winget']}), "
            f"errors={len(summary['errors'])}"
        )
