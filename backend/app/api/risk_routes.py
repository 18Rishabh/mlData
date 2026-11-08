"""Read-only risk assessment endpoint.

Takes option and market inputs as query parameters and returns the separate
required-vs-typical-move risk score. Stateless: nothing is read from the
provider or written to disk, and no order is placed.
"""

from fastapi import APIRouter, Query

from app.services.risk_score import RiskInputs, assess

router = APIRouter(prefix="/api/v1")


@router.get("/risk/assess")
def risk_assess(
    premium: float | None = Query(None, description="Option price per unit (rupees)"),
    delta: float | None = Query(None, description="Absolute option delta, 0 < d <= 1"),
    theta_per_hour: float | None = Query(None, description="Premium decay per hour per unit, positive magnitude"),
    spread: float | None = Query(None, description="Bid-ask width per unit"),
    round_trip_cost: float | None = Query(None, description="Brokerage and taxes per unit"),
    holding_minutes: float | None = Query(None, description="Intended holding window in minutes"),
    spot: float | None = Query(None, description="Underlying spot price"),
    iv_pct: float | None = Query(None, description="Annualised implied volatility in percent"),
    atr_points: float | None = Query(None, description="ATR of one bar, in index points"),
    bar_minutes: float = Query(5.0, description="Bar length in minutes for the ATR"),
    iv_percentile: float | None = Query(None, ge=0, le=100),
    days_to_expiry: float | None = Query(None),
    minutes_since_open: float | None = Query(None),
    strike_distance_atr: float | None = Query(None),
    event_within_window: bool | None = Query(None),
    lot_size: int | None = Query(None),
    risk_budget: float | None = Query(None, description="Rupees per trade"),
) -> dict:
    return assess(
        RiskInputs(
            premium=premium,
            delta=delta,
            theta_per_hour=theta_per_hour,
            spread=spread,
            round_trip_cost=round_trip_cost,
            holding_minutes=holding_minutes,
            spot=spot,
            iv_pct=iv_pct,
            atr_points=atr_points,
            bar_minutes=bar_minutes,
            iv_percentile=iv_percentile,
            days_to_expiry=days_to_expiry,
            minutes_since_open=minutes_since_open,
            strike_distance_atr=strike_distance_atr,
            event_within_window=event_within_window,
            lot_size=lot_size,
            risk_budget=risk_budget,
        )
    )
