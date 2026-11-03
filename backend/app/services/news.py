"""Private RSS headline reader. Rules describe context, not predicted returns."""
import asyncio
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import hashlib
import re
from urllib.parse import urlsplit, urlunsplit
import xml.etree.ElementTree as ET
import httpx
from app.services.cache import AsyncTTLCache
from app.services.market_data import utcnow, IST
from app.services.news_relevance import market_relevance
from app.services.news_assessment import assess_news, OFFICIAL_SOURCES
from app.services.marketaux_news import MarketauxNews
from html import unescape
from app.services.news_text import publisher_summary


def polling_seconds(now=None):
    local = (now or utcnow()).astimezone(IST)
    return 30 if local.weekday() < 5 and (8, 30) <= (local.hour, local.minute) <= (16, 0) else 60

FEEDS = (
    ("Moneycontrol Hindi Markets", "https://hindi.moneycontrol.com/news/rss/feeds/markets.xml", "Markets"),
    ("Moneycontrol Hindi Economy", "https://hindi.moneycontrol.com/news/rss/feeds/economy.xml", "Economy"),
    ("CNBC TV18 Markets (English)", "https://www.cnbctv18.com/commonfeeds/v1/cne/rss/market.xml", "Markets"),
    ("CNBC TV18 Economy (English)", "https://www.cnbctv18.com/commonfeeds/v1/cne/rss/economy.xml", "Economy"),
    ("Mint Markets", "https://www.livemint.com/rss/markets", "Markets"),
    ("Mint Companies", "https://www.livemint.com/rss/companies", "Markets"),
    ("Mint News", "https://www.livemint.com/rss/news", "Global"),
    ("NDTV Profit", "https://feeds.feedburner.com/ndtvprofit-latest", "Global"),
    ("SEBI Releases", "https://www.sebi.gov.in/sebirss.xml", "Policy / regulation"),
    ("NSE Announcements", "https://nsearchives.nseindia.com/content/RSS/Online_announcements.xml", "Markets"),
    ("NSE Circulars", "https://nsearchives.nseindia.com/content/RSS/Circulars.xml", "Policy / regulation"),
    ("RBI Press Releases", "https://rbi.org.in/pressreleases_rss.xml", "Policy / regulation"),
    ("RBI Notifications", "https://rbi.org.in/notifications_rss.xml", "Policy / regulation"),
    ("ET Markets", "https://economictimes.indiatimes.com/markets/stocks/rssfeeds/2146842.cms", "Markets"),
    ("ET Commodities", "https://economictimes.indiatimes.com/markets/commodities/rssfeeds/1808152121.cms", "Commodities"),
    ("ET Economy", "https://economictimes.indiatimes.com/news/economy/rssfeeds/1373380680.cms", "Economy"),
    ("ET Politics", "https://economictimes.indiatimes.com/news/politics-and-nation/rssfeeds/1052732854.cms", "Politics"),
    ("BBC Business", "https://feeds.bbci.co.uk/news/business/rss.xml", "Global"),
    ("BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml", "Global"),
)
HOSTS = {"economictimes.indiatimes.com", "www.bbc.com", "www.bbc.co.uk", "bbc.com", "bbc.co.uk", "rbi.org.in", "www.rbi.org.in"}
HOSTS.update({"hindi.moneycontrol.com", "www.cnbctv18.com", "cnbctv18.com"})
HOSTS.update({"sebi.gov.in", "www.sebi.gov.in"})
HOSTS.update({"nsearchives.nseindia.com", "www.nseindia.com"})
HOSTS.update({"www.livemint.com", "livemint.com", "www.ndtvprofit.com", "ndtvprofit.com",
              "www.ndtv.com", "ndtv.com"})

