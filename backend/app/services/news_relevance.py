"""Headline evidence rules; eligibility is not predicted market impact."""
import re

VERSION = "news-impact-v4"


def market_relevance(row):
    title = row.get('title', '').casefold()
    has = lambda pattern: bool(re.search(pattern, title))
    official = row.get('source', '').startswith(('SEBI ', 'RBI ', 'NSE '))
    authority = official or has(r'\b(fm|finance minist\w*|sitharaman|rbi|sebi|cabinet|government|nse|bse)\b|वित्त मंत्री|सीतारमण|सरकार|आरबीआई|सेबी')
    tax = has(r'\b(stt|ltcg|stcg|securities transaction tax|capital gains)\b|पूंजीगत लाभ|सिक्योरिटीज ट्रांजैक्शन')
    fx = has(r'\b(rupee|forex|foreign exchange|dollar liquidity)\b|रुपय[ाे]|विदेशी मुद्रा')
    regulation = has(r'\b(derivatives|f&o|expiry|expiries|lot size|position limits?|margin|short selling|trading halt)\b')
    speech = has(r'\b(says?|said|remarks?|comments?|debate|discuss\w*|hearing views|open to|rules? out|clarif\w*|denies|rejects?|consider\w*)\b|कहा|बयान|चर्चा|राय|सुन[ेेगी]*|स्पष्ट')
    decision = has(r'\b(announces?|approves?|cuts?|hikes?|raises?|changes?|revises?|imposes?|bans?|halts?|suspends?|tightens?|eases?|introduces?)\b|घोषणा|मंजूरी|कटौती|लागू|बदलाव')
    speculative = has(r'\b(rumou?r\w*|sources|may|might|could|likely|expected|predict\w*)\b|अटकल|संभावना')
    # A named official's reported comments are news even when conditional.
    # Analyst demands, anonymous rumours and generic questions still do not qualify.
    attributed = has(r'\b(fm|finance minist\w*|sitharaman|rbi governor|sebi chief)\b|वित्त मंत्री|सीतारमण') and (speech or has(r':\s*(?:fm|finance minister|sitharaman|वित्त मंत्री)'))
    editorial = has(r'\b(stock picks?|stocks? to buy|buy or sell|target price|explained|explainer|what is|how to|should you|rumou?r\w*|urges?|calls for|demands?|wants?)\b|खरीदें|क्या है|अटकल')
    if editorial or has(r'\bno (?:material |financial |material financial )impact\b|\boutlook\s*:'):
        return dict(eligible=False, reason='Opinion, demand, explainer or explicitly immaterial development', rule_version=VERSION)
    if official and regulation and has(r'\b(review|framework|circular|amendment|consultation|revision|measures|limits|requirements)\b'):
        return dict(eligible=True, category='Market regulation', priority='High watch',
                    stage='Consultation' if has(r'\b(consultation|draft|propos\w*)\b') else 'Official policy notice',
                    reason='Regulatory notices can change market access, trading costs or risk limits.',
                    explanation='Read the official terms and effective date; a consultation is not an implemented rule.', rule_version=VERSION)
    if row.get('source') == 'NSE Announcements' and row.get('symbols') and not speculative and not has(r'\b(consider|scheduled|intimation|notice|meeting date|record date)\b') and has(r'\b(financial results|quarterly results|acquisition|merger|default|fraud|buyback)\b'):
        return dict(eligible=True, category='Major company development', priority='High watch', stage='Official company filing',
                    reason='A tracked company has filed a potentially material development with NSE.',
                    explanation='Read the filing. Its publication alone does not establish an earnings surprise or index direction.', rule_version=VERSION)
    if authority and (tax or fx or regulation) and (speech or decision or attributed) and not editorial and (not speculative or attributed):
        denial = has(r'\b(no plans?|not|denies|rules? out|rejects?|refuses?|declines?)\b|नहीं|इनकार')
        discussion = speech or speculative or has(r'\b(propos\w*|consult\w*|review|views)\b|प्रस्ताव|समीक्षा')
        stage = 'Clarification / no commitment' if denial else 'Policy discussion' if discussion else 'Reported policy action'
        category = 'Equity taxation' if tax else 'Rupee / currency policy' if fx else 'Market regulation'
        reason = ('Equity taxes affect trading costs and investor participation.' if tax else
                  'Currency policy can affect foreign flows, import costs and exporters.' if fx else
                  'Market rules can change derivatives costs, liquidity and trading access.')
        return dict(eligible=True, category=category, priority='High watch', stage=stage,
                    reason=reason, explanation=('Comments or discussion do not establish a rule change. Check the official notification.' if discussion or denial else
                    'A publisher-reported action still needs its official terms and effective date checked.'),
                    affected='Indian equities / NIFTY / SENSEX; banks and brokers may also react' if tax else
                    'Indian indices; banks, importers and exporters' if fx else 'Indian equities / derivatives participants',
                    story_family=('india-tax-comment' if tax and discussion and has(r'\b(debate|hearing views|open to|listen\w*)\b|राय|चर्चा|सुनेगी') else None),
                    rule_version=VERSION)
    if fx and not editorial and not speculative and has(r'\b(hits? record low|record low|plung\w*|surges?|interven\w*|measures|stabili[sz]\w*|volatility)\b') and (authority or has(r'\brupee\b')):
        return dict(eligible=True, category='Rupee / currency policy', priority='High watch', stage='Reported development',
                    reason='Large currency moves or intervention can affect foreign flows, import costs and exporters.', rule_version=VERSION)
    result = _legacy_relevance(row)
    if result['eligible']:
        result.update(priority='High watch', stage='Reported development')
    return result


