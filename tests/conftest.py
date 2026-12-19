import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

fd, db_path = tempfile.mkstemp(prefix="meridian-", suffix=".db")
os.close(fd)
os.environ["MERIDIAN_DB"] = db_path
