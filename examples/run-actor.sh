#!/usr/bin/env bash
set -euo pipefail
: "${APIFY_TOKEN:?Set APIFY_TOKEN in your environment}"

curl -sS -X POST \
  "https://api.apify.com/v2/acts/rinchan-hoshino~chocolatey-winget-package-scraper/run-sync-get-dataset-items" \
  -H "Authorization: Bearer ${APIFY_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"source":"both","searchQuery":"docker","sortBy":"downloads","onlyApproved":true,"scanStatusFilter":"NotFlagged","includePrerelease":false,"maxItems":20}'
