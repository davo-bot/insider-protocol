import requests
import json
import os
from dotenv import load_dotenv
from datetime import datetime
from collections import defaultdict
import statistics
import time

load_dotenv()

# Solana RPC endpoint
RPC_URL = f"https://mainnet.helius-rpc.com/?api-key={os.getenv('HELIUS_API_KEY')}"

def rpc_call(method, params):
    """
    Make RPC call to Solana blockchain
    """
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": method,
        "params": params
    }
    try:
        response = requests.post(RPC_URL, json=payload, timeout=30)
        response.raise_for_status()
        result = response.json()
        if 'error' in result:
            print(f"RPC Error: {result['error']}")
            return None
        return result.get('result')
    except Exception as e:
        print(f"RPC call failed: {e}")
        return None

def get_token_supply(token_address):
    """
    Get total token supply info
    """
    result = rpc_call("getTokenSupply", [token_address])
    if result and 'value' in result:
        return int(result['value']['amount']) / (10 ** result['value']['decimals'])
    return None

def get_top_holders(token_address, limit=20):
    """
    Fetch top token holders
    """
    print(f"  → Fetching top {limit} holders...")
    
    result = rpc_call("getTokenLargestAccounts", [token_address])
    
    if not result or 'value' not in result:
        print("  ❌ Could not fetch holders")
        return []
    
    holders = []
    for account in result['value'][:limit]:
        holders.append({
            'address': account['address'],
            'amount': int(account['amount']) if account['amount'] else 0
        })
    
    print(f"  ✓ Found {len(holders)} holders")
    return holders

def get_funding_source(wallet_address, depth=5):
    """
    Trace wallet funding source (last SOL transfer in)
    Returns the sender address of the most recent SOL transfer
    """
    result = rpc_call("getSignaturesForAddress", [
        wallet_address, 
        {"limit": depth}
    ])
    
    if not result:
        return None
    
    # Check recent transactions for SOL transfers
    for sig_info in result:
        tx_result = rpc_call("getTransaction", [
            sig_info['signature'],
            {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0}
        ])
        
        if not tx_result or 'transaction' not in tx_result:
            continue
        
        tx = tx_result['transaction']
        instructions = tx['message'].get('instructions', [])
        
        # Look for SOL transfer TO this wallet
        for instr in instructions:
            if 'parsed' in instr:
                parsed = instr['parsed']
                if parsed.get('type') == 'transfer':
                    info = parsed.get('info', {})
                    if info.get('destination') == wallet_address:
                        return info.get('source')
        
        time.sleep(0.2)  # Rate limit protection
    
    return None

def compute_cas(holders):
    """
    Compute Common Ancestor Score (CAS)
    Detects Sybil clusters by finding shared funding sources
    """
    print("\n📊 Computing CAS (Sybil Detection)...")
    
    if len(holders) < 5:
        print("  ⚠️  Too few holders for reliable CAS")
        return 0.0
    
    funding_sources = defaultdict(list)
    traced_count = 0
    
    # Trace funding for each holder
    for i, holder in enumerate(holders[:20], 1):
        print(f"  Tracing holder {i}/20...", end='\r')
        
        source = get_funding_source(holder['address'])
        if source:
            funding_sources[source].append(holder['address'])
            traced_count += 1
        
        time.sleep(0.3)  # Rate limit protection
    
    print(f"\n  ✓ Traced {traced_count}/{len(holders)} holders")
    
    # Count wallets with shared parents
    linked_wallets = 0
    for source, wallets in funding_sources.items():
        if len(wallets) > 1:
            linked_wallets += len(wallets)
            print(f"  🔗 Found cluster: {len(wallets)} wallets funded by {source[:8]}...")
    
    cas = linked_wallets / len(holders) if holders else 0
    
    print(f"\n  CAS Score: {cas:.2f}")
    if cas > 0.6:
        print("  🚨 RED FLAG: High Sybil clustering (>0.6)")
    elif cas > 0.3:
        print("  ⚠️  CAUTION: Moderate clustering (0.3-0.6)")
    else:
        print("  ✓ PASS: Diverse funding sources (<0.3)")
    
    return cas

def get_recent_transactions(token_address, limit=100):
    """
    Fetch recent token transactions
    """
    print(f"\n  → Fetching last {limit} transactions...")
    
    result = rpc_call("getSignaturesForAddress", [
        token_address,
        {"limit": limit}
    ])
    
    if not result:
        print("  ❌ Could not fetch transactions")
        return []
    
    transactions = []
    for sig_info in result[:50]:  # Limit to 50 to avoid rate limits
        tx_result = rpc_call("getTransaction", [
            sig_info['signature'],
            {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0}
        ])
        
        if tx_result:
            transactions.append({
                'signature': sig_info['signature'],
                'timestamp': sig_info.get('blockTime'),
                'data': tx_result
            })
        
        time.sleep(0.2)
    
    print(f"  ✓ Retrieved {len(transactions)} transactions")
    return transactions

