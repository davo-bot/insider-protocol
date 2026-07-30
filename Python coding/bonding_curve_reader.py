#!/usr/bin/env python3
"""
Bonding Curve Reader
Reads virtual reserves directly from Pump.fun bonding curve for accurate pricing
"""

import requests
import struct
import base64
import os
from dotenv import load_dotenv
from solders.pubkey import Pubkey

load_dotenv()

# Configuration
RPC_URL = f"https://mainnet.helius-rpc.com/?api-key={os.getenv('HELIUS_API_KEY')}"
PUMP_PROGRAM = Pubkey.from_string("6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P")

# Constants from Pump.fun
LAMPORTS_PER_SOL = 1_000_000_000

def derive_bonding_curve_pda(token_mint):
    """
    Derive the bonding curve PDA for a token
    
    Args:
        token_mint: Token mint address
    
    Returns:
        str: Bonding curve PDA address
    """
    try:
        mint_pubkey = Pubkey.from_string(token_mint)
        
        # Pump.fun seeds: ["bonding-curve", mint]
        seeds = [b"bonding-curve", bytes(mint_pubkey)]
        
        bonding_curve_pda, bump = Pubkey.find_program_address(
            seeds,
            PUMP_PROGRAM
        )
        
        return str(bonding_curve_pda)
        
    except Exception as e:
        print(f"Error deriving bonding curve PDA: {e}")
        return None

def get_account_data(address):
    """
    Fetch account data from RPC
    
    Args:
        address: Account address
    
    Returns:
        bytes: Account data or None
    """
    try:
        response = requests.post(
            RPC_URL,
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getAccountInfo",
                "params": [
                    address,
                    {
                        "encoding": "base64",
                        "commitment": "confirmed"
                    }
                ]
            },
            timeout=15
        ).json()
        
        if 'result' in response and response['result']['value']:
            data_b64 = response['result']['value']['data'][0]
            return base64.b64decode(data_b64)
        
        return None
        
    except Exception as e:
        print(f"Error fetching account data: {e}")
        return None

def parse_bonding_curve_data(account_data):
    """
    Parse bonding curve account data
    
    Pump.fun bonding curve structure (simplified):
    - Bytes 0-8: Discriminator
    - Bytes 8-16: Virtual SOL reserves (u64)
    - Bytes 16-24: Virtual token reserves (u64)
    - Bytes 24-32: Real SOL reserves (u64)
    - Bytes 32-40: Real token reserves (u64)
    - Additional fields follow...
    
    Args:
        account_data: Raw account bytes
    
    Returns:
        dict: Parsed bonding curve state
    """
    
    if not account_data or len(account_data) < 40:
        return None
    
    try:
        # Parse the data structure
        # Note: Actual Pump.fun structure may vary - this is a template
        
        discriminator = account_data[:8]
        
        # Virtual reserves (used for pricing)
        virtual_sol_reserves = struct.unpack('<Q', account_data[8:16])[0]
        virtual_token_reserves = struct.unpack('<Q', account_data[16:24])[0]
        
        # Real reserves (actual liquidity)
        real_sol_reserves = struct.unpack('<Q', account_data[24:32])[0]
        real_token_reserves = struct.unpack('<Q', account_data[32:40])[0]
        
        return {
            'virtual_sol_reserves': virtual_sol_reserves,
            'virtual_token_reserves': virtual_token_reserves,
            'real_sol_reserves': real_sol_reserves,
            'real_token_reserves': real_token_reserves
        }
        
    except Exception as e:
        print(f"Error parsing bonding curve data: {e}")
        return None

def calculate_price_from_reserves(virtual_sol, virtual_tokens, token_decimals=6):
    """
    Calculate token price from virtual reserves
    
    Price = (Virtual SOL / Virtual Tokens) * (10^token_decimals / LAMPORTS_PER_SOL)
    
    Args:
        virtual_sol: Virtual SOL reserves (lamports)
        virtual_tokens: Virtual token reserves (smallest unit)
        token_decimals: Token decimals (default 6)
    
    Returns:
        float: Price in SOL per token
    """
    
    if virtual_tokens == 0:
        return 0
    
    # Convert to human-readable units
    sol_amount = virtual_sol / LAMPORTS_PER_SOL
    token_amount = virtual_tokens / (10 ** token_decimals)
    
    # Price = SOL per token
    price_sol = sol_amount / token_amount
    
    return price_sol

