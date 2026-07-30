#!/usr/bin/env python3
"""
Insider Protocol - Audit v2.6 (Format Aligned)
Matches user-requested ASCII layout and section ordering.
"""

import requests
from datetime import datetime, timezone
import sys

import os
from dotenv import load_dotenv
load_dotenv()

RPC_URL = f"https://mainnet.helius-rpc.com/?api-key={os.getenv('HELIUS_API_KEY')}"
RUGCHECK_TOKEN = os.getenv('RUGCHECK_TOKEN')

# Import audit history tracker  
try:
    from audit_history import log_audit, show_comparison
    HISTORY_ENABLED = True
except ImportError:
    HISTORY_ENABLED = False

# Import trades log tracker
try:
    from trades_log import get_active_position, calculate_current_pnl
    TRADES_ENABLED = True
except ImportError:
    TRADES_ENABLED = False

# Import concentration monitor (Priority 2)
try:
    from concentration_monitor import analyze_concentration_trend, should_override_to_avoid
    CONCENTRATION_ENABLED = True
except ImportError:
    CONCENTRATION_ENABLED = False

def print_header(title):
    print("="*80)
    print(title.center(80))
    print("="*80)

def get_dexscreener_data(token_address):
    url = f"https://api.dexscreener.com/latest/dex/tokens/{token_address}"
    try:
        response = requests.get(url, timeout=15)
        response.raise_for_status()
        data = response.json()
        pairs = data.get('pairs', [])
        if not pairs: return None
        pair = max(pairs, key=lambda x: float(x.get('liquidity', {}).get('usd', 0) or 0))
        return {
            'symbol': pair.get('baseToken', {}).get('symbol', 'UNKNOWN'),
            'name': pair.get('baseToken', {}).get('name', 'Unknown'),
            'mc': float(pair.get('fdv', 0) or pair.get('marketCap', 0) or 0),
            'liquidity': float(pair.get('liquidity', {}).get('usd', 0) or 0),
            'volume_24h': float(pair.get('volume', {}).get('h24', 0) or 0),
            'volume_1h': float(pair.get('volume', {}).get('h1', 0) or 0),
            'buys_24h': int(pair.get('txns', {}).get('h24', {}).get('buys', 0) or 0),
            'sells_24h': int(pair.get('txns', {}).get('h24', {}).get('sells', 0) or 0),
            'buys_1h': int(pair.get('txns', {}).get('h1', {}).get('buys', 0) or 0),
            'sells_1h': int(pair.get('txns', {}).get('h1', {}).get('sells', 0) or 0),
            'price_change_1h': float(pair.get('priceChange', {}).get('h1', 0) or 0),
            'price_change_6h': float(pair.get('priceChange', {}).get('h6', 0) or 0),
            'price_change_24h': float(pair.get('priceChange', {}).get('h24', 0) or 0),
            'created_at': pair.get('pairCreatedAt'),
            'url': pair.get('url', 'N/A')
        }
    except Exception as e:
        print(f"Error: {e}")
        return None

def detect_insider_sell_pattern(dex_data):
    buys_24h = dex_data['buys_24h']
    sells_24h = dex_data['sells_24h']
    sells_1h = dex_data['sells_1h']
    buys_1h = dex_data['buys_1h']
    vol_24h = dex_data['volume_24h']
    vol_1h = dex_data['volume_1h']
    warnings = []
    risk_score = 0.0
    
    if sells_24h > 0 and buys_24h > 0:
        if sells_1h > (sells_24h / 24) * 2:
            warnings.append("Sell rate doubled in last hour")
            risk_score += 0.3
    if buys_24h > 0:
        if buys_1h < (buys_24h / 24) * 0.5:
            warnings.append("Buy activity dropped 50%+ in last hour")
            risk_score += 0.2
    if buys_24h > 0 and sells_24h > 0 and vol_24h > 0:
        avg_buy = (vol_24h * (buys_24h/(buys_24h+sells_24h)))/buys_24h
        avg_sell = (vol_24h * (sells_24h/(buys_24h+sells_24h)))/sells_24h
        if avg_sell > avg_buy * 3:
            warnings.append("Avg sell 3x larger than avg buy")
            risk_score += 0.4
    if dex_data['price_change_1h'] < -10 and vol_1h > (vol_24h/24)*2:
        warnings.append("Price dumping on high volume (coordinated exit)")
        risk_score += 0.3
    return min(risk_score, 1.0), warnings