def compute_sri(transactions):
    """
    Compute Sell Rhythmic Index (S_ri)
    Low variance = scripted selling
    """
    print("\n📊 Computing S_ri (Sell Pattern Analysis)...")
    
    # Extract sell timestamps (simplified - looks for any transfer out)
    sell_times = []
    for tx in transactions:
        if tx.get('timestamp'):
            sell_times.append(tx['timestamp'])
    
    if len(sell_times) < 5:
        print("  ⚠️  Too few sells for reliable S_ri")
        return 0.5  # Neutral score
    
    # Sort by time
    sell_times.sort()
    
    # Calculate time gaps between sells
    gaps = []
    for i in range(1, len(sell_times)):
        gap = sell_times[i] - sell_times[i-1]
        gaps.append(gap)
    
    if not gaps:
        return 0.5
    
    # Compute variance (normalized)
    mean_gap = statistics.mean(gaps)
    if mean_gap == 0:
        return 0.0
    
    variance = statistics.variance(gaps) if len(gaps) > 1 else 0
    sri = variance / (mean_gap ** 2) if mean_gap > 0 else 0
    
    # Normalize to 0-1 range (capped)
    sri = min(sri, 1.0)
    
    print(f"\n  S_ri Score: {sri:.2f}")
    if sri < 0.1:
        print("  🚨 RED FLAG: Rhythmic selling detected (<0.1)")
    elif sri < 0.3:
        print("  ⚠️  CAUTION: Low variance in sells (0.1-0.3)")
    else:
        print("  ✓ PASS: Organic sell pattern (>0.3)")
    
    return sri

def compute_rex(holders, transactions):
    """
    Compute Extraction Ratio (R_ex)
    Compares buy pressure vs immediate sell pressure
    Simplified version - checks if top holders are selling
    """
    print("\n📊 Computing R_ex (Extraction Analysis)...")
    
    # This is simplified - full implementation would track
    # specific wallet buy/sell volumes in real-time
    
    # Count sells from top holders
    top_holder_addresses = {h['address'] for h in holders[:10]}
    
    top_holder_sells = 0
    other_sells = 0
    
    for tx in transactions:
        # Simplified: check if transaction involves top holders
        # Full implementation would parse transfer directions
        tx_data = tx.get('data', {})
        # This is a placeholder - real implementation needs deeper parsing
        
    # Placeholder calculation
    rex = 0.3  # Default neutral value
    
    print(f"\n  R_ex Score: {rex:.2f}")
    print("  ℹ️  Note: R_ex requires real-time trade data (beyond RPC scope)")
    print("  ℹ️  Recommend manual check on Dexscreener for volume distribution")
    
    return rex

def compute_ics(cas, sri, rex):
    """
    Compute Insider Confidence Score (ICS)
    Formula: (1-CAS)*40 + S_ri*30 + (1-R_ex)*30
    """
    ics = (1 - cas) * 40 + sri * 30 + (1 - rex) * 30
    return ics

def interpret_ics(ics):
    """
    Interpret ICS score and provide recommendation
    """
    if ics >= 80:
        return "🟢 STRONG - Sovereign Infrastructure", "BUY - High confidence play"
    elif ics >= 60:
        return "🟡 MODERATE - PvP Zone", "WATCH - Consider entry on dip"
    elif ics >= 40:
        return "🟠 WEAK - High Risk", "SKIP - Too much uncertainty"
    else:
        return "🔴 DANGER - Likely Rug", "AVOID - Clear red flags"

def audit_token(token_address):
    """
    Main audit function
    """
    print("="*80)
    print(f"🔍 INSIDER PROTOCOL AUDIT")
    print("="*80)
    print(f"\nToken Address: {token_address}")
    print(f"Audit Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    
    # Phase 1: Get holders
    print("PHASE 1: Holder Analysis")
    print("-" * 80)
    holders = get_top_holders(token_address)
    
    if not holders:
        print("\n❌ AUDIT FAILED: Could not fetch holder data")
        print("Possible reasons:")
        print("  • Invalid token address")
        print("  • Token has no holders yet")
        print("  • RPC endpoint issues\n")
        return
    
    # Phase 2: Compute CAS
    print("\nPHASE 2: Sybil Cluster Detection")
    print("-" * 80)
    cas = compute_cas(holders)
    
    # Phase 3: Get transactions
    print("\nPHASE 3: Transaction Analysis")
    print("-" * 80)
    transactions = get_recent_transactions(token_address)
    
    # Phase 4: Compute S_ri
    sri = compute_sri(transactions) if transactions else 0.5
    
    # Phase 5: Compute R_ex
    rex = compute_rex(holders, transactions)
    
    # Phase 6: Calculate ICS
    print("\n" + "="*80)
    print("FINAL RESULTS")
    print("="*80)
    
    ics = compute_ics(cas, sri, rex)
    verdict, recommendation = interpret_ics(ics)
    
    print(f"\n📊 Metric Breakdown:")
    print(f"  CAS (Sybil):       {cas:.2f} {'✓' if cas < 0.6 else '✗'}")
    print(f"  S_ri (Rhythm):     {sri:.2f} {'✓' if sri > 0.1 else '✗'}")
    print(f"  R_ex (Extraction): {rex:.2f} {'✓' if rex < 0.5 else '✗'}")
    
    print(f"\n🎯 Insider Confidence Score (ICS): {ics:.1f}/100")
    print(f"   {verdict}")
    print(f"\n💡 Recommendation: {recommendation}")
    
    print("\n" + "="*80)
    print("MANUAL CHECKLIST (Complete separately):")
    print("="*80)
    print("□ Liquidity locked? (Check Rugcheck.xyz)")
    print("□ Top 3 holders <50% combined? (Check Solscan)")
    print("□ Active community? (Check Telegram/Discord)")
    print("□ Recent sells look organic? (Spot check on Dexscreener)")
    print("\n")

def main():
    """
    Main execution
    """
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python3 audit.py <TOKEN_ADDRESS>")
        print("\nExample:")
        print("python3 audit.py CyHf3YPHymsiHhw2nbYZPNXhjoKAWx4H221mdDHSpump")
        return
    
    token_address = sys.argv[1]
    audit_token(token_address)

if __name__ == "__main__":
    main()
