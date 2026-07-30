import requests
import json
from datetime import datetime
import csv

def fetch_jupiter_tokens():
    """
    Fetch from Jupiter API - most reliable for Solana
    No authentication required
    """
    try:
        print("Fetching token list from Jupiter...")
        
        # Get all verified tokens
        url = "https://token.jup.ag/all"
        response = requests.get(url, timeout=20)
        response.raise_for_status()
        all_tokens = response.json()
        
        print(f"✅ Retrieved {len(all_tokens)} tokens")
        print("Fetching market data from CoinGecko...\n")
        
        # Get trending tokens from CoinGecko (free tier)
        trending_url = "https://api.coingecko.com/api/v3/coins/markets"
        params = {
            'vs_currency': 'usd',
            'category': 'solana-ecosystem',
            'order': 'volume_desc',
            'per_page': 100,
            'sparkline': False
        }
        
        market_response = requests.get(trending_url, params=params, timeout=20)
        market_response.raise_for_status()
        market_data = market_response.json()
        
        print(f"✅ Retrieved market data for {len(market_data)} tokens\n")
        
        # Combine data
        tokens_with_data = []
        for token in market_data:
            if token.get('market_cap') and token.get('total_volume'):
                tokens_with_data.append({
                    'symbol': token.get('symbol', 'UNKNOWN').upper(),
                    'name': token.get('name', 'Unknown'),
                    'address': token.get('id'),  # CoinGecko ID (we'll map to contract later)
                    'market_cap': token.get('market_cap', 0),
                    'liquidity': token.get('total_volume', 0) * 0.3,  # Estimate
                    'volume_24h': token.get('total_volume', 0),
                    'price_change_24h': token.get('price_change_percentage_24h', 0),
                    'url': f"https://www.coingecko.com/en/coins/{token.get('id')}"
                })
        
        return tokens_with_data
        
    except Exception as e:
        print(f"❌ API error: {e}\n")
        return fetch_manual_backup()

def fetch_manual_backup():
    """
    Manual backup list of known active Solana memes
    Used if all APIs fail
    """
    print("Using backup: Manual token list for Solana memes\n")
    
    backup_tokens = [
        {
            'symbol': 'BONK',
            'name': 'Bonk',
            'address': 'DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263',
            'market_cap': 890000000,
            'liquidity': 50000000,
            'volume_24h': 120000000,
            'price_change_24h': 5.2,
            'url': 'https://dexscreener.com/solana/bonk'
        },
        {
            'symbol': 'WIF',
            'name': 'dogwifhat',
            'address': 'EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm',
            'market_cap': 1500000000,
            'liquidity': 80000000,
            'volume_24h': 200000000,
            'price_change_24h': 3.1,
            'url': 'https://dexscreener.com/solana/wif'
        },
        {
            'symbol': 'MYRO',
            'name': 'Myro',
            'address': 'HhJpBhRRn4g56VsyLuT8DL5Bv31HkXqsrahTTUCZeZg4',
            'market_cap': 180000000,
            'liquidity': 12000000,
            'volume_24h': 35000000,
            'price_change_24h': -2.3,
            'url': 'https://dexscreener.com/solana/myro'
        },
        {
            'symbol': 'POPCAT',
            'name': 'Popcat',
            'address': '7GCihgDB8fe6KNjn2MYtkzZcRjQy3t9GHdC8uHYmW2hr',
            'market_cap': 450000000,
            'liquidity': 25000000,
            'volume_24h': 75000000,
            'price_change_24h': 8.7,
            'url': 'https://dexscreener.com/solana/popcat'
        },
        {
            'symbol': 'SILLY',
            'name': 'Silly Dragon',
            'address': '7EYnhQoR9YM3N7UoaKRoA44Uy8JeaZV3qyouov87awMs',
            'market_cap': 95000000,
            'liquidity': 6000000,
            'volume_24h': 18000000,
            'price_change_24h': 12.4,
            'url': 'https://dexscreener.com/solana/silly'
        }
    ]
    
    return backup_tokens