def check_volume_liquidity_manipulation(volume_24h, liquidity, mc):
    warnings = []
    risk_score = 0.0
    if liquidity == 0: return 1.0, ["No liquidity data"]
    vol_liq = volume_24h / liquidity
    vol_mc = volume_24h / mc if mc > 0 else 0
    
    if vol_liq > 20:
        warnings.append(f"Vol/Liq {vol_liq:.1f}x - EXTREME manipulation risk")
        risk_score = 1.0
    elif vol_liq > 10:
        warnings.append(f"Vol/Liq {vol_liq:.1f}x - HIGH manipulation risk")
        risk_score = 0.7
    elif vol_liq > 5:
        warnings.append(f"Vol/Liq {vol_liq:.1f}x - MODERATE manipulation risk")
        risk_score = 0.4
    else:
        warnings.append(f"Vol/Liq {vol_liq:.1f}x - Healthy ratio")
        
    if vol_mc > 5:
        warnings.append(f"Vol/MC {vol_mc:.1f}x - Unsustainable volume")
    else:
        warnings.append(f"Vol/MC {vol_mc:.1f}x - Normal volume")
        
    return risk_score, warnings

def calculate_position_sizes(liquidity_usd):
    slippage = {'MINIMAL': 0.5, 'LOW': 1.0, 'MODERATE': 3.0, 'HIGH': 5.0}
    USD_TO_GBP = 0.79
    results = {}
    for level, pct in slippage.items():
        pos_usd = liquidity_usd * (pct / 100)
        results[level] = {'slippage_pct': pct, 'max_position_gbp': pos_usd * USD_TO_GBP}
    return results

def show_position_analysis(liquidity_usd, current_mc):
    print_header("POSITION SIZING")
    print()  # Add blank line for spacing
    
    print(f"\nCurrent Liquidity: ${liquidity_usd:,.0f}")
    if current_mc > 0:
        print(f"LP/MC Ratio: {(liquidity_usd/current_mc)*100:.1f}%")
    
    print("\nSafe Position Sizes:")
    print(f"{'Level':<13}| {'Slippage':<11}| {'Max GBP':<13}")
    print("-" * 50)
    
    sizes = calculate_position_sizes(liquidity_usd)
    for level, data in sizes.items():
        print(f"{level:<13}| {data['slippage_pct']:>4.1f}%      | £{data['max_position_gbp']:<11.0f}")
    
    print("\n💡 Recommendation:")
    if liquidity_usd < 10000:
        print("   ⚠️  Very thin liquidity - stick to £5-10 positions")
        print("   💡 Even £50 could move the market significantly")
    elif liquidity_usd < 50000:
        print("   ✓ Decent liquidity - £5-50 positions are safe")
    else:
        print("   ✓ Good liquidity - £5-100 positions are safe")
    
    print()  # Add blank line before what-if scenarios
    show_what_if_scenarios(liquidity_usd, current_mc)

def show_what_if_scenarios(liquidity_usd, current_mc):
    print_header("WHAT-IF SCENARIOS (If token pumps 5x)")
    print()  # Add blank line for spacing
    
    scenarios = [
        {'name': 'Current (£5)', 'position_gbp': 5},
        {'name': 'Small (£50)', 'position_gbp': 50},
        {'name': 'Medium (£100)', 'position_gbp': 100},
        {'name': 'Large (£500)', 'position_gbp': 500}
    ]
    USD_TO_GBP = 0.79
    
    print(f"\nAssuming: ${current_mc:,.0f} → ${current_mc*5:,.0f} (5x)")
    print(f"Current LP: ${liquidity_usd:,.0f}\n")
    
    print(f"{'Scenario':<21}| {'Entry Slip':<13}| {'Exit Slip':<13}| {'Net Gain':<16}")
    print("-" * 70)
    
    for sc in scenarios:
        pos_usd = sc['position_gbp'] / USD_TO_GBP
        entry_slip = (pos_usd / liquidity_usd) * 100
        # Exit assumption: LP doubles when MC 5x
        exit_slip = ((pos_usd * 5) / (liquidity_usd * 2)) * 100
        
        if entry_slip < 1 and exit_slip < 5:
            gain_str = f"£{sc['position_gbp']*5:.0f} (5x) ✓"
        elif entry_slip < 5 and exit_slip < 10:
            gain_str = f"£{sc['position_gbp']*5*0.8:.0f} (~4x) ⚠️"
        else:
            gain_str = f"£{sc['position_gbp']*5*0.6:.0f} (~3x) 🔴"
            
        print(f"{sc['name']:<21}| {entry_slip:>5.2f}%      | {exit_slip:>5.2f}%      | {gain_str:<16}")
    
    print("\n💡 Key Insight:")
    if liquidity_usd < 20000:
        print("   With thin LP, even a 5x pump makes it hard to exit large positions")
        print("   Stick to £5-20 to ensure you can actually take profits")

