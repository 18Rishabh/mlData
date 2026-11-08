"""Read-only chain greeks endpoint.

Reads the current option chain through the existing provider (cached, read-only) and returns
Black-76 IV and greeks on mid prices with explicit null reasons. No order, no account, no write.
"""
from datetime import datetime

from fastapi import APIRouter, Query, Request

from app.api.routes import normalize_symbol, service
from app.services.chain_greeks import DEFAULT_RATE, IST, chain_dict, chain_greeks

router = APIRouter(prefix="/api/v1")


@router.get("/options/greeks")
async def option_greeks(
    request: Request,
    symbol: str = Query(..., min_length=1, max_length=20),
    expiry: str | None = Query(None, description="Expiry YYYY-MM-DD from the provider's list"),
    rate: float = Query(DEFAULT_RATE, ge=-0.05, le=0.5, description="Risk-free rate assumption (decimal)"),
) -> dict:
    normalized = normalize_symbol(symbol, request)
    chain = await service(request).provider.option_chain(normalized, expiry)
    return chain_greeks(chain_dict(chain), datetime.now(IST), rate=rate)
