from __future__ import annotations

from src.winget import normalize_winget_package, sort_winget_items


def test_normalize_winget_package_fields() -> None:
    raw = {
        "Id": "Docker.DockerDesktop",
        "Versions": ["4.36.0", "4.35.1", "4.35.0"],
        "Latest": {
            "Name": "Docker Desktop",
            "Publisher": "Docker Inc.",
            "Description": "Docker Desktop is an\n  easy-to-install application.",
            "Homepage": "https://www.docker.com/products/docker-desktop",
            "License": "Proprietary",
            "LicenseUrl": "https://www.docker.com/legal/docker-subscription-service-agreement",
            "Tags": ["docker", "containers", "Docker"],
        },
        "CreatedAt": "2021-01-10T00:00:00Z",
        "UpdatedAt": "2026-11-01T10:00:00Z",
        "IconUrl": "https://example.com/docker.png",
    }
    item = normalize_winget_package(raw, scraped_at="2026-12-09T07:00:00Z")
    assert item is not None
    assert item["source"] == "winget"
    assert item["packageId"] == "Docker.DockerDesktop"
    assert item["title"] == "Docker Desktop"
    assert item["version"] == "4.36.0"
    assert item["publisher"] == "Docker Inc."
    assert item["summary"] == "Docker Desktop is an easy-to-install application."
    assert item["downloadCount"] is None
    assert item["isApproved"] is None
    assert item["scanStatus"] is None
    assert item["license"] == "Proprietary"
    assert item["licenseUrl"] == "https://www.docker.com/legal/docker-subscription-service-agreement"
    assert item["packageUrl"] == "https://winget.run/pkg/Docker.DockerDesktop"
    assert item["tags"] == ["docker", "containers"]
    assert item["dependencies"] == []
    assert item["dependencyCount"] == 0
    assert item["sourceMeta"]["versionCount"] == 3
    assert item["sourceMeta"]["iconUrl"] == "https://example.com/docker.png"


def test_sort_winget_items_recent_and_name() -> None:
    items = [
        {"packageId": "B.Pkg", "title": "Beta", "updatedAt": "2025-01-01T00:00:00Z"},
        {"packageId": "A.Pkg", "title": "Alpha", "updatedAt": "2026-06-01T00:00:00Z"},
        {"packageId": "C.Pkg", "title": "Charlie", "updatedAt": None},
    ]
    by_recent = sort_winget_items(items, "recent")
    assert [x["packageId"] for x in by_recent] == ["A.Pkg", "B.Pkg", "C.Pkg"]

    by_name = sort_winget_items(items, "name")
    assert [x["packageId"] for x in by_name] == ["A.Pkg", "B.Pkg", "C.Pkg"]

    by_downloads = sort_winget_items(items, "downloads")
    assert [x["packageId"] for x in by_downloads] == ["B.Pkg", "A.Pkg", "C.Pkg"]
