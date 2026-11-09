"""Explainable attention priority. Never a probability or a trading signal."""
from datetime import datetime, timezone
import re

VERSION = 'news-attention-v1'
OFFICIAL_SOURCES = ('RBI ', 'SEBI ', 'NSE ')


def assess_news(row, now):
    relevance = row.get('relevance') or {}
    title = row.get('title', '')
    text = title.casefold()
    official = row.get('source', '').startswith(OFFICIAL_SOURCES)
    stage = relevance.get('stage', 'Reported development')
    category = relevance.get('category', '')
    source_confidence = 'High' if official else 'Medium'
    if re.search(r'\b(rumou?r\w*|unconfirmed|sources|reportedly)\b', text):
        source_confidence = 'Low'
    age = None
    try:
        published = datetime.fromisoformat(row.get('published_at', ''))
        if published.tzinfo is not None:
            age = (now - published.astimezone(timezone.utc)).total_seconds()
    except (ValueError, TypeError):
        pass
    status = ('stale' if row.get('feed_stale') or (age is not None and age > 3600) else
              'time_unverified' if age is None or row.get('publication_precision') == 'date_only' else
              'future' if age < 0 else 'current')
    score = None
    factors = []
    if status == 'current' and relevance.get('eligible'):
        base = {'Equity taxation': 65, 'Market regulation': 65,
                'Rates / monetary policy': 75, 'Economic data': 65,
                'Energy / shipping': 70, 'Geopolitical disruption': 75,
                'Trade / fiscal / market policy': 65, 'Rupee / currency policy': 65,
                'Global yields / dollar': 65, 'US technology': 55,
                'Supply-chain disruption': 65, 'Major company development': 50}.get(category, 45)
        factors.append({'reason': category or 'Supported headline catalyst', 'points': base})
        if stage in ('Reported policy action', 'Official policy notice'):
            factors.append({'reason': 'Action or official notice, rather than discussion', 'points': 10})
        if official:
            factors.append({'reason': 'Original official source', 'points': 5})
        if age > 900:
            factors.append({'reason': 'Published more than 15 minutes ago', 'points': -10})
        score = min(100, max(0, sum(f['points'] for f in factors)))
    label = ('Critical' if score >= 80 else 'High' if score >= 60 else 'Watch' if score >= 40 else 'Routine') if score is not None else 'Unscored'
    direction = row.get('bias', 'Mixed / unclear') if status == 'current' else 'Mixed / unclear'
    supported = direction in ('Bullish context', 'Bearish context') and relevance.get('eligible')
    # Headline oil direction is only context, and bank effects are especially mixed.
    indices = [{'symbol': symbol, 'direction': direction if supported and symbol != 'BANKNIFTY' else 'Mixed / unclear'}
               for symbol in ('NIFTY', 'BANKNIFTY', 'SENSEX')]
    return {'version': VERSION, 'status': status, 'urgency_score': score, 'urgency': label,
            'factors': factors, 'source_confidence': source_confidence,
            'direction_confidence': 'Low' if supported else 'Unassessed',
            'indices': indices, 'stage': stage,
            'explanation': relevance.get('reason', row.get('reason', 'No supported headline catalyst.')),
            'horizon': 'Near-term attention; reassess at the next market session if closed.',
            'limits': 'Rule-based attention priority, not expected return or probability. Source confidence is not confidence in a price forecast. Surprise and novelty are unmeasured.',
            'as_of': now.isoformat()}
