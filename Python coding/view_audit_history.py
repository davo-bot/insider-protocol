#!/usr/bin/env python3
"""
Terminal-Based Audit History Viewer
Beautiful formatted output in terminal - NO Excel needed
"""

import csv
from datetime import datetime
from collections import defaultdict

HISTORY_FILE = "data/token_audit_records.csv"

def format_number(value, is_currency=False, is_percent=False):
    """Format numbers nicely"""
    try:
        num = float(value)
        if is_currency:
            return f"${num:,.0f}"
        elif is_percent:
            return f"{num:.1f}%"
        else:
            return f"{num:.1f}"
    except:
        return str(value)

def calculate_change(old_val, new_val):
    """Calculate percentage change"""
    try:
        old = float(old_val)
        new = float(new_val)
        if old == 0:
            return "N/A"
        change = ((new - old) / old) * 100
        if change > 0:
            return f"+{change:.1f}%"
        else:
            return f"{change:.1f}%"
    except:
        return ""

def clean_text(text):
    """Remove emojis and clean text"""
    if not text:
        return text
    
    replacements = {
        '🔥': 'HOT',
        '🟡': 'WATCH',
        '🟠': 'NEUTRAL',
        '🔴': 'AVOID',
        '✓': 'YES',
        '✗': 'NO',
        '⚠️': 'WARNING',
        '🚨': 'ALERT',
    }
    
    for emoji, replacement in replacements.items():
        text = text.replace(emoji, replacement)
    
    return text.strip()

def show_token_history(token_address):
    """Show beautiful comparison for a specific token"""
    
    try:
        with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            rows = [row for row in reader if row.get('token_address') == token_address]
    except FileNotFoundError:
        print(f"✗ {HISTORY_FILE} not found")
        return
    
    if len(rows) < 2:
        print(f"✗ Need at least 2 audits for comparison")
        print(f"  Found {len(rows)} audit(s) for this token")
        return
    
    prev = rows[-2]
    curr = rows[-1]
    
    print("\n" + "="*80)
    print("AUDIT HISTORY - Token Comparison")
    print("="*80)
    print(f"\nToken: {clean_text(curr.get('symbol', 'UNKNOWN'))}")
    print(f"Total Audits: {len(rows)}")
    
    print("\n" + "-"*80)
    print(f"{'Metric':<25} | {'Previous':<20} | {'Current':<20} | {'Change':<10}")
    print("-"*80)
    
    # Define comparisons
    comparisons = [
        ('Audit Time', 'timestamp', 'timestamp', False, False),
        ('Age (hours)', 'age_hours', 'age_hours', False, False),
        ('Market Cap', 'market_cap', 'market_cap', True, False),
        ('Liquidity', 'liquidity', 'liquidity', True, False),
        ('LP/MC Ratio', 'lp_mc_ratio', 'lp_mc_ratio', False, True),
        ('Volume 24h', 'volume_24h', 'volume_24h', True, False),
        ('Price Change 24h', 'price_change_24h', 'price_change_24h', False, True),
        ('Holder Count', 'holder_count', 'holder_count', False, False),
        ('Top 10 Holders %', 'top10_holders_pct', 'top10_holders_pct', False, True),
        ('ICI Score', 'ici_score', 'ici_score', False, False),
        ('Verdict', 'verdict', 'verdict', False, False),
        ('Recommendation', 'recommendation', 'recommendation', False, False),
    ]
    
    for label, prev_key, curr_key, is_currency, is_percent in comparisons:
        prev_val = prev.get(prev_key, 'N/A')
        curr_val = curr.get(curr_key, 'N/A')
        
        # Clean emojis
        prev_val = clean_text(str(prev_val))
        curr_val = clean_text(str(curr_val))
        
        # Format values
        if prev_key in ['timestamp']:
            # Just show time
            try:
                prev_val = prev_val[11:16] if len(prev_val) > 16 else prev_val
                curr_val = curr_val[11:16] if len(curr_val) > 16 else curr_val
            except:
                pass
        elif prev_key in ['verdict', 'recommendation']:
            # Text only
            pass
        else:
            # Format as number
            if is_currency:
                prev_val = format_number(prev_val, is_currency=True)
                curr_val = format_number(curr_val, is_currency=True)
            elif is_percent:
                prev_val = format_number(prev_val, is_percent=True)
                curr_val = format_number(curr_val, is_percent=True)
            else:
                prev_val = format_number(prev_val)
                curr_val = format_number(curr_val)
        
        # Calculate change
        change = ""
        if prev_key not in ['timestamp', 'verdict', 'recommendation']:
            change = calculate_change(prev.get(prev_key, 0), curr.get(curr_key, 0))
        
        print(f"{label:<25} | {prev_val:<20} | {curr_val:<20} | {change:<10}")
    
    print("="*80 + "\n")

