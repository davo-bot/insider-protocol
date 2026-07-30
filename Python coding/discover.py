#!/usr/bin/env python3
"""
NVF Discover v2.1 - Fixed DexScreener API + Rate-limits
discover.py - Manual pre-pump scanner
"""

import requests
import json
from datetime import datetime
import csv
import time
from nvf_filter import filter_tokens_nvf

def fmt_mc(val):
    if val >= 1_000_000:
        return f"${val/1_000_000:.1f}M"
    elif val >= 1_000:
        return f"${val/1_000:.0f}K"
    else:
        return f"${val:,.0f}"

# FIXED API - Rate limit safe (60 req/min)
TOKEN_PROFILES_URL = "https://api.dexscreener.com/token-profiles/latest/v1"
TOKENSURL = "https://api.dexscreener.com/latest/dex/tokens/{}"

def fetch_new_solana_pairs(max_pairs=100):
    """Fetch NEW Solana token profiles then get their pair data - rate limit safe"""
    print("  [1/3] Fetching token profiles...", end='', flush=True)

    # Step 1: Get latest token profiles
    profiles = []
    for attempt in range(3):
        try:
            resp = requests.get(TOKEN_PROFILES_URL, timeout=20)
            if resp.status_code == 429:
                time.sleep(2 ** attempt)
                continue
            resp.raise_for_status()
            profiles = resp.json()
            print(f"       ✓ {len(profiles)} retrieved")
            break
        except Exception as e:
            print(f"\n       Attempt {attempt+1} failed: {e}")
            time.sleep(2)

    if not profiles:
        print("\n  Failed to fetch token profiles")
        return []

    # Step 2: Filter for Solana tokens
    solana_tokens = [p for p in profiles if p.get('chainId') == 'solana'][:max_pairs]
    print(f"  [2/3] {len(solana_tokens)} Solana tokens selected")

    # Step 3: Get pair data for each token
    all_pairs = []
    print()

    for i, token in enumerate(solana_tokens, 1):
        token_addr = token.get('tokenAddress')
        if not token_addr:
            continue

        try:
            url = TOKENSURL.format(token_addr)
            r = requests.get(url, timeout=10)

            if r.status_code == 429:
                time.sleep(1)
                r = requests.get(url, timeout=10)

            if r.status_code == 200:
                data = r.json()
                pairs = data.get('pairs', []) or []
                sol_pairs = [p for p in pairs if p.get('chainId') == 'solana']
                all_pairs.extend(sol_pairs)
                _f = int(30 * i / len(solana_tokens))
                print(f"  [{'█' * _f}{'░' * (30 - _f)}] {i}/{len(solana_tokens)}", end='\r', flush=True)

            time.sleep(0.1)

        except Exception:
            continue

    print(f"\n  [3/3] Fetching pair data for {len(solana_tokens)} tokens... ✓ {len(all_pairs)} pairs\n")

    return all_pairs

def search_incubation_tokens():
    """Main NVF discovery pipeline"""
    print("\n" + "="*80)
    print("INSIDER PROTOCOL".center(80))
    print("Scanning new Solana tokens for candidates".center(80))
    print("="*80 + "\n")
    
    all_pairs = fetch_new_solana_pairs()
    if not all_pairs:
        print("No new Solana pairs fetched from API")
        return []
    
    print("  Applying NVF filters...")
    for _i in range(31):
        print(f"  [{'█' * _i}{'░' * (30 - _i)}]", end='\r', flush=True)
        time.sleep(0.01)
    print(f"  [{'█' * 30}]\n")
    candidates = filter_tokens_nvf(all_pairs)
    
    if not candidates:
        print("\n" + "="*80)
        print("SCAN COMPLETE".center(80))
        print("="*80)
        print()
        print("  0 candidates this scan — filters working correctly.".center(80))
        print("  Token list refreshes every ~60 minutes.".center(80))
        print()
        print("  \u21bb  Try again in 30–60 minutes.".center(80))
        print()
        print("="*80 + "\n")
        return []
    
    # Format output
    formatted = []
    for c in candidates:
        formatted.append({
            'tokenaddress': c.get('token_address'),
            'symbol': c.get('symbol', 'UNK'),
            'name': c.get('name', ''),
            'marketcap': c.get('market_cap', 0),
            'liquidity': c.get('liquidity', 0),
            'age_minutes': c.get('age_minutes', 0),
            'price_change_24h': c.get('price_change_24h', 0),
            'viralityscore': c.get('virality_score', 0),
            'url': c.get('url', '')
        })

    print("\n" + "="*80)
    print("CANDIDATES".center(80))
    print("="*80)
    print(f"\n  {'#':<5}{'Symbol':<10}{'Mkt Cap':<13}{'Liquidity':<13}{'Age':<10}{'Virality':<11}{'Δ24h'}")
    print("  " + "─"*68)

    for i, token in enumerate(formatted[:15], 1):
        age = token['age_minutes']
        age_str = f"{age:.0f} min" if age else "?"
        chg = token['price_change_24h']
        chg_str = f"{chg:+.1f}%" if chg is not None else "n/a"
        print(f"  {i:<5}{token['symbol']:<10}{fmt_mc(token['marketcap']):<13}{fmt_mc(token['liquidity']):<13}{age_str:<10}{token['viralityscore']:.2f}       {chg_str}")
        print(f"       {token['url']}\n")

    print("  " + "─"*68)
    print("  Audit top candidates:")
    for token in formatted[:5]:
        print(f"    audit {token['tokenaddress']}")

    return formatted[:15]

def save_discoveries(candidates):
    """Save to CSV"""
    if not candidates:
        return
    
    timestamp = datetime.now().strftime('%d-%m-%y_%H%M')
    filename = f'data/snapshots/NVF_scan_{timestamp}.csv'
    
    with open(filename, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=candidates[0].keys())
        writer.writeheader()
        writer.writerows(candidates)
    
    print(f"\n💾 Saved → {filename}\n")

def main():
    candidates = search_incubation_tokens()
    if candidates:
        save_discoveries(candidates)

if __name__ == "__main__":
    main()
