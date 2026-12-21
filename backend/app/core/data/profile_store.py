"""Persistence for confirmed custom and edited site profiles.

Local runs use SQLite; deployed runs use the DynamoDB plan table (PK=SITE#<id>, SK=PROFILE).
"""

from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from typing import Protocol


class ProfileStore(Protocol):
    def get(self, site_id: str) -> dict | None: ...
    def put(self, site_id: str, profile: dict) -> None: ...
    def list_ids(self) -> list[str]: ...


class MemoryProfileStore:
    def __init__(self) -> None:
        self._items: dict[str, dict] = {}

    def get(self, site_id: str) -> dict | None:
        item = self._items.get(site_id)
        return json.loads(json.dumps(item)) if item is not None else None

    def put(self, site_id: str, profile: dict) -> None:
        self._items[site_id] = json.loads(json.dumps(profile))

    def list_ids(self) -> list[str]:
        return sorted(self._items)


class SqliteProfileStore:
    def __init__(self, path: Path):
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(path), check_same_thread=False)
        self._conn.execute("CREATE TABLE IF NOT EXISTS profiles (site_id TEXT PRIMARY KEY, body TEXT NOT NULL)")
        self._conn.commit()

    def get(self, site_id: str) -> dict | None:
        with self._lock:
            row = self._conn.execute("SELECT body FROM profiles WHERE site_id = ?", (site_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, site_id: str, profile: dict) -> None:
        with self._lock:
            self._conn.execute("INSERT OR REPLACE INTO profiles (site_id, body) VALUES (?, ?)",
                               (site_id, json.dumps(profile)))
            self._conn.commit()

    def list_ids(self) -> list[str]:
        with self._lock:
            return [r[0] for r in self._conn.execute("SELECT site_id FROM profiles ORDER BY site_id")]


class DynamoProfileStore:
    def __init__(self, table_name: str, region: str):
        import boto3

        self._table = boto3.resource("dynamodb", region_name=region).Table(table_name)

    def get(self, site_id: str) -> dict | None:
        item = self._table.get_item(Key={"PK": f"SITE#{site_id}", "SK": "PROFILE"}).get("Item")
        return json.loads(item["body"]) if item else None

    def put(self, site_id: str, profile: dict) -> None:
        self._table.put_item(Item={"PK": f"SITE#{site_id}", "SK": "PROFILE", "body": json.dumps(profile),
                                   "kind": "profile", "site_id": site_id})

    def list_ids(self) -> list[str]:
        from boto3.dynamodb.conditions import Attr

        items, kwargs = [], {"FilterExpression": Attr("kind").eq("profile"), "ProjectionExpression": "site_id"}
        while True:
            page = self._table.scan(**kwargs)
            items += [i["site_id"] for i in page.get("Items", [])]
            if "LastEvaluatedKey" not in page:
                return sorted(items)
            kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]


class PostgresProfileStore:
    def __init__(self, url: str):
        from app.core.plans.sql_db import PostgresDb

        self._db = PostgresDb(url)
        self._db.script("CREATE TABLE IF NOT EXISTS profiles (site_id TEXT PRIMARY KEY, body TEXT NOT NULL)")

    def get(self, site_id: str) -> dict | None:
        rows = self._db.execute("SELECT body FROM profiles WHERE site_id=?", (site_id,))
        return json.loads(rows[0][0]) if rows else None

    def put(self, site_id: str, profile: dict) -> None:
        self._db.execute("INSERT INTO profiles (site_id, body) VALUES (?, ?) "
                         "ON CONFLICT (site_id) DO UPDATE SET body = excluded.body", (site_id, json.dumps(profile)))

    def list_ids(self) -> list[str]:
        return [r[0] for r in self._db.execute("SELECT site_id FROM profiles ORDER BY site_id")]
