#!/usr/bin/env python3
"""
Trades Log System - SIMPLIFIED
Auto-pulls token data from token_audit_records.csv
"""

import csv
import os
from datetime import datetime
import sys

TRADES_FILE = "data/trades_log.csv"
HISTORY_FILE = "data/token_audit_records.csv"

def fmt_mc(val):
    if val >= 1_000_000:
        return f"${val/1_000_000:.1f}M"
    elif val >= 1_000:
        return f"${val/1_000:.0f}K"
    else:
        return f"${val:,.0f}"

FIELDNAMES = [
    'entry_time',
    'token_address',
    'symbol',
    'entry_mc',
    'position_gbp',
    'entry_ici',
    'entry_verdict',
    'exit_time',
    'exit_mc',
    'outcome_gbp',
    'outcome_pct',
    'exit_reason'
]

def get_latest_audit(token_address):
    """Get the most recent audit for a token from token_audit_records.csv"""
    
    if not os.path.isfile(HISTORY_FILE):
        return None
    
    try:
        with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            audits = [row for row in reader if row['token_address'] == token_address]
        
        if audits:
            return audits[-1]  # Most recent
    except:
        pass
    
    return None

def log_entry(token_address, position_gbp, entry_mc):
    """Log a new position entry - auto-pulls token data from audit history"""
    
    # Get token data from latest audit
    audit = get_latest_audit(token_address)
    
    if not audit:
        print(f"\n✗ Token not found in audit history")
        print(f"  Run: insider-audit {token_address}")
        print(f"  Then try again")
        return
    
    symbol = audit.get('symbol', 'UNK')
    entry_ici = audit.get('ici_score', 0)
    entry_verdict = audit.get('verdict', 'N/A')
    
    row = {
        'entry_time': datetime.now().strftime('%Y-%m-%dT%H:%M'),
        'token_address': token_address,
        'symbol': symbol,
        'entry_mc': entry_mc,
        'position_gbp': position_gbp,
        'entry_ici': entry_ici,
        'entry_verdict': entry_verdict,
        'exit_time': '',
        'exit_mc': '',
        'outcome_gbp': '',
        'outcome_pct': '',
        'exit_reason': ''
    }
    
    file_exists = os.path.isfile(TRADES_FILE)
    
    with open(TRADES_FILE, 'a', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        
        if not file_exists:
            writer.writeheader()
        
        writer.writerow(row)
    
    print(f"\n💰 TRADE LOGGED")
    print(f"   Token: {symbol}")
    print(f"   Entry MC: {fmt_mc(entry_mc)}")
    print(f"   Position: £{position_gbp}")
    print(f"   Entry ICI: {entry_ici}")
    print(f"   Verdict: {entry_verdict}")

def get_active_position(token_address):
    """Get active position for a token (if any)"""
    
    if not os.path.isfile(TRADES_FILE):
        return None
    
    with open(TRADES_FILE, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for trade in reader:
            if trade['token_address'] == token_address and not trade['exit_time']:
                return trade
    
    return None

def calculate_current_pnl(token_address, current_mc, current_ici):
    """Calculate current P&L for active position"""
    
    position = get_active_position(token_address)
    if not position:
        return None
    
    entry_mc = float(position['entry_mc'])
    position_gbp = float(position['position_gbp'])
    entry_ici = float(position['entry_ici'])
    
    mc_multiplier = current_mc / entry_mc if entry_mc > 0 else 0
    current_value_gbp = position_gbp * mc_multiplier
    pnl_gbp = current_value_gbp - position_gbp
    pnl_pct = (pnl_gbp / position_gbp) * 100
    
    return {
        'symbol': position['symbol'],
        'entry_time': position['entry_time'],
        'entry_mc': entry_mc,
        'current_mc': current_mc,
        'position_gbp': position_gbp,
        'current_value_gbp': current_value_gbp,
        'pnl_gbp': pnl_gbp,
        'pnl_pct': pnl_pct,
        'entry_ici': entry_ici,
        'current_ici': current_ici,
        'ici_change': current_ici - entry_ici
    }

def update_exit(token_address, exit_mc, exit_reason='Manual exit'):
    """Update a position with exit data"""
    
    if not os.path.isfile(TRADES_FILE):
        print("✗ No trades log found")
        return
    
    # Read all trades
    trades = []
    with open(TRADES_FILE, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        trades = list(reader)
    
    # Find open position for this token
    updated = False
    for trade in trades:
        if trade['token_address'] == token_address and not trade['exit_time']:
            # Calculate P&L
            entry_mc = float(trade['entry_mc'])
            position_gbp = float(trade['position_gbp'])
            
            mc_multiplier = exit_mc / entry_mc if entry_mc > 0 else 0
            outcome_gbp = position_gbp * mc_multiplier
            outcome_pct = ((outcome_gbp - position_gbp) / position_gbp) * 100
            
            # Update trade
            trade['exit_time'] = datetime.now().strftime('%Y-%m-%dT%H:%M')
            trade['exit_mc'] = exit_mc
            trade['outcome_gbp'] = round(outcome_gbp, 2)
            trade['outcome_pct'] = round(outcome_pct, 1)
            trade['exit_reason'] = exit_reason
            
            updated = True
            
            print(f"\n💰 TRADE CLOSED")
            print(f"   Token: {trade['symbol']}")
            print(f"   Entry MC: {fmt_mc(entry_mc)} → Exit MC: {fmt_mc(exit_mc)}")
            print(f"   Position: £{position_gbp} → £{outcome_gbp:.2f}")
            
            if outcome_pct > 0:
                print(f"   Return: +£{outcome_gbp - position_gbp:.2f} ({outcome_pct:+.1f}%) ✅")
            else:
                print(f"   Return: £{outcome_gbp - position_gbp:.2f} ({outcome_pct:.1f}%) 📉")
            
            break
    
    if not updated:
        print(f"✗ No open position found for {token_address}")
        return
    
    # Write back
    with open(TRADES_FILE, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(trades)

def show_active_positions():
    """Show all open positions"""
    
    if not os.path.isfile(TRADES_FILE):
        print("\n💰 No trades log found - start logging entries!")
        return
    
    with open(TRADES_FILE, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        active = [t for t in reader if not t['exit_time']]
    
    if not active:
        print("\n💰 No active positions")
        return
    
    print("\n" + "="*80)
    print("💰 ACTIVE POSITIONS")
    print("="*80)
    print(f"\n{'Symbol':<10} | {'Entry Time':<16} | {'Entry MC':<12} | {'Position':<10} | {'ICI':<5}")
    print("-" * 80)
    
    for trade in active:
        symbol = trade['symbol'][:10]
        time = trade['entry_time'][5:]
        mc = fmt_mc(float(trade['entry_mc']))
        pos = f"£{float(trade['position_gbp'])}"
        ici = trade['entry_ici']
        
        print(f"{symbol:<10} | {time:<16} | {mc:<12} | {pos:<10} | {ici:<5}")
    
    print("\n" + "="*80)
    print(f"Total: {len(active)} open position(s)")
    print("\n💡 Re-audit to see current P&L:")
    for trade in active:
        addr = trade['token_address']
        print(f"   insider-audit {addr}")
    print("="*80 + "\n")

def show_trade_stats():
    """Show trading statistics"""
    
    if not os.path.isfile(TRADES_FILE):
        print("\n💰 No trades yet - start logging your entries!")
        return
    
    with open(TRADES_FILE, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        trades = list(reader)
    
    closed = [t for t in trades if t['exit_time']]
    active = [t for t in trades if not t['exit_time']]
    
    if not trades:
        print("\n💰 No trades yet - start logging your entries!")
        return
    
    print("\n" + "="*80)
    print("💰 TRADE STATISTICS")
    print("="*80)
    
    print(f"\nTotal Trades: {len(trades)}")
    print(f"  Active: {len(active)}")
    print(f"  Closed: {len(closed)}")
    
    if closed:
        outcomes = [float(t['outcome_pct']) for t in closed if t['outcome_pct']]
        
        winners = len([o for o in outcomes if o > 0])
        losers = len([o for o in outcomes if o < 0])
        
        avg_return = sum(outcomes) / len(outcomes) if outcomes else 0
        best = max(outcomes) if outcomes else 0
        worst = min(outcomes) if outcomes else 0
        
        print(f"\nClosed Trade Performance:")
        print(f"  Winners: {winners} ({winners/len(closed)*100:.1f}%)")
        print(f"  Losers: {losers} ({losers/len(closed)*100:.1f}%)")
        print(f"  Average Return: {avg_return:+.1f}%")
        print(f"  Best Trade: {best:+.1f}%")
        print(f"  Worst Trade: {worst:+.1f}%")
        
        # 2x threshold for Phase 1 validation
        hits_2x = len([o for o in outcomes if o >= 100])
        success_rate = (hits_2x / len(closed)) * 100 if closed else 0
        
        print(f"\n📊 Phase 1 Validation:")
        print(f"  Hit 2x or better: {hits_2x}/{len(closed)} ({success_rate:.1f}%)")
        
        if len(closed) >= 15:
            if success_rate >= 50:
                print(f"  ✅ SUCCESS - Launch entry strategy validated!")
            elif success_rate >= 40:
                print(f"  ⚠️  BORDERLINE - Need more data or refinement")
            else:
                print(f"  ❌ FAIL - Consider pivoting to survivor strategy")
        else:
            remaining = 15 - len(closed)
            print(f"  ⏳ {remaining} more trades needed for validation")
        
        # Show recent closed trades
        print(f"\nRecent Closed Trades:")
        print(f"{'Symbol':<10} | {'Entry→Exit MC':<25} | {'Return':<15}")
        print("-" * 55)
        
        for trade in closed[-5:]:
            symbol = trade['symbol'][:10]
            entry_mc = float(trade['entry_mc'])
            exit_mc = float(trade['exit_mc'])
            outcome = float(trade['outcome_pct'])
            
            mc_str = f"{fmt_mc(entry_mc)}→{fmt_mc(exit_mc)}"
            
            if outcome >= 100:
                outcome_str = f"{outcome:+.1f}% 🎯"
            elif outcome > 0:
                outcome_str = f"{outcome:+.1f}% ✅"
            else:
                outcome_str = f"{outcome:+.1f}% 📉"
            
            print(f"{symbol:<10} | {mc_str:<25} | {outcome_str:<15}")
    
    print("\n" + "="*80 + "\n")

def main():
    if len(sys.argv) < 2:
        print("\nUsage:")
        print("  trade-entry <TOKEN_ADDRESS> <POSITION_£> <ENTRY_MC>")
        print("  trade-exit <TOKEN_ADDRESS> <EXIT_MC>")
        print("  trade-active")
        print("  trade-stats")
        print("\nExamples:")
        print("  trade-entry ABC123... 5 50000")
        print("  trade-exit ABC123... 100000")
        print("  trade-active")
        print("  trade-stats")
        return
    
    command = sys.argv[1].lower()
    
    if command == 'entry' and len(sys.argv) >= 5:
        token = sys.argv[2]
        position = float(sys.argv[3])
        entry_mc = float(sys.argv[4])
        log_entry(token, position, entry_mc)
    
    elif command == 'exit' and len(sys.argv) >= 3:
        token = sys.argv[2]
        exit_mc = float(sys.argv[3])
        update_exit(token, exit_mc)
    
    elif command == 'active':
        show_active_positions()
    
    elif command == 'stats':
        show_trade_stats()
    
    else:
        print("✗ Invalid command or missing arguments")
        print("Run: python3 trades_log.py for usage")

if __name__ == "__main__":
    main()
