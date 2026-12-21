"""DynamoDB PlanStore (single table, PK/SK). Approval uses a transaction (Requirement 10.2)."""

from __future__ import annotations

from datetime import date, datetime

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from app.core.models import Alert, Plan
from app.core.plans.store import (
    Feedback,
    ForecastOverride,
    InvalidTransition,
    PlanDraft,
    PlanNotFound,
    PlanStore,
    build_plan,
    parse_plan_id,
)


def _site(site_id: str) -> str:
    return f"SITE#{site_id}"


def _plan_sk(day: date, version: int) -> str:
    return f"PLAN#{day.isoformat()}#{version:05d}"


class DynamoPlanStore(PlanStore):
    def __init__(self, table_name: str, region: str):
        self._client = boto3.client("dynamodb", region_name=region)
        self._table = boto3.resource("dynamodb", region_name=region).Table(table_name)
        self._name = table_name

    # ------------------------------------------------------------- plans
    def create_proposed(self, draft: PlanDraft, now: datetime) -> Plan:
        for _ in range(5):
            existing = self._table.query(
                KeyConditionExpression=Key("PK").eq(_site(draft.site_id)) & Key("SK").begins_with(
                    f"PLAN#{draft.day.isoformat()}#"), Select="COUNT")["Count"]
            approved = self.approved_for(draft.site_id, draft.day)
            plan = build_plan(draft, existing + 1, now, approved.plan_id if approved else None)
            try:
                self._table.put_item(
                    Item={"PK": _site(plan.site_id), "SK": _plan_sk(plan.day, plan.version), "state": plan.state,
                          "body": plan.model_dump_json(), "plan_id": plan.plan_id},
                    ConditionExpression="attribute_not_exists(PK)")
                return plan
            except ClientError as exc:
                if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
                    raise
        raise RuntimeError("could not allocate a plan version")

    def get(self, plan_id: str) -> Plan:
        site_id, day, version = parse_plan_id(plan_id)
        item = self._table.get_item(Key={"PK": _site(site_id), "SK": _plan_sk(day, version)}).get("Item")
        if not item:
            raise PlanNotFound(plan_id)
        return Plan.model_validate_json(item["body"]).model_copy(update={"state": item["state"]})

    def approve(self, plan_id: str) -> tuple[Plan, Plan | None]:
        plan = self.get(plan_id)
        if plan.state != "Proposed":
            raise InvalidTransition(f"cannot approve a {plan.state} plan")
        old = self.approved_for(plan.site_id, plan.day)
        t = self._name
        items = [{"Update": {
            "TableName": t, "Key": {"PK": {"S": _site(plan.site_id)}, "SK": {"S": _plan_sk(plan.day, plan.version)}},
            "UpdateExpression": "SET #s = :a", "ConditionExpression": "#s = :p",
            "ExpressionAttributeNames": {"#s": "state"},
            "ExpressionAttributeValues": {":a": {"S": "Approved"}, ":p": {"S": "Proposed"}}}}]
        pointer = {"PK": {"S": _site(plan.site_id)}, "SK": {"S": f"APPROVED#{plan.day.isoformat()}"},
                   "plan_id": {"S": plan_id}}
        if old:
            items.append({"Update": {
                "TableName": t, "Key": {"PK": {"S": _site(old.site_id)}, "SK": {"S": _plan_sk(old.day, old.version)}},
                "UpdateExpression": "SET #s = :x", "ConditionExpression": "#s = :a",
                "ExpressionAttributeNames": {"#s": "state"},
                "ExpressionAttributeValues": {":x": {"S": "Superseded"}, ":a": {"S": "Approved"}}}})
            items.append({"Put": {"TableName": t, "Item": pointer, "ConditionExpression": "plan_id = :old",
                                  "ExpressionAttributeValues": {":old": {"S": old.plan_id}}}})
        else:
            items.append({"Put": {"TableName": t, "Item": pointer, "ConditionExpression": "attribute_not_exists(PK)"}})
        items.append({"Put": {"TableName": t, "Item": {"PK": {"S": f"ACTIVE#{plan.day.isoformat()}"},
                                                         "SK": {"S": _site(plan.site_id)},
                                                         "site_id": {"S": plan.site_id}}}})
        try:
            self._client.transact_write_items(TransactItems=items)
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "TransactionCanceledException":
                raise InvalidTransition("plan state changed concurrently; refresh and retry") from exc
            raise
        superseded = old.model_copy(update={"state": "Superseded"}) if old else None
        return plan.model_copy(update={"state": "Approved"}), superseded

    def reject(self, plan_id: str) -> Plan:
        plan = self.get(plan_id)
        try:
            self._table.update_item(Key={"PK": _site(plan.site_id), "SK": _plan_sk(plan.day, plan.version)},
                                    UpdateExpression="SET #s = :r", ConditionExpression="#s = :p",
                                    ExpressionAttributeNames={"#s": "state"},
                                    ExpressionAttributeValues={":r": "Rejected", ":p": "Proposed"})
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                raise InvalidTransition(f"cannot reject a {plan.state} plan") from exc
            raise
        return plan.model_copy(update={"state": "Rejected"})

    def approved_for(self, site_id: str, day: date) -> Plan | None:
        item = self._table.get_item(Key={"PK": _site(site_id), "SK": f"APPROVED#{day.isoformat()}"}).get("Item")
        return self.get(item["plan_id"]) if item else None

    def list_for(self, site_id: str, day: date) -> list[Plan]:
        items = self._table.query(KeyConditionExpression=Key("PK").eq(_site(site_id)) & Key("SK").begins_with(
            f"PLAN#{day.isoformat()}#"))["Items"]
        return [Plan.model_validate_json(i["body"]).model_copy(update={"state": i["state"]}) for i in items]

    def active_sites(self, day: date) -> list[str]:
        items = self._table.query(KeyConditionExpression=Key("PK").eq(f"ACTIVE#{day.isoformat()}"))["Items"]
        return sorted(i["site_id"] for i in items)

    # ----------------------------------------------------- alerts, etc.
    def add_alert(self, alert: Alert) -> None:
        self._table.put_item(Item={"PK": _site(alert.site_id),
                                   "SK": f"ALERT#{alert.created_at.isoformat()}#{alert.alert_id}",
                                   "body": alert.model_dump_json()})

    def list_alerts(self, site_id: str) -> list[Alert]:
        items = self._table.query(KeyConditionExpression=Key("PK").eq(_site(site_id)) & Key("SK").begins_with(
            "ALERT#"), ScanIndexForward=False)["Items"]
        return [Alert.model_validate_json(i["body"]) for i in items]

    def put_override(self, ov: ForecastOverride) -> None:
        self._table.put_item(Item={"PK": _site(ov.site_id),
                                   "SK": f"OVERRIDE#{ov.day.isoformat()}#{ov.created_at.isoformat()}",
                                   "body": ov.model_dump_json()})

    def overrides_for(self, site_id: str, day: date) -> list[ForecastOverride]:
        items = self._table.query(KeyConditionExpression=Key("PK").eq(_site(site_id)) & Key("SK").begins_with(
            f"OVERRIDE#{day.isoformat()}#"))["Items"]
        return [ForecastOverride.model_validate_json(i["body"]) for i in items]

    def record_feedback(self, fb: Feedback) -> None:
        self._table.put_item(Item={"PK": f"SESSION#{fb.session_id}", "SK": f"FEEDBACK#{fb.message_id}",
                                   "body": fb.model_dump_json()})

    def list_feedback(self, session_id: str) -> list[Feedback]:
        items = self._table.query(KeyConditionExpression=Key("PK").eq(f"SESSION#{session_id}"))["Items"]
        return [Feedback.model_validate_json(i["body"]) for i in items]
