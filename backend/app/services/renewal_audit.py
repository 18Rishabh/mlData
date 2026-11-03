"""Bounded, allowlisted renewal outcomes; never stores broker bodies or credentials."""
import json
import os
from pathlib import Path
import re
import tempfile
from app.services.market_data import timestamp

KINDS = {"success", "timeout", "connection", "http_error", "invalid_json",
         "invalid_structure", "broker_rejected", "missing_token", "unexpected_error"}


def clean(row):
    if not isinstance(row, dict) or row.get("outcome") not in KINDS:
        return None
    at = timestamp(row.get("at"))
    if at is None:
        return None
    status = row.get("http_status")
    code = row.get("broker_code")
    return {"at": at.isoformat(), "outcome": row["outcome"],
            "http_status": status if type(status) is int and 100 <= status <= 599 else None,
            "broker_code": code if isinstance(code, str) and re.fullmatch(r"DH-\d{3}", code) else None}


class RenewalAudit:
    def __init__(self, token_path):
        self.path = Path(token_path).with_suffix(".audit.json")
        self.items = []
        self.error = None
        try:
            if self.path.exists():
                if self.path.stat().st_size > 32768:
                    raise ValueError()
                rows = json.loads(self.path.read_text())
                if not isinstance(rows, list):
                    raise ValueError()
                self.items = [item for row in rows[-20:] if (item := clean(row))]
        except Exception:
            self.error = "Renewal history could not be read; current authentication is unaffected."

    def record(self, at, outcome, http_status=None, broker_code=None):
        item = clean(dict(at=at.isoformat(), outcome=outcome, http_status=http_status, broker_code=broker_code))
        if item is None:
            return
        self.items = (self.items + [item])[-20:]
        name = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            fd, name = tempfile.mkstemp(prefix="renewal-audit-", dir=self.path.parent)
            with os.fdopen(fd, "w") as stream:
                json.dump(self.items, stream)
                stream.flush()
                os.fsync(stream.fileno())
            os.chmod(name, 0o600)
            os.replace(name, self.path)
            self.error = None
        except Exception:
            self.error = "Renewal history could not be saved; current authentication is unaffected."
        finally:
            if name and os.path.exists(name):
                try:
                    os.unlink(name)
                except OSError:
                    pass