def compute_metrics(dex_data):
    buys = dex_data['buys_24h']
    sells = dex_data['sells_24h']
    total = buys + sells
    ac = ((buys - sells) / total + 1) / 2 if total > 0 else 0.5
    lp = dex_data['liquidity']
    mc = dex_data['mc']
    lmi = min((lp / mc) / 0.5, 1.0) if mc > 0 else 0.5
    hvr = min((buys / sells) / 3, 1.0) if sells > 0 else 1.0
    if mc == 0: sri = 0.5
    else:
        vol_mc = dex_data['volume_24h'] / mc
        p_chg = abs(dex_data['price_change_24h'])
        sri = 0.8 if (vol_mc > 1.0 and p_chg < 20) else 0.4 if vol_mc > 1.0 else 0.6
    return ac, lmi, hvr, sri

def analyze_pump_cycles(dex_data):
    p1h = dex_data['price_change_1h']
    p24h = dex_data['price_change_24h']
    signals = []
    score = 1.0
    if abs(p1h) > 30 and abs(p24h) < abs(p1h)*0.5:
        signals.append("Multiple pump cycles")
        score -= 0.3
    if abs(p1h) > 40:
        signals.append("Extreme volatility")
        score -= 0.3
    if p1h > 20 and p24h < -20:
        signals.append("Recovery pump trap")
        score -= 0.4
    return max(0.0, min(1.0, score)), signals

def check_rugcheck(token_address):
    print_header("RUGCHECK VERIFICATION")
    print()  # Add blank line for spacing
    
    url = f"https://api.rugcheck.xyz/v1/tokens/{token_address}/report"
    headers = {"Authorization": f"Bearer {RUGCHECK_TOKEN}"}
    safety_data = {'critical_count': 0, 'holder_concentration': 0, 'mint_ok': True, 'freeze_ok': True}
    
    print("📊 Risk Analysis\n")
    try:
        r = requests.get(url, headers=headers, timeout=15)
        if r.status_code != 200: 
            print("  ⚠️ Could not connect to RugCheck")
            return safety_data
            
        data = r.json()
        risks = data.get('risks', [])
        
        # Check Mint/Freeze
        mint_danger = any('mint' in r.get('name', '').lower() and r.get('level') == 'danger' for r in risks)
        freeze_danger = any('freeze' in r.get('name', '').lower() and r.get('level') == 'danger' for r in risks)
        
        print(f"  {'✓' if not mint_danger else '🚨'} Mint: {'Renounced' if not mint_danger else 'ACTIVE'}")
        print(f"     └─ {'Dev cannot create new tokens (good)' if not mint_danger else 'Dev can mint tokens (RUG RISK)'}")
        
        print(f"  {'✓' if not freeze_danger else '🚨'} Freeze: {'Disabled' if not freeze_danger else 'ACTIVE'}")
        print(f"     └─ {'Tokens cannot be frozen (good)' if not freeze_danger else 'Dev can freeze tokens (RUG RISK)'}")
        
        dangers = [r for r in risks if r.get('level') == 'danger']
        if dangers:
            print("\n  🚨 CRITICAL RISKS:")
            for d in dangers:
                print(f"    • {d.get('name')}")
                
        markets = data.get('markets', [])
        lp_providers = len(set(m.get('lp', {}).get('provider') for m in markets if m.get('lp')))
        if lp_providers == 1:
            print("\n  ⚠️ ADDITIONAL WARNING:")
            print("    • Only 1 LP provider detected")
            print("      └─ Centralization risk: single provider can remove liquidity")
            
        holders = data.get('topHolders', [])
        top_10 = sum(h.get('pct', 0) for h in holders[:10])
        print(f"\n  👥 Top 10 Holders: {top_10:.1f}%")
        if top_10 > 50:
            print("     🚨 High concentration - top holders can crash price")
        elif top_10 > 30:
            print("     ⚠️ Moderate concentration - watch for dumps")
            
        if dangers:
            print("\n  ✗ CRITICAL issues found - HIGH RUG RISK")
        elif len(risks) > 2:
            print("\n  ⚠️ Multiple concerns - PROCEED WITH CAUTION")
        else:
            print("\n  ✅ Token appears safe")
            
        print(f"\n  🔗 https://rugcheck.xyz/tokens/{token_address}")
        
        safety_data['critical_count'] = len(dangers)
        safety_data['holder_concentration'] = top_10
        return safety_data
    except Exception as e:
        print(f"  Error: {e}")
        return safety_data

