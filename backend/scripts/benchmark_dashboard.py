"""Offline ASGI latency and concurrency check. No broker traffic or credentials."""
import asyncio
import statistics
import time
import httpx
from app.core.config import Settings
from app.main import create_app
from app.services.mock_provider import MockMarketProvider


async def main():
    app=create_app(Settings(_env_file=None,broker_provider="mock"),MockMarketProvider())
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://local") as client:
            batches=await asyncio.gather(*(client.get("/api/v1/dashboard/NIFTY") for _ in range(50)))
            assert all(response.status_code==200 for response in batches)
            revisions={response.json()["snapshot_id"] for response in batches}
            print("Concurrent requests:",len(batches),"unique snapshots:",len(revisions),"provider refreshes:",app.state.dashboard.refresh_count)
            assert len(revisions)==1 and app.state.dashboard.refresh_count==1
            latencies=[]
            payload_size=len(batches[0].content)
            for _ in range(1000):
                start=time.perf_counter()
                response=await client.get("/api/v1/dashboard/NIFTY")
                assert response.status_code==200
                latencies.append((time.perf_counter()-start)*1000)
            p95=sorted(latencies)[int(len(latencies)*0.95)-1]
            print(f"1000 local ASGI requests: median={statistics.median(latencies):.2f}ms p95={p95:.2f}ms payload={payload_size} bytes")
            print("These results exclude network and broker latency.")
            assert p95<100


if __name__=="__main__":
    asyncio.run(main())
