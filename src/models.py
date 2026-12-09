from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

USER_AGENT = (
    "ChocolateyWingetPackageScraper/1.0 "
    "(+https://apify.com/rinchan-hoshino/chocolatey-winget-package-scraper)"
)

_WHITESPACE_RE = re.compile(r"\s+")


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format with trailing Z."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def clean_summary(text: str | None, max_len: int = 400) -> str:
    """Normalize a summary/description into a clean single-line string."""
    if not text:
        return ""
    cleaned = _WHITESPACE_RE.sub(" ", text).strip()
    if len(cleaned) <= max_len:
        return cleaned
    return cleaned[: max_len - 1].rstrip() + "…"


def parse_tags(raw: str | list[Any] | None) -> list[str]:
    """Parse whitespace-delimited tag string or list into deduplicated strings."""
    if not raw:
        return []
    if isinstance(raw, str):
        tokens = raw.split()
    else:
        tokens = [str(item).strip() for item in raw if item is not None]

    seen: set[str] = set()
    result: list[str] = []
    for token in tokens:
        t = token.strip()
        if not t:
            continue
        key = t.lower()
        if key not in seen:
            seen.add(key)
            result.append(t)
    return result


def parse_dependencies(raw: str | None) -> list[dict[str, str]]:
    """Parse Chocolatey pipe-delimited Dependencies string into structured dicts.

    Example input:
        "chocolatey-core.extension:1.3.5.1:|git.install:2.34.1:|kubernetes-cli::"
    Output:
        [
            {"id": "chocolatey-core.extension", "versionRange": "1.3.5.1"},
            {"id": "git.install", "versionRange": "2.34.1"},
            {"id": "kubernetes-cli", "versionRange": ""},
        ]
    """
    if not raw:
        return []
    deps: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for part in raw.split("|"):
        segment = part.strip()
        if not segment:
            continue
        fields = segment.split(":")
        dep_id = fields[0].strip()
        if not dep_id:
            continue
        version_range = fields[1].strip() if len(fields) > 1 else ""
        key = (dep_id.lower(), version_range)
        if key not in seen:
            seen.add(key)
            deps.append({"id": dep_id, "versionRange": version_range})
    return deps


def allocate_initial_quotas(
    max_items: int,
    source: str,
    scan_status_filter: str = "all",
) -> tuple[int, int]:
    """Compute initial (chocolatey_quota, winget_quota) before shortfall backfill."""
    if max_items <= 0:
        return (0, 0)
    if source == "chocolatey":
        return (max_items, 0)
    if source == "winget":
        # Winget does not expose VirusTotal scan status metadata.
        if scan_status_filter != "all":
            return (0, 0)
        return (0, max_items)
    # source == "both"
    if scan_status_filter != "all":
        # Only Chocolatey has PackageScanStatus; assign full quota to Chocolatey.
        return (max_items, 0)
    choco_quota = (max_items + 1) // 2
    winget_quota = max_items - choco_quota
    return (choco_quota, winget_quota)


def merge_with_backfill(
    choco_items: list[dict[str, Any]],
    winget_items: list[dict[str, Any]],
    max_items: int,
    choco_quota: int,
    winget_quota: int,
) -> list[dict[str, Any]]:
    """Combine Chocolatey and Winget results respecting quotas with shortfall backfill."""
    if max_items <= 0:
        return []
    choco_take = min(len(choco_items), choco_quota)
    winget_take = min(len(winget_items), winget_quota)

    remaining = max_items - (choco_take + winget_take)
    if remaining > 0:
        extra_choco = min(len(choco_items) - choco_take, remaining)
        choco_take += extra_choco
        remaining -= extra_choco
    if remaining > 0:
        extra_winget = min(len(winget_items) - winget_take, remaining)
        winget_take += extra_winget

    return choco_items[:choco_take] + winget_items[:winget_take]
