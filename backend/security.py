import os
import re
import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict

from fastapi import HTTPException, Request, UploadFile

SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{3,64}$")

MAX_WATCHLIST_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_MEDIA_UPLOAD_BYTES = 200 * 1024 * 1024    # 200 MB
MAX_EVIDENCE_VERIFY_BYTES = 200 * 1024 * 1024 # 200 MB


def validate_safe_id(value: str, field_name: str = "id") -> str:
    """Strip outer whitespace, reject empty strings (422), and enforce strict identifier allowlist (400)."""
    if not isinstance(value, str) or not value.strip():
        raise HTTPException(
            status_code=422,
            detail=f"{field_name} must be a non-empty string.",
        )
    cleaned = value.strip()
    if not SAFE_ID_RE.fullmatch(cleaned):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid {field_name}: must match ^[A-Za-z0-9_-]{{3,64}}$.",
        )
    return cleaned


def validate_image_bytes(data: bytes, max_bytes: int = MAX_WATCHLIST_IMAGE_BYTES) -> bytes:
    """Enforce file-size cap and JPEG/PNG magic-byte signature."""
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Image exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.",
        )
    is_jpeg = data.startswith(b"\xff\xd8\xff")
    is_png = data.startswith(b"\x89PNG\r\n\x1a\n")
    if not (is_jpeg or is_png):
        raise HTTPException(
            status_code=415,
            detail="Unsupported image media type. Magic bytes must match JPEG or PNG.",
        )
    return data


def validate_video_header(header: bytes) -> None:
    """Enforce MP4/MOV/AVI/MKV magic-byte signature on video header bytes."""
    is_mp4_mov = len(header) >= 12 and header[4:8] == b"ftyp"
    is_avi = header.startswith(b"RIFF") and len(header) >= 12 and header[8:12] == b"AVI "
    is_mkv_webm = header.startswith(b"\x1a\x45\xdf\xa3")
    if not (is_mp4_mov or is_avi or is_mkv_webm):
        raise HTTPException(
            status_code=415,
            detail="Unsupported video media type. Magic bytes must match MP4, MOV, AVI, or MKV.",
        )


async def save_validated_video_upload(
    upload_file: UploadFile,
    dest_path: str,
    max_bytes: int = MAX_MEDIA_UPLOAD_BYTES,
) -> int:
    """Stream an uploaded video to disk with magic-byte and size-cap enforcement."""
    total_bytes = 0
    chunk_size = 1024 * 1024
    first_chunk = True
    try:
        with open(dest_path, "wb") as out:
            while True:
                chunk = await upload_file.read(chunk_size)
                if not chunk:
                    break
                if first_chunk:
                    validate_video_header(chunk)
                    first_chunk = False
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Video upload exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.",
                    )
                out.write(chunk)
        if first_chunk:
            raise HTTPException(
                status_code=415,
                detail="Unsupported video media type: empty file.",
            )
        return total_bytes
    except Exception:
        if os.path.exists(dest_path):
            try:
                os.remove(dest_path)
            except OSError:
                pass
        raise


def enforce_upload_stream_size(upload_file: UploadFile, max_bytes: int = MAX_EVIDENCE_VERIFY_BYTES) -> None:
    """Verify UploadFile stream size does not exceed max_bytes and rewind to start."""
    file_obj = upload_file.file
    pos = file_obj.tell()
    file_obj.seek(0, os.SEEK_END)
    size = file_obj.tell()
    file_obj.seek(pos)
    if size > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Uploaded file exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.",
        )


class InMemoryRateLimiter:
    """Thread-safe sliding-window per-IP rate limiter."""

    def __init__(self, max_requests: int = 20, window_seconds: int = 60, name: str = "endpoint"):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.name = name
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, request: Request) -> None:
        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._hits[client_ip]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_requests:
                raise HTTPException(
                    status_code=429,
                    detail=f"Rate limit exceeded for {self.name}: max {self.max_requests} requests per {self.window_seconds}s.",
                )
            q.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


login_rate_limiter = InMemoryRateLimiter(max_requests=20, window_seconds=60, name="/api/v1/auth/login")
seal_rate_limiter = InMemoryRateLimiter(max_requests=20, window_seconds=60, name="/api/v1/evidence/seal")
