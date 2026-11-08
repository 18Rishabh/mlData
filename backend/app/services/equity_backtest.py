"""Independent completed-OHLC study. Never simulates broker orders or quote fills."""
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_FLOOR
from app.services.equity_research import digest, ema, finite, opening_signal, valid_bars, watchlist
from app.services.market_data import IST, timestamp
from app.services.equity_session import POLICY, BARS, ENTRY_CUTOFF, EXIT_AFTER

MODEL = 'nse-cash-orb-bars-v2'


def session_days(start, end):
    return [(start+timedelta(days=i)).isoformat() for i in range((end-start).days) if (start+timedelta(days=i)).weekday()<5]


def settings(value):
    if not isinstance(value, dict):
        raise ValueError('Study assumptions are required.')
    if value.get('session_policy') != POLICY:
        raise ValueError('Refresh the dashboard and accept the current continuous-window study policy.')
    bounds={'capital':(100,1e9),'risk_pct':(.01,5),'position_pct':(1,100),
            'daily_loss':(1,1e7),'fee_bps':(0,100),'slippage_bps':(0,100),'min_turnover':(0,1e12)}
    result={}
    for key,(low,high) in bounds.items():
        v=value.get(key)
        if not finite(v) or not low<=v<=high:
            raise ValueError(f'Explicit valid {key} assumption required.')
        result[key]=v
    holdout=value.get('holdout_sessions')
    if type(holdout) is not int or not 1<=holdout<=20:
        raise ValueError('Choose 1–20 later sessions for the chronological holdout.')
    if result['daily_loss']>result['capital'] or result['daily_loss']<result['capital']*result['risk_pct']/100:
        raise ValueError('Session loss budget must fit capital and one planned risk unit.')
    if value.get('assumptions_accepted') is not True:
        raise ValueError('Accept the OHLC fill, cost and unverified-calendar assumptions.')
    result.update(holdout_sessions=holdout,assumptions_accepted=True,session_policy=POLICY)
    return result


def dataset(value, now):
    if not isinstance(value, dict) or value.get('schema')!='equity-bar-study-v1':
        raise ValueError('Expected an equity-bar-study-v1 raw-bar dataset.')
    symbol=watchlist([value.get('symbol')])[0]
    identity=value.get('identity') or {}
    if (identity.get('symbol')!=symbol or identity.get('exchange')!='NSE_EQ' or identity.get('series')!='EQ'
            or not str(identity.get('security_id','')).isdigit() or int(identity['security_id'])<=0
            or len(identity.get('isin',''))!=12):
        raise ValueError('Explicit NSE EQ security identity and ISIN are required.')
    source=value.get('source')
    if not isinstance(source,dict) or source.get('kind') not in ('DHAN_HISTORICAL_REST','USER_FILE','SYNTHETIC'):
        raise ValueError('Explicit dataset source classification is required.')
    dates=value.get('sessions')
    if not isinstance(dates,list) or not 2<=len(dates)<=35 or dates!=sorted(set(dates)):
        raise ValueError('Declare 2–35 ordered unique regular session dates.')
    days=[date.fromisoformat(d) for d in dates]
    if any(d.weekday()>=5 or d>=now.astimezone(IST).date() for d in days) or (days[-1]-days[0]).days>60:
        raise ValueError('Only completed, declared weekday sessions within 60 calendar days are supported.')
    daily, bars=value.get('daily'),value.get('intraday')
    if not isinstance(daily,list) or not isinstance(bars,list) or len(daily)>300 or len(bars)>3000:
        raise ValueError('Study is bounded to 300 daily and 3,000 five-minute bars.')
    valid_bars(daily); valid_bars(bars)
    if any(any(not 1e-6<=b[k]<=1e9 for k in ('open','high','low','close')) or b.get('volume') is not None and b['volume']>1e15 for b in daily+bars):
        raise ValueError('Study prices/volumes exceed computational bounds.')
    day_stamps=[timestamp(b['time']).astimezone(IST).date() for b in daily]
    if len(set(day_stamps))!=len(day_stamps):
        raise ValueError('Daily bars must have distinct session dates.')
    for bar in bars:
        at=timestamp(bar['time']).astimezone(IST)
        if at.date().isoformat() not in dates or at.second or at.microsecond or at.minute%5 or not time(9,15)<=at.time().replace(tzinfo=None)<=time(15,25):
            raise ValueError('Intraday bars must match declared regular sessions and the 5m grid.')
    return symbol,identity,source,dates,daily,bars