INDEX_STOCK_ALIASES = {
    "RELIANCE": ("reliance", "reliance industries"),
    "HDFCBANK": ("hdfc bank", "hdfcbank"),
    "TCS": ("tcs", "tata consultancy services"),
    "INFY": ("infosys", "infy"),
    "ICICIBANK": ("icici bank", "icicibank", "icici"),
    "SBIN": ("sbi", "state bank of india", "sbin"),
    "ITC": ("itc",),
    "LT": ("larsen & toubro", "larsen and toubro", "lt"),
    "AXISBANK": ("axis bank", "axisbank"),
    "KOTAKBANK": ("kotak bank", "kotakbank"),
    "BHARTIARTL": ("bharti airtel", "airtel", "bharti"),
    "SUNPHARMA": ("sun pharma", "sunpharma"),
    "ULTRACEMCO": ("ultratech", "ultra tech", "ultracemco"),
    "TATAMOTORS": ("tata motors", "tatamotors"),
    "WIPRO": ("wipro",),
    "NTPC": ("ntpc",),
}


def stock_mentions(text):
    """Extract relevant index-stock mentions from human-readable market headlines."""
    if not text:
        return []
    normalized = re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()
    found = []
    for symbol, aliases in INDEX_STOCK_ALIASES.items():
        for alias in aliases:
            phrase = re.sub(r"[^a-z0-9]+", " ", alias.lower()).strip()
            if not phrase:
                continue
            if re.search(rf"\b{re.escape(phrase)}\b", normalized):
                found.append(symbol)
                break
    return list(dict.fromkeys(found))


def nse_issuer_mentions(title):
    """Match the issuer name, not a shared brand such as SBI Life or ICICI Lombard."""
    normalized = re.sub(r'[^a-z0-9]+', ' ', title.casefold()).strip()
    return [symbol for symbol, aliases in INDEX_STOCK_ALIASES.items()
            if any(re.fullmatch(re.escape(re.sub(r'[^a-z0-9]+', ' ', alias).strip()) + r'(?: limited| ltd)?', normalized)
                   for alias in aliases)]


def market_focus(rows, now=None):
    """Group headline mentions by stock without assigning bullish/bearish direction."""
    counts = {}
    now = now or utcnow()
    for row in rows or []:
        try:
            published = parsedate_to_datetime_iso(row.get("published_at", ""))
            age = now - published
        except (ValueError, TypeError):
            continue
        if row.get("feed_stale") or age < timedelta(0) or age > timedelta(hours=24):
            continue
        title = row.get("title") or ""
        for symbol in (row.get('symbols', []) if row.get('source') == 'NSE Announcements' else stock_mentions(title)):
            counts[symbol] = counts.get(symbol, 0) + 1
    ranked = []
    for symbol, count in sorted(counts.items(), key=lambda item: (-item[1], item[0])):
        signal = "High attention" if count >= 2 else "Moderate attention"
        ranked.append({
            "symbol": symbol,
            "mentions": count,
            "signal": signal,
            "valuation_context": "Informational-only context. No recommendation, valuation score or trading signal is implied.",
        })
    return ranked


def headline_context(title, source, default):
    """Topic relevance only: no constituent mapping or company recommendation."""
    text = title.lower()
    official = source.startswith(OFFICIAL_SOURCES)
    india = official or source.startswith(("ET ","Moneycontrol Hindi ","CNBC TV18 ","Mint ","NDTV Profit")) or bool(re.search(r"\b(india|indian|nifty|sensex|rbi|rupee)\b", text))
    return {"scope": "India" if india else "Global spillover", "evidence": "Official release" if official else "Publisher report",
            "time_basis": "RBI feed time interpreted as IST" if source.startswith('RBI ') else "NSE feed time interpreted as IST; midnight circular dates have no verified publication time" if source.startswith('NSE ') else "Publisher timezone",
            "event_type": "Earnings / calls" if re.search(r"\b(earnings|results|revenue|profit|concall|conference call|guidance)\b", text) else "Policy / regulation" if official else "News"}

