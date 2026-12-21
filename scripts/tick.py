"""Send the hourly Hourly_Check tick to a deployed SolarSense API (Requirement 10.10).

Usage: SOLARSENSE_API_URL=https://... SOLARSENSE_EVENTS_SECRET=... python scripts/tick.py
Uses only the standard library so any scheduler (GitHub Actions, cron, cron-job.org) can run it.
"""

import json
import os
import sys
import urllib.request

url = os.environ["SOLARSENSE_API_URL"].rstrip("/") + "/events"
body = json.dumps({"source": "solarsense.tick", "secret": os.environ["SOLARSENSE_EVENTS_SECRET"]}).encode()
req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
try:
    with urllib.request.urlopen(req, timeout=120) as resp:
        outcomes = json.loads(resp.read())
except urllib.error.HTTPError as exc:
    print(f"tick failed: HTTP {exc.code}", file=sys.stderr)
    sys.exit(1)
for o in outcomes:
    print(f"{o['site_id']}: {o['message']}")
print(f"checked {len(outcomes)} site(s)")
