"""Single-owner renewal for active Dhan Web tokens; secrets never enter status."""
import asyncio
import base64
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
import re
from pathlib import Path
import tempfile
from app.services.market_data import utcnow, timestamp, ProviderError
from app.services.renewal_audit import RenewalAudit

def token_expiry(token):
    # Unverified JWT payload is used ONLY for scheduling, never authorization.
    try:
        payload=token.split(".")[1]
        data=json.loads(base64.urlsafe_b64decode(payload+"="*(-len(payload)%4)))
        if not isinstance(data,dict):
            return None
        value=data.get("exp")
        if isinstance(value,bool) or not isinstance(value,(int,float)):
            return None
        return datetime.fromtimestamp(value,timezone.utc)
    except (ValueError,IndexError,TypeError,OverflowError,OSError):
        return None

class DhanAuth:
    def __init__(self,config,http,gate):
        self.config=config
        self.http=http
        self.gate=gate
        self.path=Path(config.dhan_token_store_path)
        self.audit=RenewalAudit(self.path)
        self.seed_hash=hashlib.sha256((config.dhan_client_id+"|"+config.dhan_access_token).encode()).hexdigest()
        self.token=config.dhan_access_token
        self.expires_at=token_expiry(self.token)
        self.error=None
        self.last_renewed_at=None
        self.next_attempt=None
        self.last_attempt_at=None
        self.failure_kind=None
        self.broker_status=None
        self.broker_code=None
        self.pending=None
        self.task=None
        self.lock_file=None
        self.on_problem=None
        self.stopped=False
        self.tick_gate=asyncio.Lock()
        self.load_saved()
        self.apply()

    def load_saved(self):
        try:
            if not self.path.exists():
                return
            data=json.loads(self.path.read_text(encoding="utf-8"))
            if data.get("seed_hash")==self.seed_hash and isinstance(data.get("token"),str) and data["token"]:
                self.token=data["token"]
                self.expires_at=timestamp(data.get("expires_at")) or token_expiry(self.token)
                self.last_renewed_at=timestamp(data.get("renewed_at"))
        except Exception:
            self.error="Saved Dhan credential could not be read. Check the private token store."

    def apply(self):
        self.http.client.headers["access-token"]=self.token

    def acquire_owner(self):
        self.path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        self.lock_file=open(self.path.with_suffix(".lock"),"a+b")
        try:
            self.lock_file.seek(0)
            if os.name=="nt":
                import msvcrt
                if self.lock_file.read(1)==b"":
                    self.lock_file.write(b"0");self.lock_file.flush()
                self.lock_file.seek(0)
                msvcrt.locking(self.lock_file.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(self.lock_file.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except Exception:
            self.lock_file.close();self.lock_file=None
            raise RuntimeError("Dhan renewal already has an owner, or its lock is unavailable.") from None

    def save(self,payload):
        self.path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        fd,name=tempfile.mkstemp(prefix=".dhan-",dir=self.path.parent)
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as stream:
                json.dump(payload,stream)
                stream.flush();os.fsync(stream.fileno())
            os.chmod(name,0o600)
            os.replace(name,self.path)
        finally:
            if os.path.exists(name):
                os.unlink(name)

    async def problem(self,message):
        changed=self.error!=message
        self.error=message
        if changed and self.on_problem:
            try:
                await self.on_problem(message)
            except Exception:
                pass

    async def start(self,on_problem=None):
        self.on_problem=on_problem
        if not self.config.dhan_auto_renew:
            return
        try:
            self.acquire_owner()
        except Exception:
            await self.problem("Automatic renewal paused: another process owns renewal or the private lock cannot be created.")
            self.stopped=True
            return
        self.task=asyncio.create_task(self.run())

    async def tick(self, *, force=False):
        async with self.tick_gate:
            if not self.config.dhan_auto_renew or self.stopped:
                return
            # Explicit operator test may bypass timing, but must hold ownership.
            if force and self.lock_file is None:
                raise RuntimeError("Manual renewal requires the exclusive renewal lock.")
            now=utcnow()
            # After a successful broker rotation, retry DISK persistence, not renewal.
            if self.pending:
                try:
                    await asyncio.to_thread(self.save,self.pending)
                    self.pending=None;self.error=None
                    if not self.expires_at or self.expires_at<=now:
                        await self.problem("Dhan returned a replacement token without usable expiry metadata. Check authentication before the next session.")
                except Exception:
                    await self.problem("New Dhan token is active in memory but could not be saved. Keep this process running and fix private storage.")
                return
            if self.next_attempt and now<self.next_attempt:
                return
            if not self.expires_at:
                await self.problem("Dhan token expiry is unknown. Automatic renewal requires a valid Dhan Web token with expiry metadata.")
                return
            if self.expires_at<=now:
                await self.problem("Dhan token has expired. Generate a new token, update .env and restart; expired tokens cannot be renewed.")
                return
            if not force and self.expires_at-now>timedelta(hours=2):
                return
            self.next_attempt=now+timedelta(minutes=5)
            self.last_attempt_at=now
            self.failure_kind=None
            self.broker_status=None
            self.broker_code=None
            try:
                async with self.gate:
                    payload=await self.http.request("GET","RenewToken",headers={"dhanClientId":self.config.dhan_client_id})
                    value=payload.get("accessToken")
                    # RenewToken can return `token`, unlike token generation.
                    if not isinstance(value,str) or not value:
                        value=payload.get("token")
                    if not isinstance(value,str) or not value:
                        raise ProviderError("Missing renewed token", failure_kind="missing_token")
                    # Rotation already happened: preserve the returned token even if expiry is absent.
                    self.token=value
                    self.expires_at=timestamp(payload.get("expiryTime")) or token_expiry(value)
                    self.last_renewed_at=now
                    self.next_attempt=None
                    self.apply()
                    self.pending={"seed_hash":self.seed_hash,"token":value,
                        "expires_at":self.expires_at.isoformat() if self.expires_at else None,
                        "renewed_at":now.isoformat()}
                await asyncio.to_thread(self.audit.record,now,"success")
                try:
                    await asyncio.to_thread(self.save,self.pending)
                    self.pending=None
                except Exception:
                    await self.problem("New Dhan token is active in memory but could not be saved. Keep this process running and fix private storage.")
                    return
                self.error=None
                if not self.expires_at or self.expires_at<=now:
                    await self.problem("Dhan returned a replacement token without usable expiry metadata. Check authentication before the next session.")
            except Exception as exc:
                # Never expose exception text, broker bodies, headers or credential values.
                allowed={"timeout","connection","http_error","invalid_json","invalid_structure","broker_rejected","missing_token"}
                kind=exc.failure_kind if isinstance(exc,ProviderError) else None
                self.failure_kind=kind if kind in allowed else "unexpected_error"
                status=exc.broker_status if isinstance(exc,ProviderError) else None
                self.broker_status=status if type(status) is int and 100<=status<=599 else None
                code=getattr(exc,"broker_code",None)
                self.broker_code=code if isinstance(code,str) and re.fullmatch(r"DH-\d{3}",code) else None
                await asyncio.to_thread(self.audit.record,now,self.failure_kind,self.broker_status,self.broker_code)
                reason=f"HTTP {self.broker_status}" if self.broker_status else self.failure_kind.replace("_"," ")
                if self.broker_code: reason += " / " + self.broker_code
                await self.problem(f"Dhan token renewal failed ({reason}). Check connectivity and that the token was generated in Dhan Web. Retry is scheduled in five minutes.")

    async def run(self):
        while True:
            await self.tick()
            await asyncio.sleep(60)

    def status(self):
        scheduled = None
        if self.config.dhan_auto_renew and not self.stopped and self.expires_at and self.expires_at>utcnow() and not self.pending:
            scheduled=self.next_attempt or self.expires_at-timedelta(hours=2)
        return {"auto_renew_enabled":self.config.dhan_auto_renew,
            "renewal_owner":self.lock_file is not None,"expires_at":self.expires_at,
            "last_renewed_at":self.last_renewed_at,"persistence_pending":bool(self.pending),
            "last_attempt_at":self.last_attempt_at,"next_attempt_at":self.next_attempt if scheduled else None,
            "renewal_due_at":scheduled,
            "failure_kind":self.failure_kind,"broker_status":self.broker_status,"broker_code":self.broker_code,
            "error":self.error,"renewal_history":list(self.audit.items),
            "renewal_history_error":self.audit.error}

    async def close(self):
        if self.task:
            self.task.cancel();await asyncio.gather(self.task,return_exceptions=True)
        if self.lock_file:
            self.lock_file.close();self.lock_file=None
