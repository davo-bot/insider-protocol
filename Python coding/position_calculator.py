#!/usr/bin/env python3
"""
Position Size Calculator
Shows safe position sizes and hypothetical scenarios
"""

def calculate_position_sizes(liquidity_usd, current_mc=0):
    """
    Calculate safe position sizes for different slippage tolerances
    
    Args:
        liquidity_usd: Current liquidity pool in USD
        current_mc: Current market cap (optional, for context)
    
    Returns:
        Dictionary with position size recommendations
    """
    
    # Slippage rule of thumb: Your position % of pool ≈ slippage %
    # 1% of pool = ~1% slippage
    # 5% of pool = ~5% slippage (max acceptable for most)
    
    slippage_levels = {
        'minimal': 0.5,    # 0.5% slippage - very safe
        'low': 1.0,        # 1% slippage - safe
        'moderate': 3.0,   # 3% slippage - acceptable
        'high': 5.0,       # 5% slippage - max recommended
        'extreme': 10.0    # 10% slippage - risky, hard to exit
    }
    
    USD_TO_GBP = 0.79
    
    results = {}
    
    for level, slippage_pct in slippage_levels.items():
        position_usd = liquidity_usd * (slippage_pct / 100)
        position_gbp = position_usd * USD_TO_GBP
        
        results[level] = {
            'slippage_pct': slippage_pct,
            'max_position_usd': position_usd,
            'max_position_gbp': position_gbp,
            'pct_of_pool': slippage_pct
        }
    
    return results

def show_position_recommendations(liquidity_usd, current_mc=0):
    """
    Display position size recommendations in audit output
    """
    
    print("\n" + "="*80)
    print("POSITION SIZING")
    print("="*80)
    
    sizes = calculate_position_sizes(liquidity_usd, current_mc)
    
    print(f"\nCurrent Liquidity: ${liquidity_usd:,.0f}")
    if current_mc > 0:
        lp_ratio = (liquidity_usd / current_mc) * 100
        print(f"LP/MC Ratio: {lp_ratio:.1f}%")
    
    print("\nSafe Position Sizes:")
    print(f"{'Level':<12} | {'Slippage':<10} | {'Max GBP':<12} | {'Max USD':<12}")
    print("-" * 80)
    
    for level, data in sizes.items():
        print(f"{level.upper():<12} | {data['slippage_pct']:.1f}%{'':<6} | £{data['max_position_gbp']:<10.0f} | ${data['max_position_usd']:<10.0f}")
    
    print("\n💡 Recommendation:")
    if liquidity_usd < 10000:
        print("   ⚠️  Very thin liquidity - stick to £5-10 positions")
        print("   💡 Even £50 could move the market significantly")
    elif liquidity_usd < 50000:
        print("   ✓ Decent liquidity - £5-50 positions are safe")
        print("   ⚠️  £100+ positions will have noticeable slippage")
    elif liquidity_usd < 100000:
        print("   ✓ Good liquidity - £5-100 positions are safe")
        print("   💡 Can scale to £200-300 with moderate slippage")
    else:
        print("   ✓ Deep liquidity - £5-500 positions are safe")
        print("   💡 Can deploy larger capital with confidence")

def show_hypothetical_scenarios(liquidity_usd, current_mc):
    """
    Show "what if" scenarios for different position sizes
    """
    
    print("\n" + "="*80)
    print("WHAT-IF SCENARIOS")
    print("="*80)
    
    scenarios = [
        {'name': 'Current (£5)', 'position_gbp': 5},
        {'name': 'Small (£50)', 'position_gbp': 50},
        {'name': 'Medium (£100)', 'position_gbp': 100},
        {'name': 'Large (£500)', 'position_gbp': 500}
    ]
    
    USD_TO_GBP = 0.79
    
    print(f"\nAssuming token pumps 5x from ${current_mc:,.0f} → ${current_mc*5:,.0f}")
    print(f"Current LP: ${liquidity_usd:,.0f}\n")
    
    print(f"{'Scenario':<20} | {'Entry Slippage':<15} | {'Exit Slippage':<15} | {'Net Gain':<12}")
    print("-" * 80)
    
    for scenario in scenarios:
        position_gbp = scenario['position_gbp']
        position_usd = position_gbp / USD_TO_GBP
        
        # Entry slippage (buy at current LP)
        entry_slippage = (position_usd / liquidity_usd) * 100
        
        # Exit slippage (sell at 5x higher LP, assuming LP grows with MC)
        # Conservative: assume LP only 2x when MC 5x
        exit_lp = liquidity_usd * 2
        exit_position_usd = position_usd * 5  # 5x gain
        exit_slippage = (exit_position_usd / exit_lp) * 100
        
        # Net outcome
        if entry_slippage < 1 and exit_slippage < 5:
            outcome = f"£{position_gbp * 5:.0f} ✓"
        elif entry_slippage < 5 and exit_slippage < 10:
            # Moderate slippage eats ~20% of gains
            actual_gain = position_gbp * 5 * 0.8
            outcome = f"£{actual_gain:.0f} (~4x) ⚠️"
        else:
            # High slippage eats ~40% of gains
            actual_gain = position_gbp * 5 * 0.6
            outcome = f"£{actual_gain:.0f} (~3x) 🔴"
        
        print(f"{scenario['name']:<20} | {entry_slippage:>6.2f}%{'':<8} | {exit_slippage:>6.2f}%{'':<8} | {outcome:<12}")
    
    print("\n💡 Key Insight:")
    if liquidity_usd < 20000:
        print("   With thin LP, even a 5x pump makes it hard to exit large positions")
        print("   Stick to £5-20 to ensure you can actually take profits")
    else:
        print("   Sufficient LP to deploy £50-100 and still exit cleanly")

def add_to_audit_output(liquidity_usd, current_mc):
    """
    Call this from audit_v2.py to add position sizing section
    """
    show_position_recommendations(liquidity_usd, current_mc)
    show_hypothetical_scenarios(liquidity_usd, current_mc)

if __name__ == "__main__":
    # Example: Token with $8k LP and $50k MC
    print("Example: $wee token")
    add_to_audit_output(liquidity_usd=8000, current_mc=50000)
    
    print("\n\n" + "="*80)
    print("\nExample: Larger token with $250k LP and $2M MC")
    add_to_audit_output(liquidity_usd=250000, current_mc=2000000)
