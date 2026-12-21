"""Alerts: stored for the Web_App alerts panel and published to SNS for email (Requirements 10.7, 10.8).

The SNS topic has one email subscription per deployment (the demo inbox); each message carries a
`site_id` attribute so per-site subscription filters can be added later.
"""

from __future__ import annotations

import logging
from datetime import datetime

from app.core.models import Alert, Job, Plan
from app.core.plans.store import PlanStore, new_alert_id

log = logging.getLogger(__name__)


def fmt_hour(h: int) -> str:
    return f"{h % 24:02d}:00"


def job_lines(job_starts: dict[str, int], jobs: list[Job]) -> list[str]:
    by_id = {j.job_id: j for j in jobs}
    out = []
    for jid, start in sorted(job_starts.items(), key=lambda kv: kv[1]):
        job = by_id.get(jid)
        name = job.name if job else jid
        end = start + (job.duration_h if job else 1)
        out.append(f"{name}: {fmt_hour(start)}–{fmt_hour(end)}")
    return out


class Notifier:
    def __init__(self, store: PlanStore, topic_arn: str = "", region: str = "us-east-1", sns_client=None):
        self.store = store
        self.topic_arn = topic_arn
        self._sns = sns_client
        self._region = region

    def _client(self):
        if self._sns is None:
            import boto3

            self._sns = boto3.client("sns", region_name=self._region)
        return self._sns

    def notify(self, alert: Alert, subject: str) -> None:
        self.store.add_alert(alert)
        if not self.topic_arn:
            return
        try:
            self._client().publish(TopicArn=self.topic_arn, Subject=subject[:100], Message=alert.message,
                                   MessageAttributes={"site_id": {"DataType": "String", "StringValue": alert.site_id},
                                                      "kind": {"DataType": "String", "StringValue": alert.kind}})
        except Exception as exc:  # the alert stays stored and visible in the app
            log.warning("SNS publish failed for alert %s: %s", alert.alert_id, exc)

    def plan_approved(self, plan: Plan, jobs: list[Job], now: datetime) -> Alert:
        lines = job_lines(plan.job_starts, jobs)
        message = f"Plan approved for {plan.day.isoformat()}. Start times:\n" + "\n".join(f"- {x}" for x in lines)
        alert = Alert(alert_id=new_alert_id(), site_id=plan.site_id, kind="plan_approved", message=message,
                      plan_id=plan.plan_id, created_at=now)
        self.notify(alert, f"SolarSense plan approved for {plan.day.isoformat()}")
        return alert