def compute_ici(ac, lmi, hvr, ivsd, sri):
    # Standard weighting
    return ac*20 + lmi*15 + hvr*15 + ivsd*20 + 22 + sri*8

def interpret_ici(ici, safety_flags):
    crit = safety_flags.get('critical_count', 0)
    conc = safety_flags.get('holder_concentration', 0)
    
    # Priority 2: Concentration override (check FIRST)
    if safety_flags.get('concentration_override', False):
        reason = safety_flags.get('concentration_reason', 'Concentration spike detected')
        return "🔴 AVOID", "RUG RISK", f"{reason} (Override: ICI was {ici:.0f})"
    
    # Existing overrides
    if conc > 80:
        return "🔴 AVOID", "RUG RISK", f"Insider control: {conc:.0f}% in top 10 (Override: ICI was {ici:.0f})"
    if crit >= 3:
        return "🔴 AVOID", "MULTIPLE RISKS", f"{crit} critical issues (Override: ICI was {ici:.0f})"
        
    if ici >= 80: return "🔥 INCUBATION", "BUY", "High probability pre-pump"
    elif ici >= 60: return "🟡 WATCH", "MONITOR", "Building momentum"
    elif ici >= 40: return "🟠 NEUTRAL", "SKIP", "No edge detected"
    else: return "🔴 AVOID", "DANGER", "Likely dumping"

