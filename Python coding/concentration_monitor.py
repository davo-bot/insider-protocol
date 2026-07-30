#!/usr/bin/env python3
"""
Real-Time Concentration Monitor
Tracks holder concentration changes to detect insider accumulation
"""

import requests
import csv
import os
from dotenv import load_dotenv
from datetime import datetime, timedelta

load_dotenv()

RUGCHECK_TOKEN = os.getenv('RUGCHECK_TOKEN')
HISTORY_FILE = "data/token_audit_records.csv"

def get_current_concentration(token_address):
    """
    Get current holder concentration from RugCheck
    
    Returns:
        dict: {
            'top10_pct': float,
            'holder_count': int,
            'timestamp': str
        }
    """
    
    url = f"https://api.rugcheck.xyz/v1/tokens/{token_address}/report"
    headers = {"Authorization": f"Bearer {RUGCHECK_TOKEN}"}
    
    try:
        response = requests.get(url, headers=headers, timeout=15)
        
        if response.status_code != 200:
            return None
        
        data = response.json()
        holders = data.get('topHolders', [])
        
        # Calculate top 10 percentage
        top10_pct = sum(h.get('pct', 0) for h in holders[:10])
        holder_count = data.get('holderCount', len(holders))
        
        return {
            'top10_pct': top10_pct,
            'holder_count': holder_count,
            'timestamp': datetime.now().isoformat()
        }
        
    except Exception as e:
        print(f"Error fetching concentration: {e}")
        return None

def get_historical_concentration(token_address):
    """
    Get concentration data from audit history
    
    Returns:
        list of dict: Previous concentration snapshots
    """
    
    if not os.path.isfile(HISTORY_FILE):
        return []
    
    snapshots = []
    
    try:
        with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row['token_address'] == token_address:
                    snapshots.append({
                        'timestamp': row.get('timestamp'),
                        'top10_pct': float(row.get('top10_holders_pct', 0)),
                        'holder_count': int(row.get('holder_count', 0)),
                        'ici_score': float(row.get('ici_score', 0))
                    })
    except Exception as e:
        print(f"Error reading history: {e}")
    
    return snapshots

def analyze_concentration_trend(token_address):
    """
    Analyze concentration trend over time
    
    Returns:
        dict: {
            'current_top10': float,
            'previous_top10': float,
            'change_pct': float,
            'time_delta_minutes': float,
            'trend': str ('RISING', 'STABLE', 'DECLINING'),
            'risk_level': str ('CRITICAL', 'HIGH', 'MODERATE', 'LOW')
        }
    """
    
    # Get current concentration
    current = get_current_concentration(token_address)
    
    if not current:
        return {
            'error': 'Unable to fetch current concentration',
            'risk_level': 'UNKNOWN'
        }
    
    # Get historical data
    history = get_historical_concentration(token_address)
    
    if not history:
        return {
            'current_top10': current['top10_pct'],
            'previous_top10': None,
            'change_pct': 0,
            'time_delta_minutes': 0,
            'trend': 'FIRST_AUDIT',
            'risk_level': 'HIGH' if current['top10_pct'] > 80 else 'MODERATE' if current['top10_pct'] > 50 else 'LOW'
        }
    
    # Get most recent historical snapshot
    previous = history[-1]
    
    # Calculate changes
    current_top10 = current['top10_pct']
    previous_top10 = previous['top10_pct']
    change_pct = current_top10 - previous_top10
    
    # Calculate time delta
    try:
        prev_time = datetime.fromisoformat(previous['timestamp'])
        curr_time = datetime.fromisoformat(current['timestamp'])
        time_delta = (curr_time - prev_time).total_seconds() / 60  # minutes
    except:
        time_delta = 0
    
    # Determine trend
    if change_pct > 5:
        trend = 'RISING'
    elif change_pct < -5:
        trend = 'DECLINING'
    else:
        trend = 'STABLE'
    
    # Determine risk level
    if current_top10 > 80:
        risk_level = 'CRITICAL'
    elif current_top10 > 50 and change_pct > 10:
        risk_level = 'CRITICAL'  # Fast accumulation
    elif current_top10 > 50 and change_pct > 5:
        risk_level = 'HIGH'
    elif current_top10 > 50:
        risk_level = 'MODERATE'
    else:
        risk_level = 'LOW'
    
    return {
        'current_top10': current_top10,
        'previous_top10': previous_top10,
        'change_pct': change_pct,
        'time_delta_minutes': time_delta,
        'trend': trend,
        'risk_level': risk_level,
        'holder_count': current['holder_count']
    }

def should_override_to_avoid(token_address):
    """
    Determine if concentration warrants safety override to AVOID
    
    Returns:
        tuple: (should_override: bool, reason: str)
    """
    
    trend = analyze_concentration_trend(token_address)
    
    if 'error' in trend:
        return (False, '')
    
    # Critical thresholds
    if trend['current_top10'] > 90:
        return (True, f"EXTREME concentration: {trend['current_top10']:.0f}% in top 10")
    
    if trend['current_top10'] > 80:
        return (True, f"High concentration: {trend['current_top10']:.0f}% in top 10 (Override threshold)")
    
    # Rising concentration + already high = rug setup
    if trend['current_top10'] > 50 and trend['change_pct'] > 15:
        return (True, f"Rapid accumulation: +{trend['change_pct']:.0f}% in {trend['time_delta_minutes']:.0f}min")
    
    # Penguin-style spike pattern
    if trend['change_pct'] > 25 and trend['time_delta_minutes'] < 60:
        return (True, f"Concentration spike: +{trend['change_pct']:.0f}% (Penguin pattern)")
    
    return (False, '')

def display_concentration_report(token_address, symbol='UNKNOWN'):
    """
    Display formatted concentration report
    """
    
    print("\n" + "="*80)
    print("CONCENTRATION ANALYSIS")
    print("="*80)
    
    trend = analyze_concentration_trend(token_address)
    
    if 'error' in trend:
        print(f"\nWarning: {trend['error']}")
        return
    
    print(f"\nToken: {symbol}")
    print(f"Holder Count: {trend.get('holder_count', 'N/A')}")
    
    if trend['trend'] == 'FIRST_AUDIT':
        print(f"\nTop 10 Holders: {trend['current_top10']:.1f}%")
        print(f"Risk Level: {trend['risk_level']}")
        print(f"\nFirst audit - no trend data available")
    else:
        print(f"\nTop 10 Concentration:")
        print(f"  Previous: {trend['previous_top10']:.1f}%")
        print(f"  Current:  {trend['current_top10']:.1f}%")
        print(f"  Change:   {trend['change_pct']:+.1f}% over {trend['time_delta_minutes']:.0f} minutes")
        
        print(f"\nTrend: {trend['trend']}")
        print(f"Risk Level: {trend['risk_level']}")
    
    # Override recommendation
    should_override, reason = should_override_to_avoid(token_address)
    
    if should_override:
        print(f"\nSAFETY OVERRIDE RECOMMENDED")
        print(f"   Reason: {reason}")
        print(f"   Action: Override to AVOID regardless of ICI score")
    
    print("="*80 + "\n")

def main():
    """Test the concentration monitor"""
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python3 concentration_monitor.py <TOKEN_ADDRESS> [SYMBOL]")
        return
    
    token = sys.argv[1]
    symbol = sys.argv[2] if len(sys.argv) > 2 else 'UNKNOWN'
    
    display_concentration_report(token, symbol)

if __name__ == "__main__":
    main()
