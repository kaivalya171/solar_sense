"""Write real API responses to frontend/tests/fixtures for component tests.

Run from backend/:  uv run python ../scripts/dump_fixtures.py
"""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.data.profile_store import MemoryProfileStore
from app.core.plans.store_sqlite import SqlitePlanStore
from app.main import create_app

OUT = Path(__file__).resolve().parents[1] / "frontend" / "tests" / "fixtures"
SITE = "ajmer_school"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    c = TestClient(create_app(profile_store=MemoryProfileStore(), plan_store=SqlitePlanStore()))
    calls = {
        "sites": c.get("/sites"),
        "profile": c.get(f"/sites/{SITE}"),
        "rules": c.get("/tariff/rules", params={"site_id": SITE}),
        "bill": c.get("/bill/monthly", params={"site_id": SITE, "month": 5}),
        "reality": c.get("/reality", params={"site_id": SITE}),
        "yield": c.get("/sim/yield", params={"site_id": SITE}),
        "impact": c.get("/impact", params={"site_id": SITE}),
        "assumptions": c.get("/assumptions"),
        "forecast": c.get("/forecast", params={"site_id": SITE}),
        "preview": c.post("/plan/preview", json={"site_id": SITE}),
        "preview_cheap_battery": c.post("/plan/preview", json={"site_id": SITE, "battery_pack_cost_inr": 100000}),
    }
    pid = c.post("/plans", json={"site_id": SITE}).json()["plan_id"]
    c.post(f"/plans/{pid}/approve")
    calls["inject"] = c.post("/demo/inject-cloud", json={"site_id": SITE, "hours": list(range(10, 16)),
                                                          "fraction": 0.9, "now_hour": 8})
    calls["plans"] = c.get("/plans", params={"site_id": SITE})
    calls["alerts"] = c.get("/alerts", params={"site_id": SITE})
    for name, resp in calls.items():
        assert resp.status_code < 300, (name, resp.status_code, resp.text[:200])
        (OUT / f"{name}.json").write_text(json.dumps(resp.json(), indent=1))
    print(f"wrote {len(calls)} fixtures to {OUT}")


if __name__ == "__main__":
    main()
