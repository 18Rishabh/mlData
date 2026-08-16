from fastapi import APIRouter, HTTPException
from app.services.provider import get_provider

router=APIRouter(prefix="/api/v1")

@router.get("/health")
async def health(): return {"status":"ok"}

@router.get("/market/nifty")
async def nifty_market():
    try: return await get_provider().market_snapshot()
    except Exception as e: raise HTTPException(status_code=502, detail=str(e))

@router.get("/options/nifty")
async def nifty_options():
    try: return await get_provider().option_chain()
    except Exception as e: raise HTTPException(status_code=502, detail=str(e))