def filter_tokens(tokens):
    """
    Apply filters optimized for discovery
    """
    candidates = []
    
    for token in tokens:
        try:
            mc = float(token.get('market_cap', 0))
            liquidity = float(token.get('liquidity', 0))
            volume_24h = float(token.get('volume_24h', 0))
            price_change_24h = float(token.get('price_change_24h', 0))
            
            # FILTERS
            if mc == 0 or mc > 10_000_000:  # <$10M
                continue
            if liquidity < 20_000:  # Min $20k liquidity
                continue
            if volume_24h == 0:
                continue
            
            volume_ratio = volume_24h / mc if mc > 0 else 0
            if volume_ratio < 0.15:  # Further relaxed
                continue
            
            # Score calculation
            score = (
                (max(price_change_24h, 0) / 100) * 30 +
                min(volume_ratio * 40, 40) +
                min((liquidity / mc) * 30, 30)
            )
            
            candidates.append({
                'token_address': token.get('address', 'N/A'),
                'symbol': token.get('symbol', 'UNKNOWN'),
                'name': token.get('name', 'Unknown'),
                'market_cap': mc,
                'liquidity': liquidity,
                'volume_24h': volume_24h,
                'price_change_24h': price_change_24h,
                'volume_ratio': volume_ratio,
                'score': score,
                'url': token.get('url', 'N/A')
            })
        except (ValueError, TypeError, KeyError):
            continue
    
    candidates.sort(key=lambda x: x['score'], reverse=True)
    return candidates[:15]

def save_results(candidates):
    """
    Save and display results
    """
    timestamp = datetime.now().strftime('%Y%m%d_%H%M')
    filename = f"token_candidates_{timestamp}.csv"
    
    if candidates:
        with open(filename, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=candidates[0].keys())
            writer.writeheader()
            writer.writerows(candidates)
    
    print("\n" + "="*80)
    print(f"TOKEN DISCOVERY - {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("="*80 + "\n")
    
    if not candidates:
        print("⚠️  No tokens found matching filters.\n")
        print("Manual action required:")
        print("  1. Visit https://dexscreener.com/solana")
        print("  2. Sort by '24h Volume'")
        print("  3. Filter: Market Cap <$10M, Liquidity >$20K")
        print("  4. Copy 5-10 token addresses manually")
        print("  5. Proceed to Phase 2 audit with those addresses\n")
        return
    
    for i, token in enumerate(candidates, 1):
        print(f"{i}. ${token['symbol']} - {token['name']}")
        print(f"   Address: {token['token_address']}")
        print(f"   Market Cap: ${token['market_cap']:,.0f}")
        print(f"   Liquidity: ${token['liquidity']:,.0f}")
        print(f"   24h Volume: ${token['volume_24h']:,.0f}")
        print(f"   Volume/MC: {token['volume_ratio']:.2f}")
        print(f"   24h Change: {token['price_change_24h']:+.1f}%")
        print(f"   Score: {token['score']:.2f}")
        print(f"   Chart: {token['url']}\n")
    
    print(f"✅ Saved to: {filename}")
    print(f"📋 {len(candidates)} candidates ready for audit\n")

def main():
    print("🔍 INSIDER PROTOCOL - Token Discovery")
    print("="*80)
    print("Scanning Solana ecosystem for meme tokens <$10M...\n")
    
    tokens = fetch_jupiter_tokens()
    
    if not tokens:
        print("❌ All APIs failed. Using manual mode.\n")
        print("To proceed:")
        print("  1. Go to https://dexscreener.com/solana")
        print("  2. Find 3-5 tokens <$10M market cap")
        print("  3. Copy their contract addresses")
        print("  4. We'll build the audit tool in Phase 2\n")
        return
    
    print(f"📊 Filtering {len(tokens)} tokens...\n")
    candidates = filter_tokens(tokens)
    save_results(candidates)
    
    if candidates:
        print("🎯 Next: Pick top 3-5 tokens and copy their addresses")
        print("We'll use these for Phase 2 (audit engine)\n")

if __name__ == "__main__":
    main()
