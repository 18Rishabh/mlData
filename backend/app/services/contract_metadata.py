"""On-demand public instrument metadata; no broker credentials or guessed lot sizes."""
import asyncio
import csv
from datetime import date
from decimal import Decimal, InvalidOperation

import httpx

from app.services.cache import AsyncTTLCache
from app.services.market_data import IST, utcnow

MASTER_URL = "https://images.dhan.co/api-data/api-scrip-master-detailed.csv"
FIELDS = {"EXCH_ID", "SEGMENT", "SECURITY_ID", "INSTRUMENT", "UNDERLYING_SYMBOL",
          "LOT_SIZE", "SM_EXPIRY_DATE", "STRIKE_PRICE", "OPTION_TYPE"}
EXCHANGES = {"NIFTY": "NSE", "BANKNIFTY": "NSE", "SENSEX": "BSE"}


def add_record(records, row):
    if row.get("INSTRUMENT") != "OPTIDX" or row.get("UNDERLYING_SYMBOL") not in EXCHANGES:
        return
    key = (row.get("EXCH_ID"), row.get("SECURITY_ID"))
    record = None
    try:
        lot, strike = Decimal(row["LOT_SIZE"]), Decimal(row["STRIKE_PRICE"])
        expiry = date.fromisoformat(row["SM_EXPIRY_DATE"]).isoformat()
        if (row["SEGMENT"] == "D" and key[0] == EXCHANGES[row["UNDERLYING_SYMBOL"]]
                and str(key[1]).isdigit() and int(key[1]) > 0 and row["OPTION_TYPE"] in ("CE", "PE")
                and lot.is_finite() and lot == lot.to_integral_value() and 0 < lot <= 100000
                and strike.is_finite() and strike > 0):
            record = (row["UNDERLYING_SYMBOL"], expiry, strike, row["OPTION_TYPE"], int(lot))
    except (KeyError, ValueError, TypeError, InvalidOperation):
        pass
    # Conflicting duplicate identities remain unverified, including malformed rows.
    records[key] = record if key not in records or records[key] == record else None


def matching_lot(records, symbol, expiry, strike, side, security_id):
    record = records.get((EXCHANGES.get(symbol), security_id))
    if record and record[:4] == (symbol, expiry, Decimal(str(strike)), side.upper()):
        return record[4]
    return None


class ContractMetadata:
    def __init__(self, client=None):
        self.client = client or httpx.AsyncClient(timeout=httpx.Timeout(30, connect=5),
                                                limits=httpx.Limits(max_connections=1))
        self.cache = AsyncTTLCache(max_keys=2)

    async def _load(self):
        records, fields, buffer, size = {}, None, b"", 0
        async with self.client.stream("GET", MASTER_URL) as response:
            response.raise_for_status()
            async for chunk in response.aiter_bytes(65536):
                size += len(chunk)
                if size > 128 * 1024 * 1024:
                    raise ValueError("Instrument file exceeds limit")
                buffer += chunk
                lines = buffer.split(b"\n")
                buffer = lines.pop()
                if len(buffer) > 16384:
                    raise ValueError("Instrument row exceeds limit")
                for line in lines:
                    fields = self._line(line, fields, records)
                await asyncio.sleep(0)  # Parsing does not monopolize the market-data loop.
            if buffer:
                fields = self._line(buffer, fields, records)
        if not fields or not any(records.values()):
            raise ValueError("No index option metadata")
        return records, utcnow()

    @staticmethod
    def _line(line, fields, records):
        if not line.strip():
            return fields
        if len(line) > 16384:
            raise ValueError("Instrument row exceeds limit")
        cells = next(csv.reader([line.decode("utf-8-sig")], strict=True))
        if fields is None:
            if not FIELDS.issubset(cells) or len(set(cells)) != len(cells):
                raise ValueError("Instrument schema unavailable")
            return cells
        if len(cells) != len(fields):
            raise ValueError("Malformed instrument row")
        add_record(records, dict(zip(fields, cells)))
        return fields

    async def enrich(self, chain):
        # Copy: explorer enrichment must not mutate cached monitoring snapshots.
        result = chain.model_copy(deep=True)
        for row in result.rows:
            row.ce_lot_size = row.pe_lot_size = None
        try:
            today = utcnow().astimezone(IST).date()
            records, fetched = await self.cache.get(str(today), 3600, self._load, error_ttl=300)
            now = utcnow()
            if fetched.astimezone(IST).date() != now.astimezone(IST).date() or not 0 <= (now-fetched).total_seconds() <= 3600:
                raise ValueError("Instrument metadata expired")
            for row in result.rows:
                for side in ("ce", "pe"):
                    setattr(row, side+"_lot_size", matching_lot(records, result.symbol, result.expiry,
                            row.strike, side, getattr(row, side+"_security_id")))
            return {"options": result, "metadata_at": fetched, "metadata_error": None}
        except Exception:
            # No raw HTTP body, URL, exception or stale cached lot size leaves this boundary.
            for row in result.rows:
                row.ce_lot_size = row.pe_lot_size = None
            return {"options": result, "metadata_at": None,
                    "metadata_error": "Lot metadata unavailable; per-lot totals are withheld."}

    async def close(self):
        await self.cache.close()
        await self.client.aclose()
