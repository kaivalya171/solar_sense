"""Generate four synthetic electricity bills in JVVNL and AVVNL style (Requirement 2.8).

All names, account numbers and addresses are invented. Run from backend/:
    uv run python ../scripts/make_bills.py
Writes data/bills/*.pdf and data/bills/expected.json (the field values the Bill_Agent must extract).
"""

from __future__ import annotations

import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

OUT = Path(__file__).resolve().parents[1] / "data" / "bills"
MONTHS = ["Jun-23", "Jul-23", "Aug-23", "Sep-23", "Oct-23", "Nov-23", "Dec-23", "Jan-24", "Feb-24", "Mar-24",
          "Apr-24", "May-24"]

BILLS = [
    {"file": "jvvnl_domestic.pdf", "discom": "JVVNL", "discom_name": "Jaipur Vidyut Vitran Nigam Ltd.",
     "name": "SAMPLE CONSUMER A", "address": "Plot 12, Example Nagar, Jaipur 302000", "account": "K-0000-1111-22",
     "category": "DS", "category_label": "DS-II Domestic (General)", "sanctioned_kw": 5.0,
     "contract_demand_kva": None, "metering_type": "net", "meter_label": "Bi-directional (Net Meter)",
     "monthly_units": [650, 560, 520, 500, 430, 330, 320, 310, 290, 340, 480, 620],
     "recorded_max_demand_kva": 4.1},
    {"file": "jvvnl_non_domestic.pdf", "discom": "JVVNL", "discom_name": "Jaipur Vidyut Vitran Nigam Ltd.",
     "name": "SAMPLE PUBLIC SCHOOL", "address": "Sector 4, Demo Colony, Jaipur 302000", "account": "K-0000-3333-44",
     "category": "NDS", "category_label": "NDS Non-Domestic (Educational Institution)", "sanctioned_kw": 25.0,
     "contract_demand_kva": 20.0, "metering_type": "gross", "meter_label": "Gross Meter (Solar Generation)",
     "monthly_units": [3100, 2600, 2700, 2900, 2800, 2500, 2300, 2200, 2100, 2400, 2900, 3300],
     "recorded_max_demand_kva": 17.8},
    {"file": "avvnl_domestic.pdf", "discom": "AVVNL", "discom_name": "Ajmer Vidyut Vitran Nigam Ltd.",
     "name": "SAMPLE CONSUMER B", "address": "House 7, Model Town, Ajmer 305000", "account": "A-0000-5555-66",
     "category": "DS", "category_label": "DS-II Domestic (General)", "sanctioned_kw": 3.0,
     "contract_demand_kva": None, "metering_type": "net_billing", "meter_label": "Net Billing Meter",
     "monthly_units": [420, 390, 360, 340, 280, 220, 210, 205, 200, 230, 310, 400],
     "recorded_max_demand_kva": 2.6},
    {"file": "avvnl_non_domestic.pdf", "discom": "AVVNL", "discom_name": "Ajmer Vidyut Vitran Nigam Ltd.",
     "name": "SAMPLE SCHOOL AND HOSTEL", "address": "Campus Road, Example Vihar, Ajmer 305000",
     "account": "A-0000-7777-88", "category": "NDS", "category_label": "NDS Non-Domestic (Educational Institution)",
     "sanctioned_kw": 50.0, "contract_demand_kva": 30.0, "metering_type": "net",
     "meter_label": "Bi-directional (Net Meter)",
     "monthly_units": [5200, 4700, 4900, 5100, 4800, 4300, 4200, 4200, 4000, 4600, 5600, 6400],
     "recorded_max_demand_kva": 27.5},
]
FIELDS = ["discom", "category", "sanctioned_kw", "contract_demand_kva", "metering_type", "monthly_units",
          "recorded_max_demand_kva"]


def calendar_order(units_jun_to_may: list[int]) -> list[int]:
    """Bills list Jun-23..May-24; profiles store Jan..Dec."""
    by_month = {int(i + 6) % 12 or 12: u for i, u in enumerate(units_jun_to_may)}  # Jun=6 ... May=5
    return [by_month[m] for m in range(1, 13)]


def draw(b: dict, path: Path) -> None:
    c = canvas.Canvas(str(path), pagesize=A4)
    w, h = A4
    c.setTitle(f"{b['discom']} electricity bill (SYNTHETIC SAMPLE)")
    c.setFillColor(colors.HexColor("#1e3a8a"))
    c.rect(0, h - 28 * mm, w, 28 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 15)
    c.drawString(15 * mm, h - 13 * mm, b["discom_name"])
    c.setFont("Helvetica", 9)
    c.drawString(15 * mm, h - 19 * mm, f"({b['discom']}) Electricity Bill - May 2024   |   SYNTHETIC SAMPLE: NOT A REAL BILL")
    c.setFillColor(colors.black)

    y = h - 40 * mm
    rows = [
        ("Consumer Name", b["name"]), ("Address", b["address"]), ("K. No. / Account No.", b["account"]),
        ("Tariff Category", b["category_label"]), ("Sanctioned Load", f"{b['sanctioned_kw']:g} kW"),
        ("Contract Demand", f"{b['contract_demand_kva']:g} kVA" if b["contract_demand_kva"] else "Not applicable"),
        ("Meter Type", b["meter_label"]), ("Bill Month", "May 2024"),
        ("Maximum Demand Recorded", f"{b['recorded_max_demand_kva']:g} kVA"),
    ]
    for label, value in rows:
        c.setFont("Helvetica-Bold", 10)
        c.drawString(15 * mm, y, f"{label}:")
        c.setFont("Helvetica", 10)
        c.drawString(70 * mm, y, value)
        y -= 7 * mm

    y -= 4 * mm
    c.setFont("Helvetica-Bold", 11)
    c.drawString(15 * mm, y, "Consumption History (Units, kWh)")
    y -= 7 * mm
    c.setFont("Helvetica", 9)
    col_w = (w - 30 * mm) / 6
    for i, (m, u) in enumerate(zip(MONTHS, b["monthly_units"], strict=True)):
        row, col = divmod(i, 6)
        x = 15 * mm + col * col_w
        yy = y - row * 12 * mm
        c.rect(x, yy - 8 * mm, col_w - 2 * mm, 10 * mm, stroke=1, fill=0)
        c.drawString(x + 2 * mm, yy - 1 * mm, m)
        c.setFont("Helvetica-Bold", 10)
        c.drawString(x + 2 * mm, yy - 6 * mm, f"{u:,}")
        c.setFont("Helvetica", 9)

    c.setFont("Helvetica-Oblique", 8)
    c.drawString(15 * mm, 15 * mm, "Generated by SolarSense for testing. All names, numbers and addresses are invented.")
    c.save()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    expected = {}
    for b in BILLS:
        draw(b, OUT / b["file"])
        exp = {k: b[k] for k in FIELDS}
        exp["monthly_units"] = calendar_order(b["monthly_units"])
        expected[b["file"]] = exp
    (OUT / "expected.json").write_text(json.dumps(expected, indent=2))
    print(f"wrote {len(BILLS)} bills to {OUT}")


if __name__ == "__main__":
    main()