def classify(title, default):
    text = title.lower()
    topics = []
    for name, pattern in (("Crude / energy", r"\b(crude|oil|brent|opec|natural gas|energy|hormuz)\b"),
                          ("Rates / inflation", r"\b(rbi|repo|inflation|interest rates?|federal reserve|central bank)\b"),
                          ("Geopolitics", r"\b(war|missile|military|sanctions?|tariffs?|ceasefire|invasion|conflict|blockade)\b"),
                          ("Global yields / dollar", r"\b(treasury|bond yields?|dollar index|dxy)\b"),
                          ("US technology", r"\b(nvidia|nasdaq|microsoft|alphabet|apple|amazon|meta platforms|semiconductors?)\b"),
                          ("Supply chain", r"\b(supply chain|shipping|freight|ports?|suez|red sea)\b"),
                          ("India markets", r"\b(nifty|sensex|rupee|fii|fpis?|indian stocks|indian equities)\b"),
                          ("Banking", r"\b(banks?|banking|rbi|repo|credit|deposits?|nbfcs?)\b"),
                          ("Earnings / calls", r"\b(earnings|results|revenue|profit|concall|conference call|guidance)\b")):
        if re.search(pattern, text):
            topics.append(name)
    if default == "Global" and not topics and not re.search(r"\b(markets?|stocks?|economy|trade|bank|growth|recession|stt|ltcg|sebi|finance minister|securities transaction tax|capital gains)\b", text):
        return None
    topics = topics or [default]
    if default == "Policy / regulation" and default not in topics:
        topics.append(default)
    bias, reason = "Mixed / unclear", "Headline alone does not establish the direction of Indian indices. Read the source and compare actual market reaction."
    uncertain = re.search(r"\b(not|no|may|might|could|would|if|unlikely|forecast|predict\w*|expect\w*|fear\w*|risk\w*)\b|\?", text)
    rise = re.search(r"\b(?:crude(?: oil)?|brent|oil)(?: prices?)?\s+(?:rise[sd]?|surges?|jumps?|climbs?|rallies|soars?)\b", text)
    fall = re.search(r"\b(?:crude(?: oil)?|brent|oil)(?: prices?)?\s+(?:falls?|drops?|slips?|slides?|plunges?|tumbles?)\b", text)
    if not uncertain and bool(rise) != bool(fall):
        bias = "Bearish context" if rise else "Bullish context"
        reason = ("Higher crude can pressure India's import costs and inflation; energy producers may benefit." if rise else
                  "Lower crude can ease India's import costs; a demand slowdown can offset that benefit.")
        reason += " This is a headline-based inference, not an observed index move."
    if re.search(r"[\u0900-\u097f]",title):
        bias="Mixed / unclear"
        reason="Hindi headline: automated direction is not assessed. Read the publisher and compare actual market reaction."
    return {"topics":topics,"priority":"High watch" if any(t in topics for t in ("Crude / energy","Rates / inflation","Geopolitics")) else "Monitor",
            "bias":bias,"reason":reason}

def enrich_row(row, now):
    relevance = market_relevance(row)
    row['relevance'] = relevance
    if relevance['eligible']:
        row['priority'] = relevance.get('priority', 'High watch')
        if relevance.get('category') in ('Equity taxation', 'Rupee / currency policy', 'Market regulation'):
            row['topics'] = list(dict.fromkeys(['Policy / regulation', 'India markets'] + row['topics']))
    row['assessment'] = assess_news(row, now)
    return row


