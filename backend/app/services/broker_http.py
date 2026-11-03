"""Small async data-only transport. Never return raw broker bodies or auth URLs."""
import asyncio
import re
import httpx
from app.services.market_data import ProviderError


class BrokerHTTP:
    def __init__(self, name: str, base_url: str, headers: dict, client=None):
        self.name = name
        self.client = client or httpx.AsyncClient(
            base_url=base_url, headers=headers, timeout=httpx.Timeout(12, connect=5),
            limits=httpx.Limits(max_connections=4, max_keepalive_connections=4),
        )
        self.gate = asyncio.Semaphore(4)

    async def request(self, method: str, path: str, **kwargs):
        try:
            async with self.gate:
                response = await self.client.request(method, path, **kwargs)
        except httpx.TimeoutException:
            raise ProviderError(f"{self.name}: market-data request timed out", status_code=504, failure_kind="timeout") from None
        except httpx.RequestError:
            raise ProviderError(f"{self.name}: market-data connection failed", failure_kind="connection") from None
        if not response.is_success:
            status = response.status_code
            code = ""
            broker_code = None
            try:
                body = response.json()
                candidate = str(body.get("errorCode", "")) if isinstance(body, dict) else ""
                if re.fullmatch(r"DH-\d{3}", candidate):
                    broker_code = candidate
                    code = f" ({candidate})"
            except ValueError:
                pass
            hint = {401: "check access-token validity", 403: "check data access and request permissions",
                    429: "broker rate limit; refresh is cooling down"}.get(status, "check broker request parameters and service status")
            try:
                retry = min(300, max(3, float(response.headers.get("Retry-After", 3))))
            except ValueError:
                retry = 3
            raise ProviderError(f"{self.name}: HTTP {status}{code}; {hint}",
                                status_code=503 if status == 429 else 502, retry_after=retry, broker_status=status, failure_kind="http_error", broker_code=broker_code)
        try:
            payload = response.json()
        except ValueError:
            raise ProviderError(f"{self.name}: response was not JSON", failure_kind="invalid_json") from None
        if not isinstance(payload, dict):
            raise ProviderError(f"{self.name}: unexpected response structure", failure_kind="invalid_structure")
        if payload.get("status") in ("failure", "error"):
            raise ProviderError(f"{self.name}: broker reported a failed market-data request", failure_kind="broker_rejected")
        return payload

    async def close(self):
        await self.client.aclose()
