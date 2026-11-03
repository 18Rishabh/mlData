"""Read-only public RSS check; never load API keys, start workers or send alerts.

Run from backend: python -B -m scripts.check_news_sources
"""
import asyncio
import json
from time import monotonic
from app.services.news import NewsService


async def main():
    started = monotonic()
    service = NewsService()  # No Settings: optional keyed provider remains disabled.
    try:
        batch = await service.load()
        print(json.dumps({'checked_at': batch['checked_at'], 'seconds': round(monotonic()-started, 2),
                          'rss_sources': len(batch['sources'])-1, 'items': len(batch['items']),
                          'sources': batch['sources'],
                          'nse_examples': [{key: row.get(key) for key in ('title', 'source', 'published_at', 'publication_precision', 'relevance', 'assessment')}
                                           for row in batch['items'] if row['source'].startswith('NSE ')][:3]}, ensure_ascii=True))
    finally:
        await service.close()


if __name__ == '__main__':
    asyncio.run(main())
