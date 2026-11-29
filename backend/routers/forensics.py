from io import BytesIO
from pathlib import Path
from typing import Dict

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, Response

from backend.forensic_vault import atomic_file_write
from backend.routers.auth import get_current_user
from backend.schemas import ErrorResponse
from backend.security import enforce_upload_stream_size, seal_rate_limiter, validate_safe_id
from backend.state import HAS_REPORTLAB, audit_logger, generate_bsa63_pdf, get_db, get_vault

router = APIRouter(tags=["Forensics & BSA-63"])


@router.post(
    "/api/v1/evidence/seal/{mission_id}/{evidence_id}",
    responses={400: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 429: {"model": ErrorResponse}},
    summary="Seal volatile RAM frame buffer into BSA-2023 Section 63(4) bundle & PDF",
)
def seal_evidence(request: Request, mission_id: str, evidence_id: str, notes: str = Form(""), user: Dict = Depends(get_current_user)):
    seal_rate_limiter.check(request)
    mission_id = validate_safe_id(mission_id, "mission_id")
    evidence_id = validate_safe_id(evidence_id, "evidence_id")
    clean_notes = notes.strip()
    vault = get_vault()
    try:
        cert = vault.seal_incident(
            evidence_id=evidence_id,
            mission_id=mission_id,
            officer_id=user.get("username", ""),
            notes=clean_notes,
        )
        bundle_path = str(Path(vault.storage_dir) / cert["storage_files"]["original_file"])
        get_db().save_sealed_record(cert, file_path=bundle_path)
        if HAS_REPORTLAB:
            pdf_path = Path(vault.storage_dir) / f"{evidence_id}_BSA63.pdf"
            pdf_buf = BytesIO()
            generate_bsa63_pdf(cert, pdf_buf)
            with atomic_file_write(pdf_path, binary=True) as pdf_out:
                pdf_out.write(pdf_buf.getvalue())
            cert["pdf_download_url"] = f"/api/v1/evidence/{evidence_id}/download_pdf"
        else:
            cert["pdf_download_url"] = None
        cert["clip_download_url"] = f"/api/v1/evidence/{evidence_id}/download_clip"
        audit_logger.info(
            "EVIDENCE_SEAL mission=%s evidence=%s frames=%s sha256=%s officer=%s",
            mission_id,
            evidence_id,
            cert.get("total_frames_sealed"),
            cert.get("raw_file_sha256"),
            user.get("username", ""),
        )
        return cert
    except FileExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        msg = str(exc)
        if "no frames available" in msg.lower():
            raise HTTPException(
                status_code=409,
                detail="RAM ring buffer is empty; wait 1 second for live frames",
            ) from exc
        raise HTTPException(status_code=400, detail=msg) from exc


@router.get("/api/v1/evidence/list", summary="List all sealed BSA-2023 evidence artifacts")
def list_sealed_evidence():
    return get_vault().get_all_sealed_evidence()


@router.get("/api/v1/evidence/{evidence_id}/download_pdf", summary="Download BSA-2023 Section 63(4) certificate PDF")
@router.get("/api/v1/evidence/{evidence_id}/pdf", summary="Download BSA-2023 Section 63(4) certificate PDF")
def download_evidence_pdf(evidence_id: str):
    evidence_id = validate_safe_id(evidence_id, "evidence_id")
    if not HAS_REPORTLAB:
        raise HTTPException(status_code=501, detail="PDF generation requires ReportLab.")
    record = get_vault().get_sealed_certificate(evidence_id)
    if not record:
        raise HTTPException(status_code=404, detail="Unknown evidence record.")
    buffer = BytesIO()
    generate_bsa63_pdf(record, buffer)
    return Response(
        content=buffer.getvalue(),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="GarudaSense_BSA63_{record["evidence_id"]}.pdf"'},
    )


@router.post("/api/v1/evidence/verify", summary="Verify uploaded evidence file against sealed SHA-256 digest")
def verify_evidence(evidence_id: str = Form(...), file: UploadFile = File(...)):
    evidence_id = validate_safe_id(evidence_id, "evidence_id")
    enforce_upload_stream_size(file)
    vault = get_vault()
    if vault.get_sealed_certificate(evidence_id) is None:
        raise HTTPException(status_code=404, detail="Unknown evidence record.")
    filename = Path((file.filename or "candidate").replace(chr(92), "/")).name
    return vault.verify_stream(evidence_id, file.file, filename)


@router.post("/api/v1/evidence/{evidence_id}/verify-original", summary="Verify stored original evidence integrity on disk")
def verify_original(evidence_id: str):
    evidence_id = validate_safe_id(evidence_id, "evidence_id")
    result = get_vault().verify_file_on_disk(evidence_id)
    if result["status"] in {"UNKNOWN_EVIDENCE_ID", "FILE_NOT_FOUND_ON_DISK"}:
        raise HTTPException(status_code=404, detail=result["message"])
    return result


@router.get("/api/v1/evidence/{evidence_id}/bundle", summary="Download raw sealed BSA-2023 frame and evidence bundle")
@router.get("/api/v1/evidence/{evidence_id}/download_clip", summary="Download raw sealed BSA-2023 frame and evidence bundle")
def download_evidence_bundle(evidence_id: str):
    evidence_id = validate_safe_id(evidence_id, "evidence_id")
    path = get_vault().get_bundle_path(evidence_id)
    if not path or not Path(path).is_file():
        raise HTTPException(status_code=404, detail="Stored evidence file unavailable.")
    is_mp4 = path.lower().endswith(".mp4")
    media_type = "video/mp4" if is_mp4 else "application/octet-stream"
    ext = "mp4" if is_mp4 else "bin"
    return FileResponse(path, media_type=media_type, filename=f"GarudaSense_Sealed_{evidence_id}.{ext}")
