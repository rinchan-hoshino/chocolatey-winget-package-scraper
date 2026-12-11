const res = await fetch(
  "https://api.apify.com/v2/acts/rinchan-hoshino~chocolatey-winget-package-scraper/run-sync-get-dataset-items",
  {
    method: "POST",
    headers: {
      Authorization: `Bearer ${process.env.APIFY_TOKEN}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      source: "both",
      searchQuery: "docker",
      sortBy: "downloads",
      onlyApproved: true,
      scanStatusFilter: "NotFlagged",
      includePrerelease: false,
      maxItems: 20,
    }),
  },
);
if (!res.ok) throw new Error(`HTTP ${res.status}: ${await res.text()}`);
console.log(JSON.stringify(await res.json(), null, 2));
