"""Conservative, versioned boundary for future market-options decisions.

This describes product capability, not an assessment of a specific contract.
There is deliberately no input that can authorize an entry.
"""

VERSION = 'market-options-readiness-v1'


def market_options_readiness():
    return {
        'schema': VERSION,
        'state': 'DATA_BLOCKED',
        'scope': 'MARKET_OPTIONS_CAPABILITY',
        'reason_codes': [
            'BOOK_SOURCE_TIME_UNVERIFIED',
            'HISTORICAL_CONTRACT_RULES_UNVERIFIED',
            'MARKET_PAPER_RISK_ENGINE_UNAVAILABLE',
            'INDEPENDENT_VALIDATION_INCOMPLETE',
        ],
        'contract': None,
        'entry': None,
        'risk_plan': None,
        'probability': None,
        'market_paper_available': False,
        'live_order_execution': False,
        'note': 'Market options capability is blocked pending data, risk and validation work.',
    }