def show_all_audits():
    """Show summary of all audits"""
    
    try:
        with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            rows = list(reader)
    except FileNotFoundError:
        print(f"✗ {HISTORY_FILE} not found")
        return
    
    if not rows:
        print("✗ No audits found")
        return
    
    # Group by token
    by_token = defaultdict(list)
    for row in rows:
        token = row.get('token_address', 'UNKNOWN')
        by_token[token].append(row)
    
    print("\n" + "="*80)
    print("ALL AUDIT HISTORY")
    print("="*80)
    print(f"\nTotal Audits: {len(rows)}")
    print(f"Unique Tokens: {len(by_token)}")
    
    print("\n" + "-"*80)
    print(f"{'Time':<17} | {'Symbol':<10} | {'ICI':<6} | {'Verdict':<12} | {'MC':<12} | {'Holders':<8}")
    print("-"*80)
    
    for row in rows[-20:]:  # Last 20 audits
        time = row.get('timestamp', '')[:16]
        symbol = clean_text(row.get('symbol', 'UNK'))[:10]
        ici = format_number(row.get('ici_score', 0))
        verdict = clean_text(row.get('verdict', 'N/A'))[:12]
        mc = format_number(row.get('market_cap', 0), is_currency=True)
        holders = row.get('holder_count', '0')
        
        print(f"{time:<17} | {symbol:<10} | {ici:<6} | {verdict:<12} | {mc:<12} | {holders:<8}")
    
    print("\n" + "="*80)
    print("\nTOKENS WITH MULTIPLE AUDITS:")
    print("-"*80)
    
    for token, audits in by_token.items():
        if len(audits) > 1:
            first = audits[0]
            last = audits[-1]
            symbol = clean_text(first.get('symbol', 'UNK'))
            count = len(audits)
            
            first_ici = format_number(first.get('ici_score', 0))
            last_ici = format_number(last.get('ici_score', 0))
            ici_change = calculate_change(first.get('ici_score', 0), last.get('ici_score', 0))
            
            print(f"\n{symbol} ({count} audits):")
            print(f"  First ICI: {first_ici} → Latest ICI: {last_ici} ({ici_change})")
            print(f"  Token: {token[:16]}...")
    
    print("\n" + "="*80 + "\n")

def show_stats():
    """Show summary statistics"""
    
    try:
        with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            rows = list(reader)
    except FileNotFoundError:
        print(f"✗ {HISTORY_FILE} not found")
        return
    
    if not rows:
        print("✗ No audits found")
        return
    
    # Calculate stats
    total = len(rows)
    
    verdicts = defaultdict(int)
    for row in rows:
        verdict = clean_text(row.get('verdict', 'UNKNOWN'))
        verdicts[verdict] += 1
    
    ici_scores = [float(row.get('ici_score', 0)) for row in rows if row.get('ici_score')]
    avg_ici = sum(ici_scores) / len(ici_scores) if ici_scores else 0
    
    print("\n" + "="*80)
    print("AUDIT STATISTICS")
    print("="*80)
    
    print(f"\nTotal Audits: {total}")
    print(f"Average ICI Score: {avg_ici:.1f}/100")
    
    print("\nVerdicts:")
    for verdict, count in sorted(verdicts.items(), key=lambda x: x[1], reverse=True):
        pct = (count / total) * 100
        print(f"  {verdict:<15} {count:>3} ({pct:.1f}%)")
    
    print("\nICI Score Distribution:")
    ici_80_plus = len([s for s in ici_scores if s >= 80])
    ici_70_79 = len([s for s in ici_scores if 70 <= s < 80])
    ici_60_69 = len([s for s in ici_scores if 60 <= s < 70])
    ici_below_60 = len([s for s in ici_scores if s < 60])
    
    print(f"  80+ (BUY zone):      {ici_80_plus:>3} ({ici_80_plus/len(ici_scores)*100:.1f}%)")
    print(f"  70-79 (WATCH zone):  {ici_70_79:>3} ({ici_70_79/len(ici_scores)*100:.1f}%)")
    print(f"  60-69 (NEUTRAL):     {ici_60_69:>3} ({ici_60_69/len(ici_scores)*100:.1f}%)")
    print(f"  <60 (AVOID zone):    {ici_below_60:>3} ({ici_below_60/len(ici_scores)*100:.1f}%)")
    
    print("\n" + "="*80 + "\n")

def main():
    import sys
    
    if len(sys.argv) < 2:
        print("\nUsage:")
        print("  python3 view_audit_history.py <command> [token_address]")
        print("\nCommands:")
        print("  all         - Show all audits")
        print("  stats       - Show statistics")
        print("  compare <TOKEN_ADDRESS> - Compare audits for specific token")
        print("\nExamples:")
        print("  python3 view_audit_history.py all")
        print("  python3 view_audit_history.py stats")
        print("  python3 view_audit_history.py compare DAbU...")
        return
    
    command = sys.argv[1].lower()
    
    if command == 'all':
        show_all_audits()
    elif command == 'stats':
        show_stats()
    elif command == 'compare' and len(sys.argv) > 2:
        show_token_history(sys.argv[2])
    else:
        print("✗ Invalid command")
        print("Run: python3 view_audit_history.py")

if __name__ == "__main__":
    main()
