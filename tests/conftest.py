"""Keep test resets and evidence writes away from a presenter's data."""
import os
import tempfile
from pathlib import Path


# Backend modules open the database and audit logger during test collection.
# Windows can retain open handles until interpreter shutdown.
_runtime = Path(tempfile.mkdtemp(prefix="garudasense-pytest-"))
for _key, _path in {
    "DB_PATH": "test.db",
    "UPLOADS_DIR": "uploads",
    "EVIDENCE_DIR": "evidence",
    "LOGS_DIR": "logs",
}.items():
    os.environ["GARUDASENSE_" + _key] = str(_runtime / _path)
