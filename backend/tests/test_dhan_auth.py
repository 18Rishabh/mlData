import asyncio
import base64
from datetime import timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import httpx
from app.services.broker_http import BrokerHTTP
from app.services.dhan_auth import DhanAuth, token_expiry
from app.services.market_data import utcnow

def jwt(hours):
    payload=base64.urlsafe_b64encode(json.dumps({"exp":int((utcnow()+timedelta(hours=hours)).timestamp())}).encode()).decode().rstrip("=")
    return "header."+payload+".signature"

class RenewalTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=TemporaryDirectory()
        self.old=jwt(1);self.new=jwt(24);self.calls=[]
        self.cfg=SimpleNamespace(dhan_client_id="client",dhan_access_token=self.old,dhan_auto_renew=True,dhan_token_store_path=str(Path(self.tmp.name)/"private"/"token.json"))
        self.response=httpx.Response(200,json={"accessToken":self.new})
        def handler(request):
            self.calls.append(request)
            return self.response
        self.http=BrokerHTTP("Dhan","https://api.dhan.co/v2/",{},client=httpx.AsyncClient(base_url="https://api.dhan.co/v2/",transport=httpx.MockTransport(handler)))
        self.auth=DhanAuth(self.cfg,self.http,asyncio.Lock())
    async def asyncTearDown(self):
        await self.auth.close();await self.http.close();self.tmp.cleanup()
    async def test_broker_code_diagnostics_never_copy_secret_messages(self):
        for code,expected in [('DH-906','DH-906'),(self.old,None),('PRIVATE_SECRET',None)]:
            self.auth.next_attempt=None
            self.response=httpx.Response(400,json={'errorCode':code,'errorMessage':self.old})
            await self.auth.tick()
            status=self.auth.status()
            self.assertEqual(status['broker_code'],expected)
            self.assertNotIn(self.old,str(status))
            self.assertNotIn('PRIVATE_SECRET',str(status))

    async def test_rotation_is_persisted_and_restart_uses_replacement(self):
        await asyncio.gather(self.auth.tick(),self.auth.tick())
        self.assertEqual(len(self.calls),1)
        self.assertEqual(self.calls[0].url.path,"/v2/RenewToken")
        self.assertEqual(self.calls[0].headers["access-token"],self.old)
        self.assertEqual(self.calls[0].headers["dhanClientId"],"client")
        self.assertEqual(self.http.client.headers["access-token"],self.new)
        restored=DhanAuth(self.cfg,self.http,asyncio.Lock())
        self.assertEqual(restored.token,self.new)
        self.assertNotIn(self.new,str(restored.status()))
        self.cfg.dhan_access_token=jwt(20)
        changed=DhanAuth(self.cfg,self.http,asyncio.Lock())
        self.assertEqual(changed.token,self.cfg.dhan_access_token)
    async def test_disk_failure_retries_persistence_without_rotating_again(self):
        with patch.object(self.auth,"save",side_effect=OSError("private detail")):
            await self.auth.tick()
        self.assertEqual(self.auth.token,self.new)
        self.assertTrue(self.auth.pending)
        self.assertNotIn("private detail",self.auth.error)
        await self.auth.tick()
        self.assertIsNone(self.auth.pending)
        self.assertEqual(len(self.calls),1)
    async def test_storage_recovery_preserves_unknown_expiry_warning(self):
        self.response=httpx.Response(200,json={"accessToken":"replacement-without-expiry"})
        with patch.object(self.auth,"save",side_effect=OSError("private detail")):
            await self.auth.tick()
        await self.auth.tick()
        self.assertIsNone(self.auth.pending)
        self.assertIn("without usable expiry",self.auth.error)
        self.assertEqual(len(self.calls),1)
        self.assertIsNone(self.auth.status()["renewal_due_at"])

    async def test_schedule_tracks_window_retry_and_success(self):
        self.assertEqual(self.auth.status()["renewal_due_at"],self.auth.expires_at-timedelta(hours=2))
        self.response=httpx.Response(503,json={})
        await self.auth.tick()
        self.assertEqual(self.auth.status()["renewal_due_at"],self.auth.next_attempt)
        self.auth.next_attempt=utcnow()-timedelta(seconds=1)
        self.response=httpx.Response(200,json={"accessToken":self.new})
        await self.auth.tick()
        self.assertIsNone(self.auth.status()["next_attempt_at"])
        self.assertEqual(self.auth.status()["renewal_due_at"],self.auth.expires_at-timedelta(hours=2))
        self.cfg.dhan_auto_renew=False
        self.assertIsNone(self.auth.status()["renewal_due_at"])
    async def test_broker_failure_is_sanitized_and_cooled_down(self):
        self.response=httpx.Response(401,json={"secret":self.old})
        await self.auth.tick();await self.auth.tick()
        self.assertEqual(len(self.calls),1)
        self.assertEqual(self.auth.token,self.old)
        self.assertNotIn(self.old,self.auth.error)
        self.assertEqual(self.auth.status()["broker_status"],401)
        self.assertEqual(self.auth.status()["failure_kind"],"http_error")
        self.assertIsNotNone(self.auth.status()["last_attempt_at"])
        self.assertFalse(Path(self.cfg.dhan_token_store_path).exists())
    async def test_retry_recovers_after_cooldown(self):
        self.response=httpx.Response(503,json={"secret":self.old})
        await self.auth.tick()
        self.response=httpx.Response(200,json={"accessToken":self.new})
        self.auth.next_attempt=utcnow()-timedelta(seconds=1)
        await self.auth.tick()
        self.assertEqual(len(self.calls),2)
        self.assertIsNone(self.auth.error)
        self.assertIsNone(self.auth.broker_status)
        self.assertIsNone(self.auth.failure_kind)
        self.assertEqual(self.auth.token,self.new)
        self.assertTrue(Path(self.cfg.dhan_token_store_path).exists())
    async def test_invalid_responses_are_classified_without_exposing_body(self):
        for response,kind in [(httpx.Response(200,text=self.old),"invalid_json"),
                              (httpx.Response(200,json={"secret":self.old}),"missing_token"),
                              (httpx.Response(200,json={"status":"failure","secret":self.old}),"broker_rejected")]:
            self.response=response
            self.auth.next_attempt=None
            await self.auth.tick()
            self.assertEqual(self.auth.failure_kind,kind)
            self.assertNotIn(self.old,str(self.auth.status()))
    async def test_transport_failure_and_unknown_exception_do_not_leak_secrets(self):
        for exc,kind in [(httpx.ConnectError(self.old),"connection"),(httpx.ReadTimeout(self.old),"timeout"),(RuntimeError(self.old),"unexpected_error")]:
            self.auth.next_attempt=None
            with patch.object(self.http.client,"request",side_effect=exc):
                await self.auth.tick()
            self.assertEqual(self.auth.failure_kind,kind)
            self.assertNotIn(self.old,str(self.auth.status()))
    async def test_disabled_early_expired_and_unknown_never_renew(self):
        self.cfg.dhan_auto_renew=False
        await self.auth.tick()
        self.cfg.dhan_auto_renew=True
        self.auth.expires_at=utcnow()+timedelta(hours=5)
        await self.auth.tick()
        self.auth.expires_at=utcnow()-timedelta(seconds=1)
        await self.auth.tick()
        self.assertIn("expired",self.auth.error)
        self.auth.expires_at=None
        await self.auth.tick()
        self.assertIn("unknown",self.auth.error)
        self.assertEqual(self.calls,[])
    async def test_invalid_expiry_metadata_is_safe(self):
        for token in ("invalid", "header.W10.signature", "header.bnVsbA.signature", "header.eyJleHAiOnRydWV9.signature"):
            self.assertIsNone(token_expiry(token))

    async def test_only_one_local_owner(self):
        self.auth.acquire_owner()
        other=DhanAuth(self.cfg,self.http,asyncio.Lock())
        with self.assertRaises(RuntimeError):
            other.acquire_owner()
        await other.close()

    async def test_operator_renewal_requires_owner_and_preserves_guards(self):
        self.auth.expires_at=utcnow()+timedelta(hours=8)
        with self.assertRaises(RuntimeError):
            await self.auth.tick(force=True)
        self.auth.acquire_owner()
        await self.auth.tick()
        self.assertEqual(len(self.calls),0)
        await self.auth.tick(force=True)
        self.assertEqual(len(self.calls),1)
        self.assertEqual(self.auth.token,self.new)
        self.assertIsNone(self.auth.pending)
        self.auth.expires_at=utcnow()-timedelta(seconds=1)
        await self.auth.tick(force=True)
        self.assertEqual(len(self.calls),1)

    async def test_renew_endpoint_token_field_persists_across_restart(self):
        self.response=httpx.Response(200,json={"token":self.new})
        await self.auth.tick()
        self.assertEqual(self.auth.token,self.new)
        self.assertEqual(self.auth.expires_at,token_expiry(self.new))
        self.assertIsNone(self.auth.pending)
        self.assertIsNone(self.auth.failure_kind)
        restored=DhanAuth(self.cfg,self.http,asyncio.Lock())
        self.assertEqual(restored.token,self.new)
        self.assertEqual(restored.last_renewed_at,self.auth.last_renewed_at)
        self.assertNotIn(self.new,str(restored.status()))
        await restored.close()
