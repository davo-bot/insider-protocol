# DEXSCANNER COPY-PASTE FILTERS
## Nascent Virality Filter (NVF) v2.0 - Manual UI Application

These are the exact parameters to paste into DexScanner's "Customize Filters" modal to replicate the programmatic NVF.

---

## 🎯 TIER 1: CORE NVF (Primary Filter Set)

**Use these as your main discovery filters**

```
Profile:           Boosted ✓
Platform:          All Platforms
DEX:               All DEXes

Liquidity:         
  Min: $20,000
  Max: $250,000

Market Cap:        
  Min: $20,000
  Max: $1,000,000

FDV:               
  Min: $20,000
  Max: $1,000,000

Volume (24H):      
  Min: $1,000
  Max: (no limit)

Pair Age:          
  Min: 5 minutes
  Max: 40 minutes

Price Change (24H):
  Min: -80%
  Max: +200%
```

---

## 🔧 TIER 2: ACTIVITY REFINEMENT (Secondary Filters)

**Apply AFTER Tier 1 to reduce false positives**

```
24H Buys:          
  Min: 5
  (Max: no limit)

24H Sells:         
  Min: 3
  (Max: no limit)

24H Buy/Sell:      (Not directly available in UI, check manually)
  Target: 40-85% buys
  
  👉 Manual check: Sort by Buys column, verify buy_count / (buy_count + sell_count) is 40-85%

1H Buys:           
  Min: 2
```

---

## 💾 HOW TO APPLY IN DEXSCREENER UI

### Method 1: Manual Entry (2 minutes)

1. Go to **dexscreener.com/new-pairs/solana**
2. Click **"Filters"** (blue button top right)
3. Click **"Customize Filters"**
4. Enter values from **TIER 1** above
5. Click **"Apply"**

### Method 2: URL Shortcut (Faster)

**If DexScreener supports URL parameters**, use this structure:

```
dexscreener.com/new-pairs/solana
?filters=
chain:solana,
minLiquidity:20000,
maxLiquidity:250000,
minMc:20000,
maxMc:1000000,
minVolume24h:1000,
minAge:5m,
maxAge:40m,
minPriceChange24h:-80,
maxPriceChange24h:200
```

