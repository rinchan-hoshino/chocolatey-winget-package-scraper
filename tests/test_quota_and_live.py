from __future__ import annotations

import asyncio

import httpx

from src.chocolatey import fetch_chocolatey_packages
from src.models import allocate_initial_quotas, merge_with_backfill
from src.winget import fetch_winget_packages


def test_allocate_initial_quotas() -> None:
    assert allocate_initial_quotas(20, "both", "all") == (10, 10)
    assert allocate_initial_quotas(15, "both", "all") == (8, 7)
    assert allocate_initial_quotas(20, "chocolatey", "all") == (20, 0)
    assert allocate_initial_quotas(20, "winget", "all") == (0, 20)
    assert allocate_initial_quotas(20, "both", "NotFlagged") == (20, 0)
    assert allocate_initial_quotas(20, "winget", "NotFlagged") == (0, 0)


def test_merge_with_backfill_fills_shortfall() -> None:
    choco = [{"source": "chocolatey", "packageId": f"c{i}"} for i in range(15)]
    winget = [{"source": "winget", "packageId": f"w{i}"} for i in range(3)]
    merged = merge_with_backfill(choco, winget, max_items=10, choco_quota=5, winget_quota=5)
    assert len(merged) == 10
    assert sum(1 for x in merged if x["source"] == "chocolatey") == 7
    assert sum(1 for x in merged if x["source"] == "winget") == 3


def test_live_contract_chocolatey_and_winget() -> None:
    """Real API contract test verifying both upstream endpoints return valid unified records."""

    async def _run() -> tuple[list[dict], list[dict]]:
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
            choco, winget = await asyncio.gather(
                fetch_chocolatey_packages(
                    client,
                    limit=3,
                    search_query="docker",
                    sort_by="downloads",
                    only_approved=True,
                ),
                fetch_winget_packages(
                    client,
                    limit=3,
                    search_query="docker",
                    sort_by="name",
                ),
            )
            return choco, winget

    choco_items, winget_items = asyncio.run(_run())

    assert len(choco_items) == 3
    for item in choco_items:
        assert item["source"] == "chocolatey"
        assert item["packageId"]
        assert item["version"]
        assert item["isApproved"] is True
        assert isinstance(item["downloadCount"], int)
        assert isinstance(item["dependencies"], list)
        assert item["dependencyCount"] == len(item["dependencies"])
        assert item["packageUrl"].startswith("https://community.chocolatey.org/packages/")

    assert len(winget_items) == 3
    for item in winget_items:
        assert item["source"] == "winget"
        assert item["packageId"]
        assert item["version"]
        assert item["downloadCount"] is None
        assert item["dependencies"] == []
        assert item["packageUrl"].startswith("https://winget.run/pkg/")
