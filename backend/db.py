import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

DEFAULT_DB_PATH = os.environ.get("GARUDASENSE_DB_PATH") or str(
    Path(__file__).resolve().parent / "garudasense.db"
)


class GarudaSenseDB:
    """SQLite persistence (WAL + FK enforced) for missions, HITL audit logs, and BSA-2023 sealed evidence."""

    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        parent = os.path.dirname(os.path.abspath(self.db_path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0, isolation_level=None)
        try:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA busy_timeout=10000;")
            conn.execute("PRAGMA foreign_keys=ON;")
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            return conn
        except Exception:
            conn.close()
            raise

    @contextmanager
    def _connection(self, write: bool = False) -> Iterator[sqlite3.Connection]:
        conn = self._connect()
        try:
            if write:
                conn.execute("BEGIN IMMEDIATE")
            yield conn
            if write and conn.in_transaction:
                conn.execute("COMMIT")
        except Exception:
            if write and conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def health_check(self) -> str:
        return self.get_health_details()["db_status"]

    def get_health_details(self) -> Dict[str, Any]:
        try:
            with self._connection() as conn:
                conn.execute("SELECT 1").fetchone()
                mode_row = conn.execute("PRAGMA journal_mode").fetchone()
                fk_row = conn.execute("PRAGMA foreign_keys").fetchone()
                row_counts = {
                    table: int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
                    for table in ("missions", "sealed_evidence", "hitl_audit_log", "hitl_alerts")
                }
            journal_mode = str(mode_row[0]).lower() if mode_row else "unknown"
            foreign_keys = bool(fk_row[0]) if fk_row else False
            return {
                "db_status": "ok",
                "sqlite_status": "ok",
                "journal_mode": journal_mode,
                "foreign_keys": foreign_keys,
                "row_counts": row_counts,
            }
        except sqlite3.Error:
            return {
                "db_status": "error",
                "sqlite_status": "error",
                "journal_mode": "error",
                "foreign_keys": False,
                "row_counts": {},
            }

    def _init_schema(self) -> None:
        with self._connection(write=True) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS missions (
                    mission_id TEXT PRIMARY KEY,
                    zone_name TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'ACTIVE',
                    created_at TEXT NOT NULL DEFAULT '',
                    payload TEXT NOT NULL
                )
                """
            )
            mission_cols = {row["name"] for row in conn.execute("PRAGMA table_info(missions)").fetchall()}
            if "zone_name" not in mission_cols:
                conn.execute("ALTER TABLE missions ADD COLUMN zone_name TEXT NOT NULL DEFAULT ''")
            if "status" not in mission_cols:
                conn.execute("ALTER TABLE missions ADD COLUMN status TEXT NOT NULL DEFAULT 'ACTIVE'")
            if "created_at" not in mission_cols:
                conn.execute("ALTER TABLE missions ADD COLUMN created_at TEXT NOT NULL DEFAULT ''")
            for row in conn.execute("SELECT mission_id, payload FROM missions WHERE zone_name = '' AND created_at = ''").fetchall():
                try:
                    data = json.loads(row["payload"])
                    conn.execute(
                        "UPDATE missions SET zone_name = ?, status = ?, created_at = ? WHERE mission_id = ?",
                        (
                            str(data.get("zone_name", "")),
                            str(data.get("status", "ACTIVE")),
                            str(data.get("created_at", "")),
                            row["mission_id"],
                        ),
                    )
                except (ValueError, TypeError):
                    pass

            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sealed_evidence (
                    evidence_id TEXT PRIMARY KEY,
                    mission_id TEXT NOT NULL,
                    merkle_root_sha256 TEXT NOT NULL,
                    raw_file_sha256 TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    sealed_utc TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    FOREIGN KEY (mission_id) REFERENCES missions(mission_id) ON DELETE RESTRICT
                )
                """
            )

            # Migrate legacy hitl_alerts table if it lacks the mission_id foreign key.
            alerts_exists = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='hitl_alerts'"
            ).fetchone()
            if alerts_exists:
                fks = conn.execute("PRAGMA foreign_key_list(hitl_alerts)").fetchall()
                if not fks:
                    legacy_alerts = conn.execute("SELECT alert_id, mission_id, payload FROM hitl_alerts").fetchall()
                    conn.execute("DROP TABLE hitl_alerts")
                    conn.execute(
                        """
                        CREATE TABLE hitl_alerts (
                            alert_id TEXT PRIMARY KEY,
                            mission_id TEXT NOT NULL,
                            payload TEXT NOT NULL,
                            FOREIGN KEY (mission_id) REFERENCES missions(mission_id) ON DELETE CASCADE
                        )
                        """
                    )
                    for row in legacy_alerts:
                        if conn.execute("SELECT 1 FROM missions WHERE mission_id = ?", (row["mission_id"],)).fetchone():
                            conn.execute(
                                "INSERT OR IGNORE INTO hitl_alerts (alert_id, mission_id, payload) VALUES (?, ?, ?)",
                                (row["alert_id"], row["mission_id"], row["payload"]),
                            )
            else:
                conn.execute(
                    """
                    CREATE TABLE hitl_alerts (
                        alert_id TEXT PRIMARY KEY,
                        mission_id TEXT NOT NULL,
                        payload TEXT NOT NULL,
                        FOREIGN KEY (mission_id) REFERENCES missions(mission_id) ON DELETE CASCADE
                    )
                    """
                )

            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS hitl_audit_log (
                    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    mission_id TEXT NOT NULL,
                    alert_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT '',
                    prev_status TEXT NOT NULL DEFAULT '',
                    new_status TEXT NOT NULL DEFAULT '',
                    actor TEXT NOT NULL DEFAULT '',
                    officer_id TEXT NOT NULL DEFAULT '',
                    officer_notes TEXT NOT NULL DEFAULT '',
                    action_timestamp TEXT NOT NULL,
                    timestamp_utc TEXT NOT NULL DEFAULT '',
                    payload TEXT NOT NULL DEFAULT '{}',
                    FOREIGN KEY (mission_id) REFERENCES missions(mission_id) ON DELETE CASCADE
                )
                """
            )
            audit_cols = {row["name"] for row in conn.execute("PRAGMA table_info(hitl_audit_log)").fetchall()}
            for col_name in ("prev_status", "new_status", "actor", "timestamp_utc"):
                if col_name not in audit_cols:
                    conn.execute(f"ALTER TABLE hitl_audit_log ADD COLUMN {col_name} TEXT NOT NULL DEFAULT ''")
            conn.execute(
                """
                UPDATE hitl_audit_log
                SET new_status = CASE WHEN new_status = '' THEN status ELSE new_status END,
                    actor = CASE WHEN actor = '' THEN officer_id ELSE actor END,
                    timestamp_utc = CASE WHEN timestamp_utc = '' THEN action_timestamp ELSE timestamp_utc END
                WHERE new_status = '' OR actor = '' OR timestamp_utc = ''
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_hitl_alerts_mission ON hitl_alerts(mission_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_sealed_evidence_mission ON sealed_evidence(mission_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_hitl_audit_mission ON hitl_audit_log(mission_id)")

            # One-time migration from legacy sealed_records table if present.
            legacy_table = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='sealed_records'"
            ).fetchone()
            if legacy_table:
                for row in conn.execute("SELECT evidence_id, mission_id, payload FROM sealed_records").fetchall():
                    if not conn.execute("SELECT 1 FROM missions WHERE mission_id = ?", (row["mission_id"],)).fetchone():
                        continue
                    try:
                        cert = json.loads(row["payload"])
                    except (ValueError, TypeError):
                        continue
                    storage_file = (cert.get("storage_files") or {}).get("original_file", "")
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO sealed_evidence
                        (evidence_id, mission_id, merkle_root_sha256, raw_file_sha256, file_path, sealed_utc, payload)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            row["evidence_id"],
                            row["mission_id"],
                            str(cert.get("merkle_root_sha256", "")),
                            str(cert.get("raw_file_sha256", "")),
                            str(cert.get("file_path") or storage_file),
                            str(cert.get("sealed_utc", "")),
                            row["payload"],
                        ),
                    )

    def save_mission(self, mission: Dict[str, Any]) -> None:
        with self._connection(write=True) as conn:
            conn.execute(
                """
                INSERT INTO missions (mission_id, zone_name, status, created_at, payload)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(mission_id) DO UPDATE SET
                    zone_name=excluded.zone_name,
                    status=excluded.status,
                    created_at=excluded.created_at,
                    payload=excluded.payload
                """,
                (
                    mission["mission_id"],
                    str(mission.get("zone_name", "")),
                    str(mission.get("status", "ACTIVE")),
                    str(mission.get("created_at", "")),
                    json.dumps(mission),
                ),
            )

    def load_missions(self) -> Dict[str, Dict[str, Any]]:
        with self._connection() as conn:
            rows = conn.execute("SELECT mission_id, payload FROM missions").fetchall()
        return {row["mission_id"]: json.loads(row["payload"]) for row in rows}

    def save_alert(self, mission_id: str, alert: Dict[str, Any]) -> None:
        with self._connection(write=True) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO hitl_alerts (alert_id, mission_id, payload) VALUES (?, ?, ?)",
                (alert["alert_id"], mission_id, json.dumps(alert)),
            )

    def sync_mission_alerts(self, mission_id: str, alerts: List[Dict[str, Any]]) -> None:
        with self._connection(write=True) as conn:
            conn.execute("DELETE FROM hitl_alerts WHERE mission_id = ?", (mission_id,))
            for alert in alerts:
                conn.execute(
                    "INSERT OR REPLACE INTO hitl_alerts (alert_id, mission_id, payload) VALUES (?, ?, ?)",
                    (alert["alert_id"], mission_id, json.dumps(alert)),
                )

    def clear_alerts(self) -> None:
        with self._connection(write=True) as conn:
            conn.execute("DELETE FROM hitl_alerts")

    def load_hitl_alerts(self) -> Dict[str, List[Dict[str, Any]]]:
        with self._connection() as conn:
            rows = conn.execute("SELECT mission_id, payload FROM hitl_alerts ORDER BY rowid DESC").fetchall()
        grouped: Dict[str, List[Dict[str, Any]]] = {}
        for row in rows:
            grouped.setdefault(row["mission_id"], []).append(json.loads(row["payload"]))
        return grouped

    def log_hitl_action(
        self,
        mission_id: str,
        alert_id: str,
        action: str,
        status: str,
        officer_id: str,
        officer_notes: str,
        action_timestamp: str,
        payload: Optional[Dict[str, Any]] = None,
        prev_status: str = "",
        new_status: Optional[str] = None,
        actor: Optional[str] = None,
        timestamp_utc: Optional[str] = None,
    ) -> None:
        resolved_new = new_status if new_status is not None else status
        resolved_actor = actor if actor is not None else officer_id
        resolved_ts = timestamp_utc if timestamp_utc is not None else action_timestamp
        with self._connection(write=True) as conn:
            conn.execute(
                """
                INSERT INTO hitl_audit_log
                (mission_id, alert_id, action, status, prev_status, new_status, actor, officer_id, officer_notes, action_timestamp, timestamp_utc, payload)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    mission_id,
                    alert_id,
                    action,
                    resolved_new,
                    prev_status,
                    resolved_new,
                    resolved_actor,
                    officer_id,
                    officer_notes,
                    action_timestamp,
                    resolved_ts,
                    json.dumps(payload or {}),
                ),
            )

    def load_hitl_audit_log(self, mission_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._connection() as conn:
            if mission_id is not None:
                rows = conn.execute(
                    "SELECT * FROM hitl_audit_log WHERE mission_id = ? ORDER BY log_id DESC",
                    (mission_id,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM hitl_audit_log ORDER BY log_id DESC").fetchall()
        return [dict(row) for row in rows]

    def save_sealed_record(self, cert: Dict[str, Any], file_path: Optional[str] = None) -> None:
        resolved_path = file_path or cert.get("file_path") or (cert.get("storage_files") or {}).get("original_file", "")
        with self._connection(write=True) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO sealed_evidence
                (evidence_id, mission_id, merkle_root_sha256, raw_file_sha256, file_path, sealed_utc, payload)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cert["evidence_id"],
                    cert["mission_id"],
                    str(cert.get("merkle_root_sha256", "")),
                    str(cert.get("raw_file_sha256", "")),
                    str(resolved_path),
                    str(cert.get("sealed_utc", "")),
                    json.dumps(cert),
                ),
            )

    def load_sealed_records(self) -> List[Dict[str, Any]]:
        with self._connection() as conn:
            rows = conn.execute(
                """
                SELECT evidence_id, mission_id, merkle_root_sha256, raw_file_sha256, file_path, sealed_utc, payload
                FROM sealed_evidence ORDER BY rowid
                """
            ).fetchall()
        results: List[Dict[str, Any]] = []
        for row in rows:
            record = json.loads(row["payload"])
            record.setdefault("merkle_root_sha256", row["merkle_root_sha256"])
            record.setdefault("raw_file_sha256", row["raw_file_sha256"])
            if row["file_path"] and "file_path" not in record:
                record["file_path"] = row["file_path"]
            record.setdefault("sealed_utc", row["sealed_utc"])
            results.append(record)
        return results
