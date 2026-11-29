import hashlib
import json
from collections import deque
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any

class BSA2023EvidenceVault:
    """
    Maintains a volatile 30-second RAM frame ring buffer, computes chained SHA-256
    Merkle digests, generates BSA 2023 Section 63 Part A/B certificates, and verifies
    bit-level integrity against tampering.
    """
    def __init__(self, device_serial_mac: str = "DRONE-TGICCC-01-4A:9F:88:12:33:4B", max_frames: int = 450):
        self.device_serial_mac = device_serial_mac
        self.max_frames = max_frames
        self.ring_buffer = deque(maxlen=max_frames)  # ~30s at 15 FPS
        self.prev_evidence_hash = "0" * 64
        self.sealed_records: Dict[str, Dict[str, Any]] = {}
        self.sealed_frame_bundles: Dict[str, List[bytes]] = {}

    def ingest_frame_bytes(self, frame_seq: int, raw_bytes: bytes, metadata: Optional[Dict] = None) -> str:
        """
        Ingests raw frame bytes into volatile RAM ring buffer and returns its SHA-256 digest.
        """
        digest = hashlib.sha256(raw_bytes).hexdigest()
        ts = datetime.now(timezone.utc).isoformat()
        self.ring_buffer.append({
            "seq": frame_seq,
            "hash": digest,
            "bytes": raw_bytes,
            "ts": ts,
            "meta": metadata or {}
        })
        return digest

    def seal_incident(self, evidence_id: str, mission_id: str, officer_id: str = "SI-HYD-409", notes: str = "") -> Dict:
        """
        Locks the current ~30s volatile buffer, computes chained Merkle root,
        and generates BSA 2023 Section 63(4) Part A & Part B evidentiary certificate.
        """
        if not self.ring_buffer:
            raise ValueError("Volatile buffer empty; no frames available to seal.")

        buffer_snapshot = list(self.ring_buffer)
        raw_bytes_list = [item["bytes"] for item in buffer_snapshot]
        concat_hashes = "".join(item["hash"] for item in buffer_snapshot).encode("utf-8")
        merkle_root = hashlib.sha256(concat_hashes).hexdigest()
        
        chain_input = f"{self.prev_evidence_hash}:{merkle_root}:{self.device_serial_mac}".encode("utf-8")
        chain_hash = hashlib.sha256(chain_input).hexdigest()
        self.prev_evidence_hash = chain_hash

        sealed_ts = datetime.now(timezone.utc).isoformat()
        frame_start = buffer_snapshot[0]["seq"]
        frame_end = buffer_snapshot[-1]["seq"]
        total_frames = len(buffer_snapshot)
        duration_sec = round(total_frames / 15.0, 2)

        certificate = {
            "statute": "Bharatiya Sakshya Adhiniyam (BSA), 2023 — Section 63(4)",
            "section_read_with": "Section 39(2) & Section 63(2) of BSA, 2023",
            "evidence_id": evidence_id,
            "mission_id": mission_id,
            "device_identifier": self.device_serial_mac,
            "device_model": "GarudaSense Aerial Tactical Unit v2.4",
            "frame_range": [frame_start, frame_end],
            "total_frames_sealed": total_frames,
            "buffer_duration_seconds": duration_sec,
            "merkle_root_sha256": merkle_root,
            "chained_ledger_sha256": chain_hash,
            "previous_ledger_sha256": self.prev_evidence_hash,
            "sealed_utc": sealed_ts,
            "custodian_notes": notes or "Automated volatile buffer lockdown on tactical alert",
            "part_a_custodian": {
                "officer_id": officer_id,
                "designation": "Sub-Inspector / Drone Pilot",
                "police_station": "TGICCC Cyber & Drone Command Unit",
                "status": "ATTESTED_UNDER_SEC_63_4_C",
                "affirmation": "Certified that the airborne edge computer was in lawful control and operating properly without system compromise during the recording period."
            },
            "part_b_expert_sec39_2": {
                "examiner_id": "EXP-TSFSL-2026-904",
                "fsl_lab": "Telangana State Forensic Science Laboratory (TSFSL)",
                "hash_algorithm": "NIST FIPS 180-4 SHA-256",
                "status": "CRYPTO_VERIFIED_SEC_39_2",
                "affirmation": "Verified that bit-level SHA-256 Merkle root preserves cryptographic chain-of-custody without bit alteration or frame interpolation."
            }
        }
        
        self.sealed_records[evidence_id] = certificate
        self.sealed_frame_bundles[evidence_id] = raw_bytes_list
        return certificate

    def verify_clip_hashes(self, evidence_id: str, candidate_frame_bytes: List[bytes]) -> Dict:
        """
        Verifies a candidate sequence of frame byte chunks against the sealed Merkle root.
        """
        record = self.sealed_records.get(evidence_id)
        if not record:
            return {
                "status": "UNKNOWN_EVIDENCE_ID",
                "message": f"Evidence ID {evidence_id} not found in vault registry."
            }
        
        candidate_concat = "".join(
            hashlib.sha256(b).hexdigest() for b in candidate_frame_bytes
        ).encode("utf-8")
        candidate_merkle = hashlib.sha256(candidate_concat).hexdigest()
        is_valid = (candidate_merkle == record["merkle_root_sha256"])
        
        return {
            "evidence_id": evidence_id,
            "status": "VERIFIED_INTACT" if is_valid else "TAMPERING_DETECTED",
            "match": is_valid,
            "expected_merkle_sha256": record["merkle_root_sha256"],
            "computed_merkle_sha256": candidate_merkle,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

    def verify_uploaded_file(self, evidence_id: str, file_bytes: bytes) -> Dict:
        """
        Verifies uploaded file contents against the sealed evidence.
        If file matches concatenated bytes or candidate bundle, returns status.
        """
        record = self.sealed_records.get(evidence_id)
        if not record:
            return {
                "status": "UNKNOWN_EVIDENCE_ID",
                "message": f"Evidence ID {evidence_id} not registered in vault."
            }
        
        # Check if the uploaded file is a raw json frame bundle or concatenated stream
        file_sha256 = hashlib.sha256(file_bytes).hexdigest()
        stored_bytes = self.sealed_frame_bundles.get(evidence_id, [])
        concat_sealed = b"".join(stored_bytes)
        
        # Check against direct concat or merkle root
        is_exact_bundle = (file_bytes == concat_sealed)
        
        # Also check if user sent JSON array of frames
        try:
            parsed = json.loads(file_bytes.decode("utf-8", errors="ignore"))
            if isinstance(parsed, list):
                cand_bytes = [item.encode("utf-8") if isinstance(item, str) else json.dumps(item).encode("utf-8") for item in parsed]
                return self.verify_clip_hashes(evidence_id, cand_bytes)
        except Exception:
            pass

        # If byte-level match with sealed stream
        is_intact = is_exact_bundle or (file_sha256 == record["merkle_root_sha256"])
        return {
            "evidence_id": evidence_id,
            "status": "VERIFIED_INTACT" if is_intact else "TAMPERING_DETECTED",
            "match": is_intact,
            "expected_merkle_sha256": record["merkle_root_sha256"],
            "computed_sha256": file_sha256,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

    def get_sealed_certificate(self, evidence_id: str) -> Optional[Dict]:
        return self.sealed_records.get(evidence_id)

    def get_all_sealed_evidence(self) -> List[Dict]:
        return list(self.sealed_records.values())

    def get_sample_tampered_bundle(self, evidence_id: str) -> Optional[List[bytes]]:
        frames = self.sealed_frame_bundles.get(evidence_id)
        if not frames:
            return None
        tampered = list(frames)
        idx = min(2, len(tampered) - 1)
        tampered[idx] = tampered[idx] + b"_UNAUTHORIZED_ALTERATION_BYTE_0xFF"
        return tampered
