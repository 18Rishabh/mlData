"""Offline closed-trade report. Input trades are hypothetical, not broker fills."""
import argparse
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from fills import number


def summarize(document):
    config = document['experiment']
    if config.get('mode') != 'PAPER' or config.get('data_kind') not in ('SYNTHETIC', 'RECORDED'):
        raise ValueError('Explicit PAPER mode and data kind required')
    for key in ('strategy_version', 'entry_rule', 'exit_rule', 'contract_rule', 'cost_assumption'):
        if not isinstance(config.get(key), str) or not config[key].strip():
            raise ValueError('Missing experiment definition: '+key)
    capital = number(config['capital'])
    if capital <= 0:
        raise ValueError('Positive hypothetical capital required')
    trades = []
    identities = set()
    for trade in document['closed_trades']:
        identifier = trade['id']
        if not isinstance(identifier, str) or not identifier or identifier in identities:
            raise ValueError('Unique trade IDs required')
        identities.add(identifier)
        entry_at, exit_at = (datetime.fromisoformat(trade[k]) for k in ('entry_at','exit_at'))
        if entry_at.utcoffset() is None or exit_at.utcoffset() is None or exit_at < entry_at:
            raise ValueError('Valid timezone-aware trade times required')
        quantity = trade['quantity']
        if type(quantity) is not int or quantity <= 0:
            raise ValueError('Positive integer quantity required')
        if trade['side'] != 'LONG':
            raise ValueError('Report supports bought options only')
        entry, exit_price, costs = (number(trade[k]) for k in ('entry_price','exit_price','total_costs'))
        if entry <= 0:
            raise ValueError('Positive entry price required')
        trades.append((entry_at, exit_at, identifier, (exit_price-entry)*quantity-costs))
    trades.sort(key=lambda t: (t[0], t[1], t[2]))
    if any(b[0] < a[1] for a,b in zip(trades,trades[1:])):
        raise ValueError('Single-position experiment cannot contain overlapping trades')
    equity = peak = capital
    drawdown = Decimal(0)
    loss_streak = max_streak = 0
    wins = losses = flat = 0
    curve = []
    for _, closed, identifier, pnl in trades:
        equity += pnl
        peak = max(peak, equity)
        drawdown = max(drawdown, peak-equity)
        wins += pnl > 0
        losses += pnl < 0
        flat += pnl == 0
        loss_streak = loss_streak+1 if pnl < 0 else 0
        max_streak = max(max_streak, loss_streak)
        curve.append({'id':identifier,'closed_at':closed.isoformat(),'net_pnl':str(pnl),'closed_equity':str(equity)})
    return {'mode':'PAPER','data_kind':config['data_kind'],'experiment':config,
            'closed_trades':len(trades),'wins':wins,'losses':losses,'flat':flat,
            'net_pnl':str(equity-capital),'ending_closed_equity':str(equity),
            'max_closed_trade_drawdown':str(drawdown),'max_consecutive_losses':max_streak,
            'win_rate_pct':float(Decimal(wins)*100/len(trades)) if trades else None,
            'curve':curve,'limitations':['Closed-trade accounting only; no intratrade or open-position drawdown.',
            'Input costs and fills are supplied assumptions, not independently verified.',
            'No strategy execution, risk enforcement or evidence of profitability.']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    args = parser.parse_args()
    print(json.dumps(summarize(json.loads(args.input.read_text(encoding='utf-8'))), indent=2))