def get_onchain_data(token_address):
    """
    Get on-chain data directly from bonding curve
    
    Args:
        token_address: Token mint address
    
    Returns:
        dict: {
            'bonding_curve': str,
            'virtual_sol': float,
            'virtual_tokens': float,
            'real_sol': float,
            'real_tokens': float,
            'price_sol': float,
            'market_cap_sol': float,
            'liquidity_sol': float,
            'lp_mc_ratio': float
        }
    """
    
    # Derive bonding curve PDA
    bonding_curve = derive_bonding_curve_pda(token_address)
    
    if not bonding_curve:
        return None
    
    # Fetch account data
    account_data = get_account_data(bonding_curve)
    
    if not account_data:
        return {
            'error': 'Bonding curve account not found',
            'bonding_curve': bonding_curve
        }
    
    # Parse data
    parsed = parse_bonding_curve_data(account_data)
    
    if not parsed:
        return {
            'error': 'Failed to parse bonding curve data',
            'bonding_curve': bonding_curve
        }
    
    # Calculate metrics
    price_sol = calculate_price_from_reserves(
        parsed['virtual_sol_reserves'],
        parsed['virtual_token_reserves']
    )
    
    # Convert to human-readable
    virtual_sol = parsed['virtual_sol_reserves'] / LAMPORTS_PER_SOL
    virtual_tokens = parsed['virtual_token_reserves'] / 1_000_000  # Assuming 6 decimals
    real_sol = parsed['real_sol_reserves'] / LAMPORTS_PER_SOL
    real_tokens = parsed['real_token_reserves'] / 1_000_000
    
    # Calculate market cap (total supply * price)
    # Pump.fun typically has 1 billion tokens
    total_supply = 1_000_000_000
    market_cap_sol = price_sol * total_supply
    
    # Liquidity = real SOL reserves
    liquidity_sol = real_sol
    
    # LP/MC ratio
    lp_mc_ratio = (liquidity_sol / market_cap_sol) if market_cap_sol > 0 else 0
    
    return {
        'bonding_curve': bonding_curve,
        'virtual_sol': virtual_sol,
        'virtual_tokens': virtual_tokens,
        'real_sol': real_sol,
        'real_tokens': real_tokens,
        'price_sol': price_sol,
        'market_cap_sol': market_cap_sol,
        'liquidity_sol': liquidity_sol,
        'lp_mc_ratio': lp_mc_ratio
    }

def compare_onchain_vs_api(token_address, api_mc, api_liq):
    """
    Compare on-chain data with API data
    
    Args:
        token_address: Token address
        api_mc: Market cap from API (USD)
        api_liq: Liquidity from API (USD)
    
    Returns:
        dict: Comparison results
    """
    
    onchain = get_onchain_data(token_address)
    
    if not onchain or 'error' in onchain:
        return {
            'error': onchain.get('error', 'Unknown error'),
            'recommendation': 'Use API data (on-chain unavailable)'
        }
    
    # Assume SOL price for comparison
    sol_price_usd = 100  # Placeholder - should fetch real price
    
    onchain_mc_usd = onchain['market_cap_sol'] * sol_price_usd
    onchain_liq_usd = onchain['liquidity_sol'] * sol_price_usd
    
    mc_diff_pct = ((onchain_mc_usd - api_mc) / api_mc * 100) if api_mc > 0 else 0
    liq_diff_pct = ((onchain_liq_usd - api_liq) / api_liq * 100) if api_liq > 0 else 0
    
    # Flag if discrepancy > 10%
    discrepancy = abs(mc_diff_pct) > 10 or abs(liq_diff_pct) > 10
    
    return {
        'onchain_mc_usd': onchain_mc_usd,
        'api_mc_usd': api_mc,
        'mc_diff_pct': mc_diff_pct,
        'onchain_liq_usd': onchain_liq_usd,
        'api_liq_usd': api_liq,
        'liq_diff_pct': liq_diff_pct,
        'significant_discrepancy': discrepancy,
        'recommendation': 'Use on-chain data (more accurate)' if discrepancy else 'API data is accurate',
        'onchain_lp_mc_ratio': onchain['lp_mc_ratio']
    }

def display_onchain_report(token_address, symbol='UNKNOWN'):
    """
    Display formatted on-chain data report
    """
    
    print("\n" + "="*80)
    print("ON-CHAIN PRICE VERIFICATION")
    print("="*80)
    
    data = get_onchain_data(token_address)
    
    if not data:
        print("\nError: Unable to fetch on-chain data")
        return
    
    if 'error' in data:
        print(f"\nError: {data['error']}")
        print(f"Bonding Curve: {data.get('bonding_curve', 'N/A')}")
        return
    
    print(f"\nToken: {symbol}")
    print(f"Bonding Curve: {data['bonding_curve']}")
    
    print(f"\nVirtual Reserves (Pricing):")
    print(f"  SOL: {data['virtual_sol']:.4f}")
    print(f"  Tokens: {data['virtual_tokens']:,.0f}")
    
    print(f"\nReal Reserves (Liquidity):")
    print(f"  SOL: {data['real_sol']:.4f}")
    print(f"  Tokens: {data['real_tokens']:,.0f}")
    
    print(f"\nCalculated Metrics:")
    print(f"  Price: {data['price_sol']:.10f} SOL/token")
    print(f"  Market Cap: {data['market_cap_sol']:.2f} SOL")
    print(f"  Liquidity: {data['liquidity_sol']:.2f} SOL")
    print(f"  LP/MC Ratio: {data['lp_mc_ratio']*100:.1f}%")
    
    print("="*80 + "\n")

def main():
    """Test the bonding curve reader"""
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python3 bonding_curve_reader.py <TOKEN_ADDRESS> [SYMBOL]")
        return
    
    token = sys.argv[1]
    symbol = sys.argv[2] if len(sys.argv) > 2 else 'UNKNOWN'
    
    display_onchain_report(token, symbol)

if __name__ == "__main__":
    main()
