"""Per-request context handed to agent tool builders."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.core.plans.notifier import Notifier
from app.core.plans.store import PlanStore
from app.services import Services


@dataclass
class AgentContext:
    services: Services
    store: PlanStore
    notifier: Notifier
    site_id: str
    now: datetime
