from __future__ import annotations

from src.chocolatey import build_chocolatey_url, parse_chocolatey_feed
from src.models import parse_dependencies, parse_tags

SAMPLE_CHOCO_XML = """<?xml version="1.0" encoding="utf-8"?>
<feed xml:base="https://community.chocolatey.org/api/v2/"
      xmlns="http://www.w3.org/2005/Atom"
      xmlns:d="http://schemas.microsoft.com/ado/2007/08/dataservices"
      xmlns:m="http://schemas.microsoft.com/ado/2007/08/dataservices/metadata">
  <title type="text">Packages</title>
  <entry>
    <id>https://community.chocolatey.org/api/v2/Packages(Id='docker-cli',Version='29.3.0')</id>
    <title type="text">docker-cli</title>
    <summary type="text">Docker CLI
      for   Windows containers.</summary>
    <updated>2026-12-09T06:17:18Z</updated>
    <author><name>Docker Inc.</name></author>
    <m:properties>
      <d:Version>29.3.0</d:Version>
      <d:Title>Docker CLI</d:Title>
      <d:Owners>chocolatey-community</d:Owners>
      <d:DownloadCount m:type="Edm.Int32">864289</d:DownloadCount>
      <d:VersionDownloadCount m:type="Edm.Int32">1420</d:VersionDownloadCount>
      <d:PackageSize m:type="Edm.Int64">18423104</d:PackageSize>
      <d:PackageHash>ABC123HASH==</d:PackageHash>
      <d:PackageHashAlgorithm>SHA512</d:PackageHashAlgorithm>
      <d:Published m:type="Edm.DateTime">2026-11-18T12:16:07.47</d:Published>
      <d:IsApproved m:type="Edm.Boolean">true</d:IsApproved>
      <d:IsPrerelease m:type="Edm.Boolean">false</d:IsPrerelease>
      <d:PackageStatus>Approved</d:PackageStatus>
      <d:PackageScanStatus>NotFlagged</d:PackageScanStatus>
      <d:PackageScanResultDate m:type="Edm.DateTime">2026-11-20T17:15:08.827</d:PackageScanResultDate>
      <d:PackageValidationResultStatus>Passing</d:PackageValidationResultStatus>
      <d:LicenseUrl>https://github.com/docker/cli/blob/master/LICENSE</d:LicenseUrl>
      <d:ProjectUrl>https://www.docker.com/</d:ProjectUrl>
      <d:ProjectSourceUrl>https://github.com/docker/cli</d:ProjectSourceUrl>
      <d:PackageSourceUrl>https://github.com/chocolatey-community/chocolatey-packages</d:PackageSourceUrl>
      <d:DocsUrl>https://docs.docker.com/</d:DocsUrl>
      <d:BugTrackerUrl>https://github.com/docker/cli/issues</d:BugTrackerUrl>
      <d:Tags>docker cli Docker containers</d:Tags>
      <d:Dependencies>chocolatey-core.extension:1.3.5.1:|git.install:[2.34.1,3.0):|kubernetes-cli::|</d:Dependencies>
    </m:properties>
  </entry>
  <link rel="next" href="https://community.chocolatey.org/api/v2/Packages?$skiptoken='123','nextpkg'" />
</feed>
"""


def test_build_chocolatey_url_uses_percent20_and_filters() -> None:
    url = build_chocolatey_url(
        search_query="",
        sort_by="downloads",
        only_approved=True,
        scan_status_filter="NotFlagged",
        include_prerelease=False,
        top=25,
    )
    assert url.startswith("https://community.chocolatey.org/api/v2/Packages()?")
    assert "+" not in url
    assert "IsLatestVersion%20eq%20true" in url
    assert "IsApproved%20eq%20true" in url
    assert "PackageScanStatus%20eq%20%27NotFlagged%27" in url
    assert "DownloadCount%20desc" in url


def test_build_chocolatey_search_url_escapes_quotes() -> None:
    url = build_chocolatey_url(
        search_query="don't",
        sort_by="recent",
        include_prerelease=True,
        top=10,
    )
    assert url.startswith("https://community.chocolatey.org/api/v2/Search()?")
    assert "IsAbsoluteLatestVersion%20eq%20true" in url
    assert "includePrerelease=true" in url
    assert "Published%20desc" in url
    assert "don%27%27t" in url


def test_parse_dependencies_splits_pipe_and_colon() -> None:
    deps = parse_dependencies(
        "chocolatey-core.extension:1.3.5.1:|git.install:[2.34.1,3.0):|kubernetes-cli::|| : :"
    )
    assert deps == [
        {"id": "chocolatey-core.extension", "versionRange": "1.3.5.1"},
        {"id": "git.install", "versionRange": "[2.34.1,3.0)"},
        {"id": "kubernetes-cli", "versionRange": ""},
    ]


def test_parse_tags_deduplicates_case_insensitive() -> None:
    assert parse_tags("docker CLI Docker  containers cli") == ["docker", "CLI", "containers"]


def test_parse_chocolatey_feed_full_record_and_next_link() -> None:
    items, next_url = parse_chocolatey_feed(SAMPLE_CHOCO_XML, scraped_at="2026-12-09T07:00:00Z")
    assert len(items) == 1
    assert next_url == "https://community.chocolatey.org/api/v2/Packages?$skiptoken='123','nextpkg'"

    item = items[0]
    assert item["source"] == "chocolatey"
    assert item["packageId"] == "docker-cli"
    assert item["title"] == "Docker CLI"
    assert item["version"] == "29.3.0"
    assert item["publisher"] == "Docker Inc."
    assert item["summary"] == "Docker CLI for Windows containers."
    assert item["downloadCount"] == 864289
    assert item["versionDownloadCount"] == 1420
    assert item["isApproved"] is True
    assert item["isPrerelease"] is False
    assert item["scanStatus"] == "NotFlagged"
    assert item["validationStatus"] == "Passing"
    assert item["license"] == "https://github.com/docker/cli/blob/master/LICENSE"
    assert item["packageUrl"] == "https://community.chocolatey.org/packages/docker-cli/29.3.0"
    assert item["tags"] == ["docker", "cli", "containers"]
    assert item["dependencyCount"] == 3
    assert item["dependencies"][0] == {"id": "chocolatey-core.extension", "versionRange": "1.3.5.1"}
    assert item["packageSizeBytes"] == 18423104
    assert item["packageHash"] == "ABC123HASH=="
    assert item["publishedAt"] == "2026-11-18T12:16:07.47"
    assert item["updatedAt"] == "2026-12-09T06:17:18Z"
    assert item["sourceMeta"]["packageHashAlgorithm"] == "SHA512"
