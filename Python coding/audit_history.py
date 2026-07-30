#!/usr/bin/env python3
"""
Audit History Tracker
Logs audits to CSV and displays previous history.
"""

import csv
import os
from datetime import datetime

HISTORY_FILE = "data/token_audit_records.csv"

FIELDNAMES = [
    'timestamp', 'token_address', 'symbol', 'name', 'age_hours',
    'market_cap', 'liquidity', 'lp_mc_ratio', 'volume_24h',
    'price_change_24h', 'txns_buys', 'txns_sells',
    'ac', 'lmi', 'hvr', 'ivsd', 'sri', 'ici_score',
    'verdict', 'recommendation', 'holder_count',
    'top10_holders_pct', 'mint_ok', 'freeze_ok', 'chart_url'
]

def clean_text(text):
    """Remove emojis and clean text"""
    if not text: return ''
    text = str(text)
    replacements = {'🔥': 'HOT', '🟡': 'WATCH', '🟠': 'NEUTRAL', '🔴': 'AVOID', '✓': 'YES', '✗': 'NO', '⚠️': '', '🚨': '', '💡': ''}
    for emoji, replacement in replacements.items():
        text = text.replace(emoji, replacement)
    parts = text.split()
    return parts[0] if parts else ''

def get_previous_audits(token_address):
    """Get all previous audits for a token"""
    if not os.path.isfile(HISTORY_FILE):
        return []
    
    previous = []
    try:
        with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row['token_address'] == token_address:
                    previous.append(row)
    except Exception:
        return []
    return previous

def show_comparison(token_address):
    """Display previous audit results for this token"""
    previous = get_previous_audits(token_address)
    if not previous:
        return

    print("\n" + "="*80)
    print(f"🕒 PREVIOUS AUDITS ({len(previous)} found)")
    print("="*80)
    print(f"{'Time':<16} | {'MC':<8} | {'ICI':<5} | {'Verdict':<10}")
    print("-" * 50)
    
    # Show last 3 audits
    for row in previous[-3:]:
        # Handle cases where CSV might have empty string for market cap
        mc_val = float(row.get('market_cap', 0) or 0)
        time_str = row.get('timestamp', '')[5:] # Strip year for space
        print(f"{time_str:<16} | ${mc_val/1000:<7.0f}k | {row.get('ici_score',0):<5} | {row.get('verdict','UNK')}")

def log_audit(token_address, audit_data):
    """Log audit to CSV"""
    
    verdict_clean = clean_text(audit_data.get('verdict', 'UNKNOWN'))
    rec_clean = clean_text(audit_data.get('recommendation', 'N/A'))
    
    row = {
        'timestamp': datetime.now().strftime('%Y-%m-%dT%H:%M'),
        'token_address': token_address,
        'symbol': clean_text(audit_data.get('symbol', 'UNK')),
        'name': clean_text(audit_data.get('name', 'Unknown')),
        'age_hours': round(audit_data.get('age_hours', 0), 2),
        'market_cap': round(audit_data.get('market_cap', 0), 2),
        'liquidity': round(audit_data.get('liquidity', 0), 2),
        'lp_mc_ratio': round(audit_data.get('lp_mc_ratio', 0), 4),
        'volume_24h': round(audit_data.get('volume_24h', 0), 2),
        'price_change_24h': round(audit_data.get('price_change_24h', 0), 2),
        'txns_buys': audit_data.get('txns_buys', 0),
        'txns_sells': audit_data.get('txns_sells', 0),
        'ac': round(audit_data.get('ac', 0), 2),
        'lmi': round(audit_data.get('lmi', 0), 2),
        'hvr': round(audit_data.get('hvr', 0), 2),
        'ivsd': round(audit_data.get('ivsd', 0), 2),
        'sri': round(audit_data.get('sri', 0), 2),
        'ici_score': round(audit_data.get('ici_score', 0), 1),
        'verdict': verdict_clean,
        'recommendation': rec_clean,
        'holder_count': audit_data.get('holder_count', 0),
        'top10_holders_pct': round(audit_data.get('top10_holders_pct', 0), 1),
        'mint_ok': 'YES' if audit_data.get('mint_ok', False) else 'NO',
        'freeze_ok': 'YES' if audit_data.get('freeze_ok', False) else 'NO',
        'chart_url': audit_data.get('chart_url', '')
    }
    
    file_exists = os.path.isfile(HISTORY_FILE)
    
    try:
        with open(HISTORY_FILE, 'a', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            if not file_exists:
                writer.writeheader()
            writer.writerow(row)
        print(f"\n💾 Logged to {HISTORY_FILE}")
    except Exception as e:
        print(f"\n✗ Failed to log history: {e}")
