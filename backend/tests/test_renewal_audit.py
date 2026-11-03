import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from app.services.renewal_audit import RenewalAudit
from app.services.market_data import utcnow


class AuditTests(unittest.TestCase):
    def test_bounded_sanitized_restart_history(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'token.json';audit=RenewalAudit(path)
            for _ in range(25):audit.record(utcnow(),'http_error',400,'DH-906')
            audit.record(utcnow(),'success',None,'SECRET_TOKEN')
            restored=RenewalAudit(path)
            self.assertEqual(len(restored.items),20)
            self.assertEqual(restored.items[-1]['outcome'],'success')
            self.assertNotIn('SECRET_TOKEN',audit.path.read_text())
            self.assertFalse(path.exists())

    def test_corrupt_and_injected_history_does_not_leak(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'token.json';audit=RenewalAudit(path)
            audit.path.write_text(json.dumps([{'at':utcnow().isoformat(),'outcome':'http_error','http_status':'SECRET','broker_code':'SECRET','body':'SECRET'}]))
            restored=RenewalAudit(path)
            self.assertNotIn('SECRET',str(restored.items))
            audit.path.write_text('invalid SECRET')
            restored=RenewalAudit(path)
            self.assertEqual(restored.items,[])
            self.assertNotIn('SECRET',restored.error)

    def test_disk_error_preserves_in_memory_evidence_without_raising(self):
        with TemporaryDirectory() as tmp:
            audit=RenewalAudit(Path(tmp)/'token.json')
            with patch('app.services.renewal_audit.os.replace',side_effect=OSError('SECRET')):
                audit.record(utcnow(),'success')
            self.assertEqual(audit.items[-1]['outcome'],'success')
            self.assertNotIn('SECRET',audit.error)
