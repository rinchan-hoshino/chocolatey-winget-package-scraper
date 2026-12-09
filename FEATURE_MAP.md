# Feature Map — Chocolatey & Winget Windows Package Scraper

## Architecture Overview
Pure Python 3.12 Apify Actor (`apify` + `httpx` + `xml.etree.ElementTree`), zero browser dependencies, designed for 128 MB memory runs.

## Modules
- [src/main.py](src/main.py): Apify Actor entrypoint, input validation, concurrent dual-source orchestration with shortfall backfill, Dataset batch push, and `RUN_SUMMARY` KV output.
- [src/chocolatey.py](src/chocolatey.py): Chocolatey Community OData v2 (`Packages()` / `Search()`) URL builder with strict `%20` encoding, Atom/XML parser, `$skiptoken` `<link rel="next">` cursor pagination, and retry/backoff.
- [src/winget.py](src/winget.py): Winget (`api.winget.run/v2/packages`) JSON client with `ensureContains=true` exact search, pagination, unified schema normalization, and stable window sorting.
- [src/models.py](src/models.py): Shared pure helpers — single-line summary cleaner, tag deduplicator, pipe-delimited dependency parser, dual-source quota allocator, and backfill merger.

## Actor & Store Metadata
- [.actor/actor.json](.actor/actor.json): Apify Actor specification linking input, dataset, output schemas, and Dockerfile.
- [.actor/input_schema.json](.actor/input_schema.json): Store UI form with `source`, `searchQuery` (prefill `"docker"`), `sortBy`, `onlyApproved`, `scanStatusFilter`, `includePrerelease`, `maxItems`.
- [.actor/dataset_schema.json](.actor/dataset_schema.json): Overview table view for Apify Console Dataset tab.
- [.actor/output_schema.json](.actor/output_schema.json): Links to default Dataset overview and `RUN_SUMMARY` record.
- [.actor/icon.svg](.actor/icon.svg) & [.actor/icon.png](.actor/icon.png): High-contrast Bauhaus 4-pane Windows package icon.

## Tests
- [tests/test_chocolatey.py](tests/test_chocolatey.py): OData URL encoding, XML parsing, dependency parsing, filter guards.
- [tests/test_winget.py](tests/test_winget.py): Winget normalization and window sorting.
- [tests/test_quota_and_live.py](tests/test_quota_and_live.py): Quota allocation, backfill logic, and live API contract tests against Chocolatey and Winget.