def parse_feed(content, source, default, now):
    if len(content)>1_500_000 or b"<!DOCTYPE" in content.upper() or b"<!ENTITY" in content.upper():
        raise ValueError("Unsupported feed")
    root = ET.fromstring(content)
    if root.tag != "rss" or root.find("channel") is None:
        raise ValueError("Unsupported feed format")
    result = []
    for item in root.findall("./channel/item")[:5000 if source == 'NSE Announcements' else 100]:
        title = " ".join((item.findtext("title") or "").split())[:500]
        issuer_symbols = None
        if source == 'NSE Announcements':
            # Filter after reading the bounded feed, not just the newest 100.
            issuer_symbols = nse_issuer_mentions(title)
            if not issuer_symbols:
                continue
            description = unescape(re.sub(r'<[^>]+>', ' ', item.findtext('description') or ''))
            title = ' '.join((title + ': ' + description).split())[:500]
        parts = urlsplit((item.findtext("link") or "").strip())
        if not title or parts.scheme not in ("http","https") or parts.hostname not in HOSTS or parts.username or parts.password:
            continue
        link = urlunsplit((parts.scheme,parts.netloc,parts.path,parts.query,""))
        precision = 'timestamp'
        try:
            raw_date = item.findtext("pubDate") or ""
            if source.startswith('SEBI ') and re.fullmatch(r'\d{1,2} \w{3}, \d{4} [+-]\d{4}', raw_date.strip()):
                published = datetime.strptime(raw_date.strip(), '%d %b, %Y %z')
                precision = 'date_only'
            elif source == 'NSE Announcements':
                published = datetime.strptime(raw_date.strip(), '%d-%b-%Y %H:%M:%S').replace(tzinfo=IST)
            else:
                published = parsedate_to_datetime(raw_date)
            if source == 'NSE Circulars' and published.hour == published.minute == published.second == 0:
                precision = 'date_only'
            if published.tzinfo is None:
                # RBI publishes local timestamps without an offset. No other
                # publisher receives this explicit, disclosed interpretation.
                if source.startswith("RBI "):
                    published = published.replace(tzinfo=IST)
                else:
                    continue
            published = published.astimezone(timezone.utc)
        except (ValueError,TypeError,OverflowError):
            continue
        if published>now+timedelta(minutes=5) or now-published>timedelta(hours=72):
            continue
        context = classify(title,default)
        if context is None:
            continue
        # A changed headline at a live-blog URL must be assessed again. Existing
        # exact-title and story deduplication still prevent replay of unchanged news.
        identity = link + '\n' + re.sub(r'\W+', '', title.casefold())
        row = {"id":hashlib.sha256(identity.encode()).hexdigest()[:20],"title":title,"url":link,"source":source,
               "summary":publisher_summary(item.findtext('description') or ''),
               "published_at":published.isoformat(),"publication_precision":precision,"symbols":issuer_symbols if issuer_symbols is not None else stock_mentions(title),**context,**headline_context(title,source,default)}
        result.append(enrich_row(row, now))
    return result

