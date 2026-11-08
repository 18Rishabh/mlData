"""Fabricated OHLC; never market evidence or a stock recommendation."""
from datetime import datetime,timedelta
from app.services.market_data import IST
from app.services.equity_backtest import session_days

NOW=datetime(2026,11,5,12,tzinfo=IST)


def config():
    return dict(capital=100000,risk_pct=.25,daily_loss=1000,position_pct=10,
                fee_bps=10,slippage_bps=5,min_turnover=100000000,holdout_sessions=3,assumptions_accepted=True,session_policy='cash-continuous-prefix-v1')


def dataset():
    dates=session_days(NOW.date()-timedelta(days=10),NOW.date())
    daily=[]
    for i in range(180,0,-1):
        at=(NOW-timedelta(days=i)).replace(hour=9,minute=15)
        if at.weekday()<5:
            p=100+len(daily)
            daily.append(dict(time=at.isoformat(),open=p,high=p+1,low=p-1,close=p,volume=10000000))
    bars=[]
    for day in dates:
        at=datetime.fromisoformat(day).replace(hour=9,minute=15,tzinfo=IST)
        for i in range(75):
            if i<3: o,h,l,c=99,100,98,99
            elif i<5: o,h,l,c=101,105,101,103+i/10
            elif i==5:o,h,l,c=104,105,103,104
            elif i==6:o,h,l,c=104,121,103,120
            else:o,h,l,c=120,121,119,120
            bars.append(dict(time=(at+timedelta(minutes=5*i)).isoformat(),open=o,high=h,low=l,close=c,volume=10000))
    return {'schema':'equity-bar-study-v1','symbol':'TCS',
            'identity':{'symbol':'TCS','exchange':'NSE_EQ','series':'EQ','security_id':'11536','isin':'INE467B01029'},
            'source':{'kind':'SYNTHETIC','note':'SYNTHETIC TEST DATA. Prices and outcomes are fabricated.'},
            'sessions':dates,'daily':daily,'intraday':bars}