def cash(value):
    return float(value.quantize(Decimal('.01')))


def run_session(day, daily, bars, cfg):
    D=lambda v:Decimal(str(v))
    history=[b for b in daily if timestamp(b['time']).astimezone(IST).date()<day]
    closes=[b['close'] for b in history]
    fast,slow=ema(closes,20),ema(closes,50)
    turnover=sum(b['close']*b['volume'] for b in history[-20:])/20 if len(history)>=20 and all(b.get('volume') is not None for b in history[-20:]) else None
    daily_ready=(len(history)>=50 and (day-timestamp(history[-1]['time']).astimezone(IST).date()).days<=7
                 and fast is not None and slow is not None and turnover is not None)
    daily_ok=daily_ready and closes[-1]>fast>slow and closes[-1]>closes[-21] and turnover>=cfg['min_turnover']
    start=datetime.combine(day,time(9,15),IST)
    rows={timestamp(b['time']).astimezone(IST):b for b in bars if start<=timestamp(b['time'])<start+timedelta(minutes=5*BARS)}
    window=[]; pending=None; position=None; trade=None; attempted=False; broken=False; missing=0; ambiguity=0
    note='No qualifying first range break.' if daily_ok else 'Prior completed daily trend, momentum, warmup or turnover did not qualify.'
    fee=D(cfg['fee_bps'])/10000; slip=D(cfg['slippage_bps'])/10000
    for index in range(BARS):
        at=start+timedelta(minutes=5*index); bar=rows.get(at)
        if bar is None:
            missing+=1; broken=True; pending=None
            if position:
                trade=dict(position,exit_at=None,exit=None,pnl=None,reason='Data gap while position open; outcome unresolved.')
                position=None
            continue
        if broken:
            continue
        # A setup is learned at the preceding bar close; fill uses the next bar open.
        if pending and at<start.replace(hour=ENTRY_CUTOFF.hour,minute=ENTRY_CUTOFF.minute):
            entry=D(bar['open'])*(1+slip); stop=D(pending['stop'])
            loss=(entry-stop*(1-slip))+fee*(entry+stop*(1-slip))
            risk=min(D(cfg['capital'])*D(cfg['risk_pct'])/100,D(cfg['daily_loss']))
            if D(bar['open'])<=D(pending['trigger']) or entry<=stop or loss<=0:
                note='Next open did not preserve the breakout/stop relationship.'
            else:
                quantity=int(min(risk/loss,D(cfg['capital'])*D(cfg['position_pct'])/100/(entry*(1+fee))).to_integral_value(rounding=ROUND_FLOOR))
                if quantity>0:
                    position={'known_at':pending['known_at'],'entry_at':at.isoformat(),'entry':cash(entry),
                              'quantity':quantity,'stop':float(stop),'target':float(entry+2*(entry-stop)),
                              'entry_total':cash(entry*quantity*(1+fee))}
                else:
                    note='Assumed capital/risk cannot fund a whole share.'
            pending=None
        if position:
            stop,target=D(position['stop']),D(position['target']); opened=D(bar['open'])
            both=D(bar['low'])<=stop and D(bar['high'])>=target
            if at>=start.replace(hour=EXIT_AFTER.hour,minute=EXIT_AFTER.minute):
                price,reason=opened,'Pilot exit at 15:05 bar open'
            elif opened<=stop:
                price,reason=opened,'Gap below stop, at worse open'
            elif opened>=target:
                price,reason=target,'Target limit, no favorable gap credit'
            elif D(bar['low'])<=stop:
                price,reason=stop,'Both levels touched: stop first' if both else 'OHLC stop touch'
                ambiguity+=int(both)
            elif D(bar['high'])>=target:
                price,reason=target,'OHLC target touch'
            else:
                price=None
            if price is not None:
                price*=1-slip
                pnl=cash(price*position['quantity']*(1-fee)-D(position['entry_total']))
                at_open=reason.startswith(('Pilot exit','Gap below','Target limit'))
                trade=dict(position,exit_at=(at if at_open else at+timedelta(minutes=5)).isoformat(),
                           exit_bar_start=at.isoformat(),exit_timing='BAR_OPEN' if at_open else 'WITHIN_BAR_TIME_UNKNOWN',exit=cash(price),pnl=pnl,reason=reason)
                position=None
        window.append(bar)
        if not attempted and daily_ok and at+timedelta(minutes=5)<start.replace(hour=ENTRY_CUTOFF.hour,minute=ENTRY_CUTOFF.minute):
            signal=opening_signal(window,day)
            if signal:
                attempted=True; pending=signal; note='First confirmed range break; next-bar-open model.'
    if position:
        trade=dict(position,exit_at=None,exit=None,pnl=None,reason='No observed regular-session exit; unresolved.')
    complete=missing==0
    pnl=trade['pnl'] if trade else 0
    return {'date':day.isoformat(),'coverage':'GAPS' if not complete else 'COMPLETE' if daily_ready else 'DAILY_UNAVAILABLE',
            'bars':len(rows),'expected_bars':BARS,'missing_bars':missing,'daily_filter':bool(daily_ok) if daily_ready else None,
            'attempted':attempted,'ambiguous_bars':ambiguity,'trade':trade,'note':note,
            'net_pnl':pnl if complete and daily_ready else None}


