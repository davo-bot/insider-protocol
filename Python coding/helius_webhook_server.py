"""
NVF Live Scanner v2.1 - WITH AUTOMATED AUDIT_V2.PY INTEGRATION
Detects NVF hits + auto-runs audit_v2.py for deep analysis
"""

from fastapi import FastAPI, Request
import uvicorn
import requests
import time
import random
import os
import re
import signal
import logging
import subprocess
import json
from datetime import datetime
from nvf_filter import filter_tokens_nvf

# LOGGING TO TERMINAL
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(message)s',
    datefmt='%H:%M:%S'
)

app = FastAPI()

DEXSCREENER_TOKEN_URL = "https://api.dexscreener.com/latest/dex/tokens/{}"
AUDIT_LOG_FILE = "nvf_hits_audit_log.json"  # Store results for Foresight
_MINT_RE = re.compile(r'^[1-9A-HJ-NP-Za-km-z]{32,44}$')

def log_nvf_hit(mint, symbol, marketcap, liquidity, audit_results):
    """Log NVF hit + audit results to JSON for Foresight dashboard"""
    hit_record = {
        "timestamp": datetime.now().isoformat(),
        "mint": mint,
        "symbol": symbol,
        "marketcap": marketcap,
        "liquidity": liquidity,
        "audit_results": audit_results
    }
    
    try:
        # Append to log file
        with open(AUDIT_LOG_FILE, 'a') as f:
            f.write(json.dumps(hit_record) + "\n")
        logging.info(f"📝 Logged NVF hit to {AUDIT_LOG_FILE}")
    except Exception as e:
        logging.error(f"Failed to log NVF hit: {e}")

def run_audit(mint):
    """Run audit_v2.py on detected mint, capture results"""
    if not _MINT_RE.match(mint):
        logging.error(f"Invalid mint address rejected: {mint!r}")
        return "INVALID_MINT"

    logging.info(f"🔍 Running automated audit for {mint}...")
    
    try:
        # Run audit_v2.py and capture output
        result = subprocess.run(
            ["python3", "audit_v2.py", mint],
            capture_output=True,
            text=True,
            timeout=60
        )
        
        audit_output = result.stdout + result.stderr
        logging.info(f"✅ Audit completed:\n{audit_output}")
        
        return audit_output
    except subprocess.TimeoutExpired:
        logging.error(f"⏱️ Audit timeout for {mint}")
        return "TIMEOUT"
    except Exception as e:
        logging.error(f"❌ Audit failed: {e}")
        return f"ERROR: {e}"

@app.post("/helius-webhook")
async def helius_webhook(request: Request):
    body = await request.json()
    events = body if isinstance(body, list) else [body]
    candidates = []
    
    logging.info(f"📡 {len(events)} Helius events received")
    
    for ev in events:
        try:
            token_transfers = ev.get('tokenTransfers', [])
            mint = token_transfers[0].get('mint') if token_transfers else None
            
            if not mint:
                continue
            
            logging.info(f"🎯 Scanning mint: {mint[:8]}...")
            
            # Rate-limit proof DexScreener
            data = None
            for attempt in range(3):
                try:
                    url = DEXSCREENER_TOKEN_URL.format(mint)
                    r = requests.get(url, timeout=15)
                    
                    if r.status_code == 429:
                        wait = (2 ** attempt) + random.uniform(0, 1)
                        logging.info(f"⏳ Rate limited, waiting {wait:.1f}s...")
                        time.sleep(wait)
                        continue
                    
                    r.raise_for_status()
                    data = r.json()
                    break
                except Exception:
                    time.sleep(2)
                    continue
            
            if not data:
                continue
            
            pairs = [p for p in data.get('pairs', []) if p.get('chainId') == 'solana']
            if not pairs:
                continue
            
            logging.info(f"📊 {len(pairs)} pairs → NVF filter...")
            nvf_candidates = filter_tokens_nvf(pairs)
            
            # 🚨 NVF AUTO-STOP + AUTO-AUDIT
            if nvf_candidates:
                logging.info("=" * 60)
                logging.info("🟢 NVF CONFIRMED! TOP CANDIDATES:")
                
                for i, c in enumerate(nvf_candidates[:5], 1):
                    symbol = c.get('symbol', 'UNK')
                    marketcap = c.get('marketcap', 0)
                    liquidity = c.get('liquidity', 0)
                    candidate_mint = c.get('mint', mint)
                    
                    logging.info(f"{i}. 💎 {symbol} | MC: ${marketcap:,.0f}")
                    logging.info(f"   💧 Liq: ${liquidity:,.0f} | 🔗 {c.get('url', '')}")
                    
                    # 🔥 AUTOMATED AUDIT
                    logging.info(f"\n🚀 STARTING AUTOMATED AUDIT FOR {symbol}...")
                    audit_result = run_audit(candidate_mint)
                    
                    # Log the hit + audit results
                    log_nvf_hit(candidate_mint, symbol, marketcap, liquidity, audit_result)
                
                logging.info("=" * 60)
                logging.info("🛑 Shutting down NVF scanner - MISSION COMPLETE!")
                os.kill(os.getpid(), signal.SIGTERM)
            
            candidates.extend(nvf_candidates)
        
        except Exception as e:
            logging.error(f"⚠️ Error: {e}")
            continue
    
    logging.info(f"✅ Processed | NVF hits: {len(candidates)}")
    return {"status": "ok", "hits": len(candidates)}

@app.get("/health")
async def health():
    return {"status": "NVF Scanner v2.1 LIVE (with Auto-Audit)"}

if __name__ == "__main__":
    logging.info("🚀 NVF Scanner v2.1 starting (with automated audit_v2.py)...")
    uvicorn.run("helius_webhook_server:app", host="0.0.0.0", port=8000, reload=False)
