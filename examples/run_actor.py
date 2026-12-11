import json, os, urllib.request

req = urllib.request.Request(
    "https://api.apify.com/v2/acts/rinchan-hoshino~chocolatey-winget-package-scraper/run-sync-get-dataset-items",
    data=json.dumps({
        "source": "both",
        "searchQuery": "docker",
        "sortBy": "downloads",
        "onlyApproved": True,
        "scanStatusFilter": "NotFlagged",
        "includePrerelease": False,
        "maxItems": 20,
    }).encode(),
    headers={"Authorization": f"Bearer {os.environ['APIFY_TOKEN']}", "Content-Type": "application/json"},
)
with urllib.request.urlopen(req, timeout=120) as res:
    print(json.dumps(json.loads(res.read()), indent=2))
