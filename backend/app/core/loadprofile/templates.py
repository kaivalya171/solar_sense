"""Relative hourly shapes of the non-deferrable base load (index = hour of day, 0–23)."""

DOMESTIC_WEEKDAY = [0.55, 0.5, 0.48, 0.48, 0.5, 0.65, 0.95, 1.1, 1.0, 0.85, 0.8, 0.8,
                    0.85, 0.85, 0.8, 0.8, 0.85, 1.0, 1.3, 1.5, 1.55, 1.4, 1.05, 0.75]
DOMESTIC_WEEKEND = [0.6, 0.55, 0.5, 0.5, 0.5, 0.6, 0.8, 1.0, 1.1, 1.1, 1.05, 1.05,
                    1.1, 1.1, 1.05, 1.0, 1.0, 1.1, 1.35, 1.5, 1.55, 1.4, 1.1, 0.8]
# School by day, hostel by night: lighting, fans or coolers, computers and kitchen.
INSTITUTION_WEEKDAY = [0.45, 0.4, 0.4, 0.4, 0.45, 0.6, 0.85, 1.2, 1.6, 1.8, 1.85, 1.85,
                       1.8, 1.75, 1.7, 1.5, 1.2, 1.0, 1.05, 1.1, 1.05, 0.9, 0.7, 0.55]
INSTITUTION_WEEKEND = [0.45, 0.4, 0.4, 0.4, 0.45, 0.55, 0.7, 0.8, 0.85, 0.9, 0.9, 0.9,
                       0.9, 0.9, 0.85, 0.85, 0.85, 0.9, 1.0, 1.05, 1.0, 0.85, 0.65, 0.5]


def template_for(category: str, weekend: bool) -> list[float]:
    if category == "DS":
        return DOMESTIC_WEEKEND if weekend else DOMESTIC_WEEKDAY
    return INSTITUTION_WEEKEND if weekend else INSTITUTION_WEEKDAY
