# Chocolatey & Winget Windows Package Scraper

[![Apify Actor](https://img.shields.io/badge/Apify_Store-chocolatey--winget--package--scraper-00C853?logo=apify&logoColor=white)](https://apify.com/rinchan-hoshino/chocolatey-winget-package-scraper)
[![MCP Ready](https://img.shields.io/badge/MCP-Apify_MCP_Server-4F46E5)](https://mcp.apify.com/?tools=rinchan-hoshino/chocolatey-winget-package-scraper)

**Run on Apify Store:** [https://apify.com/rinchan-hoshino/chocolatey-winget-package-scraper](https://apify.com/rinchan-hoshino/chocolatey-winget-package-scraper)

Extract Windows software package catalogs from **Chocolatey Community Repository (OData v2 Atom/XML)** and **Microsoft Winget (`api.winget.run`)** into a unified, clean flat JSON dataset — with structured dependency arrays, VirusTotal security scan status filtering, and zero browser overhead.

## Why Use This Actor?

- **Chocolatey OData v2 XML → Clean Flat JSON**: Chocolatey's official API rejects JSON requests (`HTTP 406`) and buries 40+ package attributes inside nested Atom/XML namespaces, with pipe-delimited dependency strings. This Actor normalizes every record into analysis-ready flat JSON with parsed `dependencies[]` objects.
- **Dual Windows Catalog Coverage**: Query **Chocolatey** (10,000+ community packages with download counts, moderation approval, and VirusTotal scan status) and **Winget** (4,300+ Microsoft Windows Package Manager apps) side by side in one run.
- **DevSecOps & Windows ITAM Ready**: Filter Chocolatey packages by `onlyApproved` (`IsApproved`) and `scanStatusFilter` (`NotFlagged`, `Exempted`, `Flagged`, `Unknown`) to power software bill of materials (SBOM), vulnerability triage, and enterprise software asset management.
- **Ultra-Fast & Low Cost**: Pure Python (`httpx` + standard library XML parser) running in a 128 MB container with no Playwright or headless browser — typical runs finish in seconds for under `$0.001`.

## Use Cases

- **Windows IT Asset Management (ITAM)**: Track latest approved software versions, publishers, licenses, and download popularity across Chocolatey and Winget.
- **DevSecOps & Supply Chain Auditing**: Monitor `scanStatus` (VirusTotal scan results), `validationStatus`, `packageHash` (SHA-512), and `dependencies` for Windows desktop packages.
- **SaaS & Developer Tool Intelligence**: Benchmark Windows distribution reach, release cadence (`publishedAt` / `updatedAt`), and packaging presence across both ecosystems.

## Input Parameters

| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `source` | `"both" \| "chocolatey" \| "winget"` | `"both"` | Catalog(s) to scrape. `"both"` splits `maxItems` evenly with automatic shortfall backfill if one source returns fewer matches. |
| `searchQuery` | `string` | `""` (prefill: `"docker"`) | Optional keyword across package IDs, titles, and tags. Leave empty to browse catalog listings. |
| `sortBy` | `"downloads" \| "recent" \| "name"` | `"downloads"` | Sort order. Chocolatey sorts natively via OData `$orderby`; Winget preserves relevance for `"downloads"` and sorts stably within the fetched window for `"recent"` and `"name"`. |
| `onlyApproved` | `boolean` | `false` | Restrict Chocolatey results to moderator-approved packages (`IsApproved eq true`). |
| `scanStatusFilter` | `"all" \| "NotFlagged" \| "Flagged" \| "Exempted" \| "Unknown"` | `"all"` | Filter Chocolatey packages by `PackageScanStatus` (VirusTotal scan status). Note: Winget does not publish scan status metadata, so non-`"all"` filters query Chocolatey only. |
| `includePrerelease` | `boolean` | `false` | Include prerelease versions in Chocolatey queries (`IsAbsoluteLatestVersion eq true`). |
| `maxItems` | `integer` (`1`–`2000`) | `30` | Maximum total package records to return. |

### Example Input

```json
{
  "source": "both",
  "searchQuery": "docker",
  "sortBy": "downloads",
  "onlyApproved": false,
  "scanStatusFilter": "all",
  "includePrerelease": false,
  "maxItems": 20
}
```

## Output Schema & Sample Record

Every item pushed to the default Dataset follows the same unified flat schema:

```json
{
  "source": "chocolatey",
  "packageId": "docker-cli",
  "title": "Docker CLI",
  "version": "29.3.0",
  "publisher": "Docker Inc.",
  "summary": "The Docker command-line interface for building, shipping, and running containers.",
  "downloadCount": 864289,
  "versionDownloadCount": 1420,
  "isApproved": true,
  "isPrerelease": false,
  "scanStatus": "NotFlagged",
  "validationStatus": "Passing",
  "license": "https://github.com/docker/cli/blob/master/LICENSE",
  "licenseUrl": "https://github.com/docker/cli/blob/master/LICENSE",
  "homepage": "https://www.docker.com/",
  "packageUrl": "https://community.chocolatey.org/packages/docker-cli/29.3.0",
  "tags": ["docker", "cli", "containers"],
  "dependencies": [
    { "id": "chocolatey-core.extension", "versionRange": "1.3.5.1" }
  ],
  "dependencyCount": 1,
  "packageSizeBytes": 18423104,
  "packageHash": "P6wHB9whrmJIzV+okivN+...",
  "publishedAt": "2026-11-18T12:16:07.47",
  "updatedAt": "2026-12-09T06:17:18Z",
  "scrapedAt": "2026-12-09T07:00:00Z",
  "sourceMeta": {
    "packageStatus": "Approved",
    "packageHashAlgorithm": "SHA512",
    "packageScanResultDate": "2026-11-20T17:15:08.827",
    "owners": "chocolatey-community",
    "projectSourceUrl": "https://github.com/docker/cli",
    "packageSourceUrl": "https://github.com/chocolatey-community/chocolatey-packages",
    "docsUrl": "https://docs.docker.com/",
    "bugTrackerUrl": "https://github.com/docker/cli/issues"
  }
}
```

A `RUN_SUMMARY` record is also written to the default Key-Value Store containing per-source counts, quota allocation, and diagnostics.

## AI Agent & Apify MCP Server

Connect Claude Desktop, Cursor, Windsurf, or any MCP-compatible DevSecOps/ITAM agent directly to `rinchan-hoshino/chocolatey-winget-package-scraper` via the official **Apify MCP Server**:

```json
{
  "mcpServers": {
    "choco-winget-scraper": {
      "url": "https://mcp.apify.com/?tools=rinchan-hoshino/chocolatey-winget-package-scraper",
      "headers": {
        "Authorization": "Bearer <YOUR_APIFY_TOKEN>"
      }
    }
  }
}
```

## Examples

Runnable API & MCP snippets using `APIFY_TOKEN` from your environment are in [`examples/`](./examples/):

- [`examples/run_actor.py`](./examples/run_actor.py) — Python stdlib (`urllib.request`)
- [`examples/run-actor.mjs`](./examples/run-actor.mjs) — Node.js 20+ native `fetch`
- [`examples/run-actor.sh`](./examples/run-actor.sh) — cURL
- [`examples/mcp-config.json`](./examples/mcp-config.json) — Hosted `mcp.apify.com` client config

## Limitations & Notes

- Winget's public catalog mirror (`api.winget.run`) does not expose download counts, moderation approval flags, VirusTotal scan results, or dependency graphs; those fields are cleanly set to `null` (or `[]` / `0` for dependencies) so downstream schemas remain consistent.
- Chocolatey OData v2 rate limits excessive concurrency; this Actor paginates politely with automatic retry/backoff on transient `429`/`5xx` responses.
