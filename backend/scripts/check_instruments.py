"""Verify configured index IDs against Dhan's public instrument list."""
import asyncio
import csv
import io
import httpx
from app.core.config import settings


async def main():
    async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
        response=await client.get("https://api.dhan.co/v2/instrument/IDX_I")
        if not response.is_success:
            print("Public instrument list HTTP status:", response.status_code)
            return
    rows=list(csv.DictReader(io.StringIO(response.text)))
    found=[]
    for row in rows:
        name=row.get("SYMBOL_NAME",row.get("SM_SYMBOL_NAME","")).strip().upper()
        display=row.get("DISPLAY_NAME",row.get("SEM_CUSTOM_SYMBOL","")).strip().upper()
        if name in {"NIFTY","BANKNIFTY","NIFTY 50","NIFTY BANK","SENSEX"} or display in {"NIFTY 50","NIFTY BANK","SENSEX"}:
            found.append({key:row.get(key) for key in ("SECURITY_ID","SEM_SMST_SECURITY_ID","SYMBOL_NAME","SM_SYMBOL_NAME","DISPLAY_NAME","EXCH_ID","SEGMENT") if key in row})
    print("Configured IDs:", {"NIFTY":settings.dhan_nifty_security_id,"BANKNIFTY":settings.dhan_banknifty_security_id})
    print("Official index records:",found)
    if not found:
        raise RuntimeError("Instrument-list schema or index names require review")

    expected = {"NIFTY": settings.dhan_nifty_security_id, "BANKNIFTY": settings.dhan_banknifty_security_id, "SENSEX": settings.dhan_sensex_security_id}
    actual = {row.get("SYMBOL_NAME", row.get("SM_SYMBOL_NAME")): row.get("SECURITY_ID", row.get("SEM_SMST_SECURITY_ID")) for row in found}
    if any(actual.get(symbol) != security_id for symbol, security_id in expected.items() if security_id):
        raise RuntimeError("Configured IDs do not match the official instrument list")


if __name__=="__main__":
    asyncio.run(main())
