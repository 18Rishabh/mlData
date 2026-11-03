"""Validate replay inputs against an explicitly supplied point-in-time master."""
from dataclasses import dataclass
from datetime import datetime
from fills import number


@dataclass(frozen=True)
class Contract:
    security_id: str
    symbol: str
    expiry: str
    option_side: str
    lot_size: int
    tick_size: str
    valid_from: datetime
    valid_until: datetime

    def validate(self, intent, submitted_at, now):
        if any(t.utcoffset() is None for t in (self.valid_from,self.valid_until,submitted_at,now)):
            raise ValueError('Aware contract validity times required')
        if not self.valid_from <= submitted_at <= now < self.valid_until:
            raise ValueError('Contract metadata unavailable for event time')
        if any(getattr(self,key) != getattr(intent,key) for key in
               ('security_id','symbol','expiry','option_side','lot_size')):
            raise ValueError('Contract master mismatch')
        if type(self.lot_size) is not int or self.lot_size <= 0:
            raise ValueError('Invalid master lot size')
        tick=number(self.tick_size)
        if tick <= 0 or number(intent.limit_price) % tick:
            raise ValueError('Limit is not on the contract tick grid')
        return tick