def same_story(a, b):
    """Conservative repeat grouping. Never merge a discussion into an action."""
    ar, br = market_relevance(a), market_relevance(b)
    if not ar['eligible'] or not br['eligible'] or ar.get('category') != br.get('category') or ar.get('stage') != br.get('stage'):
        return False
    ta, tb = a['title'].casefold(), b['title'].casefold()
    # Opposite claims and changed figures deserve their own review.
    def polarity(t):
        return set(re.findall(r'\b(?:not|no|denies|cut\w*|hik\w*|rais\w*|fall\w*|ris\w*|reject\w*)\b|नहीं|इनकार', t))
    if polarity(ta) != polarity(tb) or re.findall(r'\d+(?:\.\d+)?', ta) != re.findall(r'\d+(?:\.\d+)?', tb):
        return False
    if ar.get('story_family') and ar['story_family'] == br.get('story_family'):
        return True
    stop = {'the','a','an','to','of','on','in','by','as','for','and','with','after','says','said'}
    aa, bb = (set(re.findall(r'\w+', t)) - stop for t in (ta, tb))
    return len(aa & bb) >= 5 and len(aa & bb) / max(len(aa | bb), 1) >= 0.7

def _legacy_relevance(row):
    """Conservative headline gate, not a forecast or measured impact score."""
    title = row.get('title', '').casefold()
    def has(pattern):
        return bool(re.search(pattern, title))
    # Editorial commentary and personal-finance content are not new catalysts.
    if has(r'\b(stock picks?|stocks? to buy|buy or sell|target price|price target|technical analysis|explained|explainer|what is|how to|should you|multibagger|horoscope|astrology|mutual funds?|sip|fixed deposit|credit cards?|personal loan|ipo allotment|grey market|gmp)\b|खरीदें|खरीदना चाहिए|टारगेट प्राइस|मल्टीबैगर|राशिफल|क्या है|कैसे करें|म्यूचुअल फंड|क्रेडिट कार्ड|निवेश के टिप्स'):
        return {'eligible': False, 'reason': 'Tips, explainer or personal-finance headline', 'rule_version': VERSION}
    if has(r'\b(may|might|could|likely|expected|forecast\w*|predict\w*|preview|rumou?r\w*)\b|\?|संभावना|अनुमान|अटकल|हो सकता|हो सकती'):
        return {'eligible': False, 'reason': 'Forecast or speculative headline, not a reported catalyst', 'rule_version': VERSION}
    event = has(r'\b(announc\w*|approv\w*|report\w*|releas\w*|rais\w*|cut\w*|hik\w*|hold\w*|keeps?|unveil\w*|impos\w*|ban\w*|block\w*|halt\w*|suspend\w*|surge\w*|jump\w*|fall\w*|drop\w*|slump\w*|plung\w*|ris\w*|fell|rose|hit\w*|slid\w*|slip\w*|miss\w*|beat\w*|contract\w*|expand\w*|accelerat\w*|slow\w*|revis\w*|chang\w*|sign\w*|launch\w*|agree\w*|reject\w*|attack\w*|strik\w*|clos\w*|reopen\w*)\b|घोषणा|मंजूरी|जारी|बढ़|बढ|घट|कटौती|गिरावट|उछाल|तेजी|स्थिर|बरकरार|लागू|प्रतिबंध|रोक|बंद|हमला|समझौता|बदलाव')
    groups = [
        (r'\b(treasury|bond yields?|dollar index|dxy)\b',
         r'\b(yields?|dollar|dxy)\b',
         'Global yields / dollar', 'Yield and dollar moves can change foreign-flow pressure and equity valuations; direction is not established by this headline.'),
        (r'\b(nvidia|nasdaq|microsoft|alphabet|apple|amazon|meta platforms|semiconductors?)\b',
         r'\b(earnings|results|guidance|revenue|profit|exports?|restrictions?|chips?|sales)\b',
         'US technology', 'US technology developments may affect global risk appetite and Indian IT sentiment; company effects can differ.'),
        (r'\b(supply chain|shipping|freight|ports?|suez|red sea)\b',
         r'\b(disruption|closure|blockade|strike|shortage|delays?|halt|attack|shut)\b',
         'Supply-chain disruption', 'Supply interruptions may affect freight costs, input availability and business margins.'),
        (r'\b(rbi|repo|crr|slr|mpc|federal reserve|fed|ecb|bank of japan|interest rates?)\b|आरबीआई|रेपो|रिजर्व बैंक|फेडरल रिजर्व|ब्याज दर',
         r'\b(rates?|repo|crr|slr|monetary policy|liquidity|reserve ratio|bond purchases?)\b|रेपो|ब्याज|मौद्रिक|तरलता|सीआरआर',
         'Rates / monetary policy', 'A rate or liquidity decision can affect bank funding and equity valuations.'),
        (r'\b(india|indian|us|u\.s\.|china|chinese|eurozone|uk)\b|भारत|भारतीय|अमेरिका|चीन',
         r'\b(inflation|cpi|wpi|gdp|pmi|payrolls?|unemployment|industrial output|iip)\b|महंगाई|मुद्रास्फीति|जीडीपी|पीएमआई|बेरोजगारी',
         'Economic data', 'Economic data can change growth and interest-rate expectations.'),
        (r'\b(crude|brent|opec|natural gas|oil supply|oil prices?|hormuz|red sea|suez)\b|कच्च[ाे] तेल|क्रूड|ब्रेंट|ओपेक|होर्मुज',
         r'\b(prices?|output|production|supply|exports?|shipping|disruption|barrel|blockade|cuts?|attacks?)\b|कीमत|दाम|उत्पादन|आपूर्ति|निर्यात|बैरल|हमला|बंद',
         'Energy / shipping', 'Energy or shipping disruption can affect import costs and company margins.'),
        (r'\b(india|indian|us|u\.s\.|china|eu|government|sebi|cabinet|gst|budget)\b|भारत|अमेरिका|चीन|सरकार|सेबी|कैबिनेट|जीएसटी|बजट',
         r'\b(tariffs?|import duty|export duty|tax|taxes|gst|trade deal|trade agreement|sanctions?|capital requirements?|margin requirements?|securities rules?)\b|टैरिफ|शुल्क|कर दर|जीएसटी|व्यापार समझौता|प्रतिबंध|मार्जिन नियम',
         'Trade / fiscal / market policy', 'The policy change may affect trade, business costs or market participation.'),
        (r'\b(iran|israel|russia|ukraine|taiwan|hormuz|middle east)\b|ईरान|इजराइल|इजरायल|रूस|यूक्रेन|ताइवान|मध्य पूर्व',
         r'\b(war|invasion|missile|ceasefire|blockade|military|oil|shipping)\b|युद्ध|मिसाइल|सीजफायर|युद्धविराम|तेल|नाकाबंदी',
         'Geopolitical disruption', 'Escalation or de-escalation may affect global risk appetite and energy supply.'),
    ]
    for subject, catalyst, category, reason in groups:
        if event and has(subject) and has(catalyst):
            return {'eligible': True, 'category': category, 'reason': reason, 'rule_version': VERSION}
    # Company-name mentions alone never qualify. English and common Hindi aliases.
    company = bool(row.get('symbols')) or has(r'रिलायंस|एचडीएफसी|आईसीआईसीआई|एसबीआई|टीसीएस|इन्फोसिस|भारती एयरटेल|टाटा मोटर्स')
    if company and event and has(r'\b(earnings|quarterly results|profit|loss|revenue|guidance|merger|acquisition|bankruptcy|default|fraud|buyback|dividend|regulatory approval)\b|तिमाही नतीजे|मुनाफा|मुनाफे|घाटा|राजस्व|विलय|अधिग्रहण|दिवालिया|डिफॉल्ट|धोखाधड़ी|बायबैक|डिविडेंड'):
        return {'eligible': True, 'category': 'Major company development', 'reason': 'A reported company development may affect its shares and index or sector exposure.', 'rule_version': VERSION}
    return {'eligible': False, 'reason': 'No supported concrete market catalyst in headline', 'rule_version': VERSION}

