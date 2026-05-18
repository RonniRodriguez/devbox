from __future__ import annotations

import sqlite3
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

from .config import DYNAMODB_TABLE, SQLITE_PATH
from .models import DevboxRecord, DevboxStatus


class DevboxStore(ABC):
    @abstractmethod
    def get(self, devbox_id: str) -> DevboxRecord | None: ...

    @abstractmethod
    def list(self, engineer: str | None = None) -> list[DevboxRecord]: ...

    @abstractmethod
    def put(self, record: DevboxRecord) -> DevboxRecord: ...

    @abstractmethod
    def delete(self, devbox_id: str) -> None: ...


def _record_to_row(r: DevboxRecord) -> dict[str, Any]:
    d = r.model_dump()
    d["status"] = r.status.value
    d["created_at"] = r.created_at.isoformat()
    d["updated_at"] = r.updated_at.isoformat()
    return d


def _row_to_record(row: dict[str, Any]) -> DevboxRecord:
    row = dict(row)
    row["status"] = DevboxStatus(row["status"])
    row["created_at"] = datetime.fromisoformat(row["created_at"])
    row["updated_at"] = datetime.fromisoformat(row["updated_at"])
    for key in ("use_golden_ami", "enable_auto_stop"):
        if key in row and isinstance(row[key], int):
            row[key] = bool(row[key])
    return DevboxRecord(**row)


class SqliteStore(DevboxStore):
    def __init__(self, path=SQLITE_PATH) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS devboxes (
                    devbox_id TEXT PRIMARY KEY,
                    engineer TEXT NOT NULL,
                    region TEXT,
                    instance_type TEXT,
                    status TEXT,
                    instance_id TEXT,
                    public_ip TEXT,
                    use_golden_ami INTEGER,
                    enable_auto_stop INTEGER,
                    created_at TEXT,
                    updated_at TEXT,
                    error TEXT
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_engineer ON devboxes(engineer)")

    def get(self, devbox_id: str) -> DevboxRecord | None:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM devboxes WHERE devbox_id = ?", (devbox_id,)).fetchone()
        return _row_to_record(dict(row)) if row else None

    def list(self, engineer: str | None = None) -> list[DevboxRecord]:
        with self._conn() as conn:
            if engineer:
                rows = conn.execute("SELECT * FROM devboxes WHERE engineer = ?", (engineer,)).fetchall()
            else:
                rows = conn.execute("SELECT * FROM devboxes").fetchall()
        return [_row_to_record(dict(r)) for r in rows]

    def put(self, record: DevboxRecord) -> DevboxRecord:
        record.updated_at = datetime.utcnow()
        d = _record_to_row(record)
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO devboxes VALUES (
                    :devbox_id, :engineer, :region, :instance_type, :status,
                    :instance_id, :public_ip, :use_golden_ami, :enable_auto_stop,
                    :created_at, :updated_at, :error
                )
                ON CONFLICT(devbox_id) DO UPDATE SET
                    engineer=excluded.engineer, region=excluded.region,
                    instance_type=excluded.instance_type, status=excluded.status,
                    instance_id=excluded.instance_id, public_ip=excluded.public_ip,
                    use_golden_ami=excluded.use_golden_ami,
                    enable_auto_stop=excluded.enable_auto_stop,
                    updated_at=excluded.updated_at, error=excluded.error
                """,
                {
                    **d,
                    "use_golden_ami": int(d["use_golden_ami"]),
                    "enable_auto_stop": int(d["enable_auto_stop"]),
                },
            )
        return record

    def delete(self, devbox_id: str) -> None:
        with self._conn() as conn:
            conn.execute("DELETE FROM devboxes WHERE devbox_id = ?", (devbox_id,))


class DynamoDBStore(DevboxStore):
    def __init__(self, table_name: str = DYNAMODB_TABLE) -> None:
        import boto3

        self.table = boto3.resource("dynamodb").Table(table_name)

    def get(self, devbox_id: str) -> DevboxRecord | None:
        resp = self.table.get_item(Key={"devbox_id": devbox_id})
        item = resp.get("Item")
        if not item:
            return None
        item["use_golden_ami"] = item.get("use_golden_ami", False)
        item["enable_auto_stop"] = item.get("enable_auto_stop", False)
        return _row_to_record(item)

    def list(self, engineer: str | None = None) -> list[DevboxRecord]:
        if engineer:
            resp = self.table.query(
                IndexName="engineer-index",
                KeyConditionExpression="engineer = :e",
                ExpressionAttributeValues={":e": engineer},
            )
        else:
            resp = self.table.scan()
        items = resp.get("Items", [])
        return [_row_to_record(i) for i in items]

    def put(self, record: DevboxRecord) -> DevboxRecord:
        record.updated_at = datetime.utcnow()
        item = _record_to_row(record)
        item["use_golden_ami"] = record.use_golden_ami
        item["enable_auto_stop"] = record.enable_auto_stop
        self.table.put_item(Item=item)
        return record

    def delete(self, devbox_id: str) -> None:
        self.table.delete_item(Key={"devbox_id": devbox_id})


def get_store() -> DevboxStore:
    from .config import STORE_BACKEND

    if STORE_BACKEND == "dynamodb":
        return DynamoDBStore()
    return SqliteStore()
