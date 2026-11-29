import hashlib
import io
import json
import os
import re
import sqlite3
from collections import deque
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Any, BinaryIO, Dict, Iterator, List, Optional


@contextmanager
def atomic_file_write(target_path: os.PathLike | str, binary: bool = True):
    """Write atomically via a sibling <target>.tmp file, flush + fsync, then os.replace."""
    dest = Path(target_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest.with_name(f"{dest.name}.tmp")
    stream = open(tmp_path, "wb") if binary else open(tmp_path, "w", encoding="utf-8")
    try:
        with stream as handle:
            yield handle
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, dest)
    except Exception:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise


class BSA2023EvidenceVault:
    """Persist bundle digests and unsigned integrity manifests for later comparison."""
    def __init__(
        self,
        device_serial_mac: str = "DRONE-TGICCC-01-4A:9F:88:12:33:4B",
        max_frames: int = 450,
        storage_dir: Optional[str] = None
    ):
        self.device_serial_mac = device_serial_mac
        self.max_frames = max_frames
        self.ring_buffer = deque(maxlen=max_frames)
        self.buffer_lock = Lock()

        base_dir = Path(storage_dir) if storage_dir is not None else (Path(__file__).resolve().parent / "evidence_storage")
        base_dir.mkdir(parents=True, exist_ok=True)
        self.storage_dir_path = base_dir
        self.storage_dir = str(base_dir)
        self.registry_path = str(base_dir / "sealed_manifests.sqlite3")
        with self._connect_registry(write=True) as registry:
            registry.execute("CREATE TABLE IF NOT EXISTS records (id TEXT UNIQUE COLLATE NOCASE, manifest TEXT NOT NULL)")

    @contextmanager
    def _connect_registry(self, write: bool = False) -> Iterator[sqlite3.Connection]:
        registry = sqlite3.connect(self.registry_path, timeout=10.0, isolation_level=None)
        try:
            registry.execute("PRAGMA busy_timeout=10000;")
            registry.execute("PRAGMA foreign_keys=ON;")
            registry.execute("PRAGMA journal_mode=WAL;")
            registry.execute("PRAGMA synchronous=NORMAL;")
            if write:
                registry.execute("BEGIN IMMEDIATE")
            yield registry
            if write and registry.in_transaction:
                registry.execute("COMMIT")
        except Exception:
            if write and registry.in_transaction:
                registry.execute("ROLLBACK")
            raise
        finally:
            registry.close()

    def ingest_frame_bytes(self, frame_seq: int, raw_bytes: bytes, metadata: Optional[Dict] = None) -> str:
        """
        Ingests real frame bytes into volatile RAM ring buffer and returns its SHA-256 digest.
        """
        digest = hashlib.sha256(raw_bytes).hexdigest()
        ts = datetime.now(timezone.utc).isoformat()
        with self.buffer_lock:
            self.ring_buffer.append({
                "seq": frame_seq,
                "hash": digest,
                "bytes": raw_bytes,
                "ts": ts,
                "meta": metadata or {}
            })
        return digest

    def seal_incident(
        self,
        evidence_id: str,
        mission_id: str,
        officer_id: str = "",
        notes: str = ""
    ) -> Dict[str, Any]:
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,119}", evidence_id):
            raise ValueError("Evidence ID must be 1–120 letters, digits, periods, underscores or hyphens.")
        with self.buffer_lock:
            frames = list(self.ring_buffer)

        with self._connect_registry(write=True) as registry:
            bundle_path = self.storage_dir_path / f"{evidence_id}_original.bin"
            manifest_path = self.storage_dir_path / f"{evidence_id}_manifest.json"
            if registry.execute("SELECT 1 FROM records WHERE id=?", (evidence_id,)).fetchone() or bundle_path.exists():
                raise FileExistsError("Evidence ID already exists.")
            if not frames:
                raise ValueError("No frames available to seal.")
            latest = registry.execute("SELECT manifest FROM records ORDER BY rowid DESC LIMIT 1").fetchone()
            previous = json.loads(latest[0])["chained_ledger_sha256"] if latest else "0" * 64
            wrote_bundle = False
            wrote_manifest = False
            try:
                bundle_hash = hashlib.sha256()
                size = 0
                with atomic_file_write(bundle_path, binary=True) as bundle:
                    for frame in frames:
                        bundle.write(frame["bytes"])
                        bundle_hash.update(frame["bytes"])
                    size = bundle.tell()
                wrote_bundle = True
                digest = bundle_hash.hexdigest()
                frame_digest = hashlib.sha256("".join(f["hash"] for f in frames).encode("utf-8")).hexdigest()
                chain = hashlib.sha256(f"{previous}:{frame_digest}:{digest}:{self.device_serial_mac}".encode("utf-8")).hexdigest()
                first, last = frames[0], frames[-1]
                elapsed = datetime.fromisoformat(last["ts"]) - datetime.fromisoformat(first["ts"])
                record = {
                    "evidence_id": evidence_id,
                    "report_type": "Unsigned integrity report",
                    "signature_status": "unsigned",
                    "mission_id": mission_id,
                    "device_identifier": self.device_serial_mac,
                    "frame_range": [first["seq"], last["seq"]],
                    "total_frames_sealed": len(frames),
                    "first_ingested_utc": first["ts"],
                    "last_ingested_utc": last["ts"],
                    "buffer_duration_seconds": elapsed.total_seconds(),
                    "raw_file_sha256": digest,
                    "raw_file_size_bytes": size,
                    "merkle_root_sha256": frame_digest,
                    "chained_ledger_sha256": chain,
                    "previous_ledger_sha256": previous,
                    "sealed_utc": datetime.now(timezone.utc).isoformat(),
                    "requested_by": officer_id,
                    "custodian_notes": notes,
                    "storage_files": {
                        "original_file": bundle_path.name,
                        "manifest_file": manifest_path.name,
                    },
                }
                with atomic_file_write(manifest_path, binary=False) as mf:
                    mf.write(json.dumps(record, indent=2) + "\n")
                wrote_manifest = True
                registry.execute("INSERT INTO records VALUES (?, ?)", (evidence_id, json.dumps(record)))
            except Exception:
                if wrote_manifest and manifest_path.exists():
                    manifest_path.unlink(missing_ok=True)
                if wrote_bundle and bundle_path.exists():
                    bundle_path.unlink(missing_ok=True)
                raise
        return record

    def verify_candidate_bytes(self, evidence_id: str, candidate_bytes: bytes, filename: str = "uploaded_candidate.bin") -> Dict[str, Any]:
        return self.verify_stream(evidence_id, io.BytesIO(candidate_bytes), filename)

    def verify_stream(self, evidence_id: str, stream: BinaryIO, filename: str) -> Dict[str, Any]:
        record = self.get_sealed_certificate(evidence_id)
        if record is None:
            return {"status": "UNKNOWN_EVIDENCE_ID", "match": False, "message": "Unknown evidence record."}

        digest = hashlib.sha256()
        size = 0
        chunk_size = 1024 * 1024
        while chunk := stream.read(chunk_size):
            digest.update(chunk)
            size += len(chunk)
        computed = digest.hexdigest()
        expected = record["raw_file_sha256"]
        matches = computed == expected
        result = {
            "evidence_id": evidence_id,
            "status": "VERIFIED_INTACT" if matches else "TAMPERING_DETECTED",
            "match": matches,
            "message": "SHA-256 matches the sealed record." if matches else "SHA-256 differs from the sealed record.",
            "filename": filename,
            "computed_sha256": computed,
            "expected_sha256": expected,
            "candidate_size_bytes": size,
            "expected_size_bytes": record["raw_file_size_bytes"],
            "verified_at": datetime.now(timezone.utc).isoformat(),
        }

        # Byte offsets are diagnostic only. The digest from sealing determines the verdict.
        if not matches and size == record["raw_file_size_bytes"]:
            path = self.get_bundle_path(evidence_id)
            if path:
                stream.seek(0)
                offset = 0
                try:
                    with open(path, "rb") as original:
                        while block := original.read(chunk_size):
                            candidate = stream.read(chunk_size)
                            if block != candidate:
                                for index, (before, after) in enumerate(zip(block, candidate)):
                                    if before != after:
                                        result["tamper_details"] = {
                                            "first_altered_byte_offset": offset + index,
                                            "expected_byte_hex": f"0x{before:02X}",
                                            "altered_byte_hex": f"0x{after:02X}",
                                        }
                                        break
                                break
                            offset += len(block)
                except OSError:
                    return result
        return result

    def verify_file_on_disk(self, evidence_id: str, file_path: Optional[str] = None) -> Dict[str, Any]:
        if self.get_sealed_certificate(evidence_id) is None:
            return {"status": "UNKNOWN_EVIDENCE_ID", "match": False, "message": "Unknown evidence record."}
        path = file_path or self.get_bundle_path(evidence_id)
        if not path or not Path(path).is_file():
            return {"status": "FILE_NOT_FOUND_ON_DISK", "match": False, "message": "Stored evidence file unavailable."}
        with open(path, "rb") as source:
            return self.verify_stream(evidence_id, source, Path(path).name)

    def get_sealed_certificate(self, evidence_id: str) -> Optional[Dict[str, Any]]:
        with self._connect_registry() as registry:
            row = registry.execute("SELECT manifest FROM records WHERE id=?", (evidence_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def get_bundle_path(self, evidence_id: str) -> Optional[str]:
        record = self.get_sealed_certificate(evidence_id)
        if record:
            return str(self.storage_dir_path / record["storage_files"]["original_file"])
        return None

    def get_all_sealed_evidence(self) -> List[Dict[str, Any]]:
        with self._connect_registry() as registry:
            rows = registry.execute("SELECT manifest FROM records ORDER BY rowid").fetchall()
            return [json.loads(row[0]) for row in rows]