def metrics(rows):
    closed=[r['trade'] for r in rows if r['trade'] and r['trade']['pnl'] is not None]
    wins=[t['pnl'] for t in closed if t['pnl']>0]; losses=[t['pnl'] for t in closed if t['pnl']<0]
    known=all(r['net_pnl'] is not None for r in rows)
    cumulative=peak=drawdown=0
    for row in rows:
        if row['net_pnl'] is None:continue
        cumulative+=row['net_pnl'];peak=max(peak,cumulative);drawdown=max(drawdown,peak-cumulative)
    return {'sessions':len(rows),'complete_sessions':sum(r['coverage']=='COMPLETE' for r in rows),
            'closed_trades':len(closed),'unresolved_trades':sum(bool(r['trade'] and r['trade']['pnl'] is None) for r in rows),
            'closed_pnl':round(sum(t['pnl'] for t in closed),2),
            'net_pnl':round(sum(r['net_pnl'] for r in rows),2) if known else None,
            'win_rate_pct':round(len(wins)/len(closed)*100,2) if closed else None,
            'profit_factor':round(sum(wins)/-sum(losses),4) if losses else None,
            'observed_max_drawdown':round(drawdown,2),'path_complete':known}


def backtest(data, config, now):
    from app.services.equity_audit import audit_dataset
    cfg=settings(config)
    symbol,identity,source,dates,daily,bars=dataset(data,now)
    audit=audit_dataset(data,now)
    split=len(dates)-cfg['holdout_sessions']
    if split<1:
        raise ValueError('Reserve fewer holdout sessions than the total declared sessions.')
    rows=[run_session(date.fromisoformat(day),daily,bars,cfg) for day in dates]
    stress=dict(cfg,fee_bps=cfg['fee_bps']*2,slippage_bps=cfg['slippage_bps']*2)
    stressed=[run_session(date.fromisoformat(day),daily,bars,stress) for day in dates]
    return {'schema':'equity-bar-report-v1','model':MODEL,'session_policy':POLICY,'symbol':symbol,'identity':identity,'source':source,
            'data_sha256':digest(data),'spec_sha256':digest({'model':MODEL,'config':cfg,'dates':dates,'audit_spec_sha256':audit['spec_sha256']}),'config':cfg,
            'classification':'SYNTHETIC_TEST' if source['kind']=='SYNTHETIC' else 'UNQUALIFIED_RESEARCH',
            'live_execution_qualified':False,'generated_at':now.isoformat(),
            'split':{'development':dates[:split],'holdout':dates[split:],'rule':'Last N declared sessions; no parameter search.'},
            'development':metrics(rows[:split]),'holdout':metrics(rows[split:]),'all':metrics(rows),
            'double_cost_holdout':metrics(stressed[split:]),'sessions':rows,
            'data_audit':audit,
            'limits':['Fixed capital resets per session; results are an outcome study, not a compounded portfolio account.',
                      'Pilot prefix 09:15–15:15 IST; entry cutoff 15:00 and exit model 15:05, excluding closing auctions for all symbols.',
                      'Signals use prior daily bars and completed 5m bars. Entry is next bar open; stop wins ambiguous OHLC touches.',
                      'No spread, quote depth, queue or partial-fill data. This bar fill model is distinct from the sampled-quote paper engine.',
                      'Missing bars disable further entries and leave open outcomes unresolved; missing sessions are not zero returns.',
                      'Current identity, calendar, corporate actions and adjustment status are unverified for historical dates.',
                      'Later sessions are chronologically separated. Repeated inspection/tuning does not preserve an untouched holdout.',
                      'Declared universe has survivorship/selection risk. Fixed costs omit complete taxes, impact and capacity.',
                      'A historical report and positive P&L do not qualify autonomous live execution.']}