def audit_token(token_address):
    print_header("🔍  AUDIT")

    print(f"\n{'Token: ' + token_address}".center(80))
    print(f"{'Time: ' + datetime.now().strftime('%Y-%m-%d %H:%M:%S')}".center(80))
    print()
    
    # PHASE 1
    print_header("PHASE 1: MARKET DATA")
    print()  # Add blank line for spacing
    dex_data = get_dexscreener_data(token_address)
    if not dex_data: return
    
    age = None
    if dex_data['created_at']:
        age = (datetime.now(timezone.utc) - datetime.fromtimestamp(dex_data['created_at']/1000, timezone.utc)).total_seconds()/3600
    
    print(f"\n  ✓ ${dex_data['symbol']} - {dex_data['name']}")
    print(f"  ✓ MC: ${dex_data['mc']:,.0f} | LP: ${dex_data['liquidity']:,.0f}")
    print(f"  ✓ Vol: ${dex_data['volume_24h']:,.0f}")
    print(f"  ✓ Txns: {dex_data['buys_24h']}B / {dex_data['sells_24h']}S")
    if age: print(f"  ✓ Age: {age:.1f}h")
    print()

    # PHASE 2
    print_header("PHASE 2: MOMENTUM")
    print()  # Add blank line for spacing
    ac, lmi, hvr, sri = compute_metrics(dex_data)
    ivsd, signals = analyze_pump_cycles(dex_data)
    
    print(f"\n  AC: {ac:.2f} | LMI: {lmi:.2f} | HVR: {hvr:.2f}")
    print(f"  IVSD: {ivsd:.2f} | S_ri: {sri:.2f}")
    if signals:
        print(f"\n  🚨 IVSD Alerts: {', '.join(signals)}")
    print()
    
    # PHASE 3
    print_header("PHASE 3: RISK ANALYSIS")
    
    insider_risk, insider_warns = detect_insider_sell_pattern(dex_data)
    print("\n📉 Insider Sell Pattern Detection:")
    if insider_risk > 0.6: print(f"  🚨 HIGH RISK ({insider_risk:.2f})")
    elif insider_risk > 0.3: print(f"  ⚠️  MODERATE RISK ({insider_risk:.2f})")
    else: print(f"  ✓ LOW RISK ({insider_risk:.2f})")
    
    for w in insider_warns: print(f"    • {w}")
    
    vol_liq_risk, vol_liq_warns = check_volume_liquidity_manipulation(dex_data['volume_24h'], dex_data['liquidity'], dex_data['mc'])
    print("\n📊 Volume:Liquidity Analysis:")
    for w in vol_liq_warns:
        if "EXTREME" in w or "Unsustainable" in w: print(f"  🚨 {w}")
        elif "Healthy" in w or "Normal" in w: print(f"  ✓ {w}")
        else: print(f"  ⚠️  {w}")
    print()
    
    # RUGCHECK
    rugcheck_flags = check_rugcheck(token_address)
    print()
    
    # PRIORITY 2: CONCENTRATION MONITORING
    if CONCENTRATION_ENABLED:
        concentration_trend = analyze_concentration_trend(token_address)
        
        if 'error' not in concentration_trend and concentration_trend['trend'] != 'FIRST_AUDIT':
            print(f"📊 Concentration Trend:")
            print(f"   {concentration_trend['previous_top10']:.1f}% → {concentration_trend['current_top10']:.1f}% "
                  f"({concentration_trend['change_pct']:+.1f}% in {concentration_trend['time_delta_minutes']:.0f}min)")
            print(f"   Trend: {concentration_trend['trend']} | Risk: {concentration_trend['risk_level']}")
            
            # Check for concentration override
            should_override, override_reason = should_override_to_avoid(token_address)
            
            if should_override:
                print(f"\n🚨 CONCENTRATION OVERRIDE TRIGGERED")
                print(f"   {override_reason}")
                rugcheck_flags['concentration_override'] = True
                rugcheck_flags['concentration_reason'] = override_reason
            print()
    
    # ICI SCORE
    ici = compute_ici(ac, lmi, hvr, ivsd, sri)
    safety_flags = {'lp_ratio': dex_data['liquidity']/dex_data['mc'] if dex_data['mc']>0 else 0}
    safety_flags.update(rugcheck_flags)
    
    verdict, rec, detail = interpret_ici(ici, safety_flags)
    
    print_header("ICI SCORE")
    print()  # Add blank line for spacing
    print(f"\n🎯 {ici:.1f}/100 - {verdict}")
    print(f"   {rec}: {detail}\n")
    
    if "Override" in detail:
        print_header("⚠️ SAFETY OVERRIDE APPLIED")
        print()  # Add blank line for spacing
        raw_rec = "BUY" if ici >= 80 else "WATCH" if ici >= 60 else "SKIP"
        print(f"  Raw ICI suggested: {raw_rec}")
        print(f"  Override reason: {detail}")
        print(f"  Final verdict: {verdict} - {rec}")
        
    print(f"\n{'📊 ICI Breakdown:'.center(80)}")
    heading = f"Each metric contributes to final score of {ici:.1f}/100:"
    print(heading.center(80))
    print()
    print(f"  {'Metric':<8} {'Weight':<8} {'Score':<8} Description")
    print("  " + "─"*54)
    print(f"  {'AC':<8} {'×20':<8} {ac*20:<8.1f} Buying vs selling pressure")
    print(f"  {'LMI':<8} {'×15':<8} {lmi*15:<8.1f} Liquidity depth")
    print(f"  {'HVR':<8} {'×15':<8} {hvr*15:<8.1f} Holder retention")
    print(f"  {'IVSD':<8} {'×20':<8} {ivsd*20:<8.1f} Pump/dump detection")
    print(f"  {'Sybil':<8} {'×22':<8} {'22.0':<8} Assumes no clustering")
    print(f"  {'S_ri':<8} {'×8':<8} {sri*8:<8.1f} Sell pattern")
    print()

    # TIMING
    print_header("TIMING")
    print()  # Add blank line for spacing
    timing_issues = []
    if age and age < 0.5:
        print("  ⚠️ <30min old")
        print("     └─ First 30min is bot warfare")
        timing_issues.append("Too fresh")
    elif age and age < 4:
        print("  ✓ Fresh (optimal)")
        print("     └─ In the 0.5-4h sweet spot for incubation detection")
    
    if dex_data['price_change_24h'] > 30:
        print("  🚨 Already pumping >30%")
        print("     └─ Likely late entry")
        timing_issues.append("Already pumping")
    elif dex_data['price_change_24h'] < -30:
        print("  🚨 Dumping >30%")
        print("     └─ Active sell-off in progress - avoid")
        timing_issues.append("Dumping")
        
    if dex_data['liquidity'] > 0 and dex_data['volume_24h'] > dex_data['liquidity'] * 10:
        print("  ⚠️ Volume 10x higher than liquidity")
        print("     └─ High slippage risk - may be hard to exit at displayed prices")
        timing_issues.append("High slippage risk")
    print()

    # POSITION SIZING
    show_position_analysis(dex_data['liquidity'], dex_data['mc'])
    print()
    
    # FINAL RECOMMENDATION
    print_header("FINAL RECOMMENDATION")
    print()  # Add blank line for spacing
    print(f"\n  {verdict} - {rec}")
    print(f"  {detail}")
    
    print("\n  Reasons to skip:")
    if ici < 80: print(f"    ✗ ICI {ici:.1f} below 80 threshold")
    if "Dumping" in timing_issues: print("    ✗ Currently dumping >30%")
    if insider_risk > 0.3: print(f"    ✗ Moderate insider sell risk ({insider_risk:.2f})")
    if vol_liq_risk > 0.7: print("    ✗ Volume:Liquidity ratio indicates manipulation")
    if "Override" in detail: print(f"    ✗ Safety override triggered: {detail}")
    if rugcheck_flags['critical_count'] > 0: print(f"    ✗ {rugcheck_flags['critical_count']} critical RugCheck issues")
    
    if ivsd > 0.6:
        print("\n  Positive factors (but not enough):")
        print(f"    • IVSD {ivsd:.2f} - clean price action")
    print()

    # CHECKLIST
    print_header("CHECKLIST")
    print()  # Add blank line for spacing
    print(f"\n□ Chart: {dex_data['url']}")
    print(f"□ RugCheck: https://rugcheck.xyz/tokens/{token_address}")
    print(f"□ Solscan: https://solscan.io/token/{token_address}")
    print()

    # Log to history
    if HISTORY_ENABLED:
        audit_data = {
            'symbol': dex_data['symbol'], 'name': dex_data['name'],
            'age_hours': age if age else 0, 'market_cap': dex_data['mc'],
            'liquidity': dex_data['liquidity'], 'lp_mc_ratio': safety_flags['lp_ratio'],
            'volume_24h': dex_data['volume_24h'], 'price_change_24h': dex_data['price_change_24h'],
            'txns_buys': dex_data['buys_24h'], 'txns_sells': dex_data['sells_24h'],
            'ac': ac, 'lmi': lmi, 'hvr': hvr, 'ivsd': ivsd, 'sri': sri,
            'ici_score': ici, 'verdict': verdict, 'recommendation': rec,
            'holder_count': 0, 'top10_holders_pct': rugcheck_flags.get('holder_concentration', 0),
            'mint_ok': rugcheck_flags.get('mint_ok', False),
            'freeze_ok': rugcheck_flags.get('freeze_ok', False),
            'chart_url': dex_data['url']
        }
        log_audit(token_address, audit_data)

def main():
    if len(sys.argv) < 2:
        print("Usage: insider-audit <TOKEN_ADDRESS>")
        return
    audit_token(sys.argv[1])

if __name__ == "__main__":
    main()