class NewsService:
    def __init__(self, client=None, config=None):
        self.client=client or httpx.AsyncClient(timeout=12,headers={"User-Agent":"IndexDesk/1.0 personal RSS reader"},limits=httpx.Limits(max_connections=6))
        self.cache=AsyncTTLCache(max_keys=1)
        self.saved={}
        self.validators={}
        self.marketaux = MarketauxNews(getattr(config, 'marketaux_api_key', ''), getattr(config, 'news_provider_db_path', ''))

    async def load(self):
        now=utcnow()
        async def fetch(source,url,topic):
            try:
                async with self.client.stream("GET",url,headers=self.validators.get(source, {})) as response:
                    if response.status_code == 304 and source in self.saved:
                        rows, _ = self.saved[source]
                        self.saved[source] = (rows, now)
                        return rows, self.source_status(source, rows, now)
                    response.raise_for_status()
                    content=bytearray()
                    async for chunk in response.aiter_bytes():
                        content.extend(chunk)
                        if len(content)>1_500_000:raise ValueError("Feed too large")
                rows=parse_feed(bytes(content),source,topic,now)
                self.saved[source]=(rows,now)
                self.validators[source] = {key:value for key,value in (
                    ('If-None-Match',response.headers.get('etag')),('If-Modified-Since',response.headers.get('last-modified'))) if value}
                return rows,self.source_status(source,rows,now)
            except Exception:
                rows,last=self.saved.get(source,([],None))
                kept=rows if last and now-last<timedelta(hours=24) else []
                return [dict(row,feed_stale=True) for row in kept],{"name":source,"status":"unavailable","last_success_at":last.isoformat() if last else None}
        tasks = [fetch(*feed) for feed in FEEDS]
        if self.marketaux.key:
            tasks.append(self.fetch_marketaux(now))
        results=await asyncio.gather(*tasks)
        seen=set();items=[]
        # A healthy duplicate must win over a stale cached copy from another feed.
        for rows,_ in sorted(results, key=lambda result: result[1]['status'] != 'ok'):
            for row in rows:
                key=re.sub(r"\W+","",row["title"].lower())
                if key in seen or now-parsedate_to_datetime_iso(row["published_at"])>timedelta(hours=72):continue
                seen.add(key);items.append(enrich_row(dict(row), now))
        items.sort(key=lambda row:row["published_at"],reverse=True)
        # Reserve room for official releases: busy weekend publisher feeds must
        # not push all policy documents out of the dedicated policy view.
        selected=([row for row in items if row["evidence"]=="Official release"][:40]
                  +[row for row in items if row["evidence"]!="Official release"][:80])
        selected.sort(key=lambda row:row["published_at"],reverse=True)
        focus = market_focus(selected, now)
        sources = [status for _,status in results]
        if not self.marketaux.key:
            sources.append(self.marketaux.status(now))
        return {"items":selected,"sources":sources,"checked_at":now.isoformat(),"refresh_seconds":polling_seconds(now),"market_focus":focus[:8],"monitor_items":items}

    async def fetch_marketaux(self, now):
        raw, status = await self.marketaux.fetch(self.client, now)
        rows = []
        for item in raw:
            context = classify(item['title'], 'Global')
            if context is None:
                continue
            row = dict(item, id=hashlib.sha256((item['url']+'\n'+re.sub(r'\W+', '', item['title'].casefold())).encode()).hexdigest()[:20],
                       source='Marketaux Free', publication_precision='timestamp', symbols=stock_mentions(item['title']),
                       **context, **headline_context(item['title'], 'Marketaux Free', 'Global'))
            rows.append(enrich_row(row, now))
        status = dict(self.source_status('Marketaux Free', rows, now), **status)
        status['item_count'] = len(rows)
        return rows, status

    @staticmethod
    def source_status(source,rows,now):
        recent=[r for r in rows if 0 <= (now-parsedate_to_datetime_iso(r['published_at'])).total_seconds() <= 72*3600]
        newest=max((r['published_at'] for r in recent),default=None)
        age=max(0,round((now-parsedate_to_datetime_iso(newest)).total_seconds())) if newest else None
        date_only = bool(recent) and all(r.get('publication_precision') == 'date_only' for r in recent)
        coverage = ('No usable dated headlines in the last 72 hours' if not recent else
                    'Publication dates only; precise delay unavailable' if date_only else
                    'No publication in the last hour; this can also mean a quiet feed' if age > 3600 else
                    'Recent headlines available; completeness unverified')
        return dict(name=source,status='ok',last_success_at=now.isoformat(),item_count=len(recent),newest_published_at=newest,
                    newest_age_seconds=None if date_only else age,coverage=coverage,
                    coverage_status='empty' if not recent else 'date_only' if date_only else 'quiet' if age > 3600 else 'recent',
                    note='Successful fetch does not prove complete or immediate publisher coverage.')

    async def get(self):
        return await self.cache.get("news",min(15,polling_seconds()),self.load)

    async def close(self):
        await self.cache.close()
        await self.client.aclose()

def parsedate_to_datetime_iso(value):
    from datetime import datetime
    return datetime.fromisoformat(value)
