import json
import os
import sqlite3
from contextlib import closing
from typing import Any, Dict, List

DEFAULT_DB_PATH = os.environ.get(
    "GARUDASENSE_DB_PATH",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "garudasense.db"),
)


class GarudaSenseDB:
    """Zero-config SQLite persistence for missions, HITL audit decisions, and sealed records."""

    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        parent = os.path.dirname(os.path.abspath(self.db_path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path, timeout=30)

    def health_check(self) -> str:
        try:
            with closing(self._connect()) as conn:
                conn.execute("SELECT 1").fetchone()
            return "ok"
        except sqlite3.Error:
            return "error"

    def _init_schema(self) -> None:
        with closing(self._connect()) as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS missions (mission_id TEXT PRIMARY KEY, payload TEXT NOT NULL)"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS hitl_alerts (alert_id TEXT PRIMARY KEY, mission_id TEXT NOT NULL, payload TEXT NOT NULL)"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS sealed_records (evidence_id TEXT PRIMARY KEY, mission_id TEXT NOT NULL, payload TEXT NOT NULL)"
            )
            conn.commit()

    def save_mission(self, mission: Dict[str, Any]) -> None:
        with closing(self._connect()) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO missions (mission_id, payload) VALUES (?, ?)",
                (mission["mission_id"], json.dumps(mission)),
            )
            conn.commit()

    def load_missions(self) -> Dict[str, Dict[str, Any]]:
        with closing(self._connect()) as conn:
            rows = conn.execute("SELECT mission_id, payload FROM missions").fetchall()
        return {mid: json.loads(raw) for mid, raw in rows}

    def save_alert(self, mission_id: str, alert: Dict[str, Any]) -> None:
        with closing(self._connect()) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO hitl_alerts (alert_id, mission_id, payload) VALUES (?, ?, ?)",
                (alert["alert_id"], mission_id, json.dumps(alert)),
            )
            conn.commit()

    def sync_mission_alerts(self, mission_id: str, alerts: List[Dict[str, Any]]) -> None:
        with closing(self._connect()) as conn:
            conn.execute("DELETE FROM hitl_alerts WHERE mission_id = ?", (mission_id,))
            for alert in alerts:
                conn.execute(
                    "INSERT OR REPLACE INTO hitl_alerts (alert_id, mission_id, payload) VALUES (?, ?, ?)",
                    (alert["alert_id"], mission_id, json.dumps(alert)),
                )
            conn.commit()

    def clear_alerts(self) -> None:
        with closing(self._connect()) as conn:
            conn.execute("DELETE FROM hitl_alerts")
            conn.commit()

    def load_hitl_alerts(self) -> Dict[str, List[Dict[str, Any]]]:
        with closing(self._connect()) as conn:
            rows = conn.execute("SELECT mission_id, payload FROM hitl_alerts ORDER BY rowid DESC").fetchall()
        grouped: Dict[str, List[Dict[str, Any]]] = {}
        for mid, raw in rows:
            grouped.setdefault(mid, []).append(json.loads(raw))
        return grouped

    def save_sealed_record(self, cert: Dict[str, Any]) -> None:
        with closing(self._connect()) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO sealed_records (evidence_id, mission_id, payload) VALUES (?, ?, ?)",
                (cert["evidence_id"], cert["mission_id"], json.dumps(cert)),
            )
            conn.commit()

    def load_sealed_records(self) -> List[Dict[str, Any]]:
        with closing(self._connect()) as conn:
            rows = conn.execute("SELECT payload FROM sealed_records ORDER BY rowid").fetchall()
        return [json.loads(raw) for (raw,) in rows]