(Note: Check DexScreener's current URL parameter structure—this is illustrative)

---

## 📊 EXPECTED RESULTS

After applying **TIER 1 filters** on a normal market day:

| Metric | Expected |
|--------|----------|
| Tokens on Solana | 500-1000+ |
| After Tier 1 Filter | 20-50 |
| Pass Tier 2 (manual buy/sell check) | 3-8 |
| Worthy of RPC audit | 1-3 |

---

## 🚨 RED FLAGS TO MANUALLY CHECK

Even after filters pass, reject tokens with:

1. **Buy/Sell Ratio Extreme**
   - <40% buys = currently getting dumped
   - >85% buys = whale pump incoming

2. **Suspicious Naming**
   - Contains: "doge", "moon", "rocket", "inu" (often p&d)
   - Copied from major token (PEPE, SHIB exact match)

3. **Liquidity Pool Issues**
   - Check Solscan: LP tokens NOT burned
   - LP held by creator (can rug)

4. **Holder Concentration**
   - Top 5 holders >70% supply = rug
   - <10 unique holders = ghost token

---

## ⏰ TIMING & MONITORING

### Best Times to Run Filters
- **US Market Hours:** 12:00-23:00 UTC (most fresh tokens, highest volume)
- **Asia Hours:** 22:00-08:00 UTC (less activity, fewer gems)
- **Avoid:** Weekends (lower volume, more scams)

### Refresh Cadence
- **Conservative:** Every 4 hours (1-2 candidates/run)
- **Active:** Every 1 hour (3-5 candidates/run)
- **Aggressive:** Continuous monitoring (requires automation)

---

## 🔗 WORKFLOW: DexScanner → RPC Audit → Foresight

```
1. Apply TIER 1 + TIER 2 filters in DexScanner
   ↓
2. For each candidate, open Solscan
   ├─ Check: Mint authority renounced? ✓
   ├─ Check: LP tokens burned? ✓
   └─ Check: Top holder <10%? ✓
   ↓
3. Open token in Birdeye
   ├─ Monitor: Holder list (growing organically?)
   ├─ Monitor: Recent transactions (buys vs sells?)
   └─ Monitor: Price action (consolidating or spiking?)
   ↓
4. If passes all checks → Feed to audit_v2.py
   ↓
5. If audit_v2.py passes → Submit to Foresight market
```

---

## 📱 MOBILE / ON-THE-GO

If using DexScreener mobile app:

1. Open app → New Pairs → Solana
2. Tap filter icon
3. Manually enter:
   - Min Liquidity: $20,000
   - Max Liquidity: $250,000
   - Min Market Cap: $20,000
   - Max Market Cap: $1,000,000
   - Age: 5-40 min
4. Save as preset (if available)
5. Sort by **Buys** (descending) → manual review

---

## 📈 ADVANCED: Create Multiple Presets

If DexScreener allows filter saving, create:

### Preset 1: "Ultra Aggressive" (0-15 min)
```
Pair Age Min: 0 min
Pair Age Max: 15 min
MC Min: $10,000
MC Max: $500,000
→ For speed players (highest risk)
```

### Preset 2: "Balanced" (10-30 min) ← RECOMMENDED
```
Pair Age Min: 10 min
Pair Age Max: 30 min
MC Min: $20,000
MC Max: $1,000,000
→ Sweet spot for manual screening
```

### Preset 3: "Conservative" (20-40 min)
```
Pair Age Min: 20 min
Pair Age Max: 40 min
MC Min: $50,000
MC Max: $1,000,000
→ More confirmation visible, slower gains
```

---

## 🛠️ TROUBLESHOOTING

### "Filters return 0 results"
- Check time: Market might be sleeping (use US hours)
- Relax age: Try 3-45 minutes instead of 5-40
- Check liquidity: Might be too strict; lower to $10K

### "Too many candidates, hard to review"
- Add manual check: Buy/Sell ratio 40-85%
- Check Solscan: Reject if LP not burned
- Lower MC max to $500K (eliminates older tokens)

### "Results are all garbage/rugs"
- Increase age minimum to 15 min (avoid ultra-fresh)
- Verify Buy ratio >50% (fewer dump setups)
- Check for "Freeze Authority" in Solscan (red flag)

---

## 📋 MANUAL VERIFICATION CHECKLIST

After DexScanner shows result, do this 2-minute audit:

**On DexScanner:**
- [ ] Buy/Sell ratio: 40-85%? ✓
- [ ] Price action: Consolidating (not vertical)? ✓
- [ ] Community tab: Telegram/Twitter present? ✓

**On Solscan:**
- [ ] Mint authority: RENOUNCED? ✓
- [ ] Freeze authority: DISABLED? ✓
- [ ] LP address: BURNED? ✓
- [ ] Top 10 holders: <80% supply? ✓

**On Birdeye:**
- [ ] Live holder count: 20+? ✓
- [ ] Recent txns: More buys than sells? ✓
- [ ] No bundled transactions? ✓

If ALL pass → Submit to audit_v2.py → Feed to Foresight

---

## 🎯 SUCCESS METRICS

Track your weekly performance:

```
| Metric | Target | Result |
|--------|--------|--------|
| Candidates found/week | 10+ | ___ |
| Audit pass rate | >50% | ___ |
| Rug rate | <30% | ___ |
| Avg gain (2x+) | >40% | ___ |
| Time per token | <5 min | ___ |
```

---

## VERSION INFO

- **DexScanner Filters** - NVF v2.0 equivalent
- **Updated:** Jan 2026
- **Platform:** DexScreener (dexscreener.com)
- **Blockchain:** Solana (SOL chain)
- **Window:** 0-40 minute pair age

---

## 🔗 NEXT STEPS

1. ✅ Apply Tier 1 filters in DexScreener
2. ✅ Manually verify Tier 2 (buy/sell ratio)
3. ✅ Check Solscan for LP/mint status
4. ✅ Monitor Birdeye for holder organic growth
5. ✅ Feed top candidates to audit_v2.py
6. ✅ Submit passing audits to Foresight prediction market