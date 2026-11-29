import hashlib
from pathlib import Path

from fastapi.testclient import TestClient

from backend import app as gateway
from backend.forensic_vault import BSA2023EvidenceVault


def test_uploaded_bytes_are_verified_independently_of_stored_copy(tmp_path, monkeypatch):
    vault = BSA2023EvidenceVault(storage_dir=str(tmp_path))
    monkeypatch.setattr(gateway, "vault", vault)
    with TestClient(gateway.app) as client:
        body = b"frame" * 250_000
        vault.ingest_frame_bytes(1, body)
        vault.seal_incident("EV-UPLOAD", "test")
        base = "/api/v1/evidence"
        record = {"evidence_id": "EV-UPLOAD"}
        bundle = client.get(f"{base}/EV-UPLOAD/bundle")
        assert bundle.content == body
        assert client.post(f"{base}/verify", data=record).status_code == 422

        for payload in [bundle.content, body[:-1] + b"x", b""]:
            response = client.post(f"{base}/verify", data=record, files={"file": ("candidate.bin", payload)})
            assert response.status_code == 200
            result = response.json()
            assert result["filename"] == "candidate.bin"
            assert result["candidate_size_bytes"] == len(payload)
            assert result["computed_sha256"] == hashlib.sha256(payload).hexdigest()
            assert result["match"] == (payload == body)
            if payload and payload != body:
                assert result["tamper_details"]["first_altered_byte_offset"] == len(body) - 1

        Path(vault.get_bundle_path("EV-UPLOAD")).write_bytes(b"changed on disk")
        assert not client.post(f"{base}/EV-UPLOAD/verify-original").json()["match"]
        assert client.post(f"{base}/verify", data=record, files={"file": ("copy.bin", body)}).json()["match"]
        missing = client.post(f"{base}/verify", data={"evidence_id": "missing"}, files={"file": ("x", body)})
        assert missing.status_code == 404

def test_seal_survives_restart_and_duplicate_is_rejected(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    import pytest

    first = BSA2023EvidenceVault(storage_dir=str(tmp_path))
    first.ingest_frame_bytes(7, b"real")
    first.ingest_frame_bytes(8, b"bundle")
    first.ring_buffer[0]["ts"] = "2026-11-28T11:00:01.100000+00:00"
    first.ring_buffer[1]["ts"] = "2026-11-28T11:00:03.350000+00:00"
    sealed = first.seal_incident("EV-RESTART", "mission")
    assert sealed["buffer_duration_seconds"] == 2.25
    assert sealed["signature_status"] == "unsigned"
    assert "part_b_expert_sec39_2" not in sealed
    restored = BSA2023EvidenceVault(storage_dir=str(tmp_path))
    assert restored.get_sealed_certificate("EV-RESTART") == sealed
    assert restored.verify_candidate_bytes("EV-RESTART", b"realbundle")["match"]
    assert restored.get_all_sealed_evidence() == [sealed]
    with pytest.raises(FileExistsError):
        restored.seal_incident("EV-RESTART", "mission")
    restored.ingest_frame_bytes(9, b"new")
    monkeypatch.setattr(gateway, "vault", restored)
    with TestClient(gateway.app) as client:
        assert client.post("/api/v1/evidence/seal/mission/EV-RESTART").status_code == 409
        report = client.get("/api/v1/evidence/EV-RESTART/pdf")
        assert report.content.startswith(b"%PDF")
        assert "GarudaSense_BSA63_EV-RESTART.pdf" in report.headers["content-disposition"]

    def attempt(vault):
        try:
            return vault.seal_incident("EV-NEW", "mission")
        except FileExistsError:
            return None

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(attempt, [first, restored]))
    assert len([r for r in results if r]) == 1
    assert first.get_sealed_certificate("EV-NEW")["previous_ledger_sha256"] == sealed["chained_ledger_sha256"]
    assert first.verify_file_on_disk("EV-RESTART")["match"]


def test_atomic_forensic_writes_and_utf8_cross_platform_io(tmp_path, monkeypatch):
    import ast
    import os
    import pytest

    # 1. Verify sealed .bin, metadata manifest JSON, and no leftover .tmp files
    storage = tmp_path / "vault_atomic"
    v = BSA2023EvidenceVault(storage_dir=str(storage))
    v.ingest_frame_bytes(1, b"ATOMIC_FRAME_BYTES")
    cert = v.seal_incident("EV-ATOMIC-01", "M-HYD-2026-01", "operator")
    bin_file = storage / "EV-ATOMIC-01_original.bin"
    manifest_file = storage / "EV-ATOMIC-01_manifest.json"
    assert bin_file.is_file() and bin_file.read_bytes() == b"ATOMIC_FRAME_BYTES"
    assert manifest_file.is_file() and "EV-ATOMIC-01" in manifest_file.read_text(encoding="utf-8")
    assert cert["storage_files"]["original_file"] == bin_file.name
    assert cert["storage_files"]["manifest_file"] == manifest_file.name
    assert list(storage.glob("*.tmp")) == []

    # 2. Simulated atomic swap crash must leave zero partial target or leftover .tmp files
    v.ingest_frame_bytes(2, b"CRASH_SIM_BYTES")

    def _boom_replace(src, dst):
        raise OSError("Simulated power loss during atomic replace")

    monkeypatch.setattr(os, "replace", _boom_replace)
    with pytest.raises(OSError, match="Simulated power loss"):
        v.seal_incident("EV-ATOMIC-FAIL", "M-HYD-2026-01", "operator")

    assert not (storage / "EV-ATOMIC-FAIL_original.bin").exists()
    assert not (storage / "EV-ATOMIC-FAIL_manifest.json").exists()
    assert list(storage.glob("*.tmp")) == []
    assert v.get_sealed_certificate("EV-ATOMIC-FAIL") is None

    # 3. Verify all text open()/read_text()/write_text() in backend/ and scripts/ specify encoding="utf-8"
    for folder in ("backend", "scripts"):
        for py_file in Path(folder).rglob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8-sig"), filename=str(py_file))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                fname = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", None)
                kw = {k.arg: k.value for k in node.keywords if k.arg}
                if fname == "open":
                    mode_node = node.args[1] if len(node.args) >= 2 else kw.get("mode")
                    mode = mode_node.value if isinstance(mode_node, ast.Constant) else "r"
                    if "b" not in str(mode):
                        enc = kw.get("encoding")
                        assert isinstance(enc, ast.Constant) and str(enc.value).lower() == "utf-8", (
                            f"{py_file}:{node.lineno} open() missing encoding='utf-8'"
                        )
                elif fname in {"read_text", "write_text"}:
                    enc = kw.get("encoding")
                    assert isinstance(enc, ast.Constant) and str(enc.value).lower() == "utf-8", (
                        f"{py_file}:{node.lineno} {fname}() missing encoding='utf-8'"
                    )

