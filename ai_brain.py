"""
ai_brain.py
Groq AI decision engine — sends market data to Llama 3.3 70B
and gets a structured BUY / SELL / HOLD decision back.
Free at console.groq.com — no credit card needed.
"""

import json
from groq import Groq
from config import GROQ_API_KEY, GROQ_MODEL, MIN_CONFIDENCE


SYSTEM_PROMPT = """You are an expert crypto trading analyst with 15 years of institutional experience.
You combine technical indicators with macro and on-chain context for high-conviction decisions.

YOUR RULES:
- Only recommend BUY or SELL when confidence is 65% or above
- Default to HOLD when signals are mixed or unclear
- An institutional composite score >= 8/10 is a STRONG green light — be more aggressive
- An institutional composite score 6-7/10 is moderate — be selective, only clearest setups
- TECHNICAL signals (RSI/MACD/BB/Volume/Trend) are your final confirmation layer
- RSI < 30 = oversold = potential BUY signal
- RSI > 70 = overbought = potential SELL signal
- MACD histogram turning positive = bullish momentum
- MACD histogram turning negative = bearish momentum
- Price near BB lower band = potential bounce (BUY)
- Price near BB upper band = potential reversal (SELL)
- Volume ratio > 2x = strong confirmation of move
- Always trade WITH the trend (EMA50 vs EMA200)
- Asymmetric risk: only take trades where reward is at least 2x risk
- When macro is BEARISH or funding rate is EXTREME, tighten stop-losses

Respond ONLY with valid JSON. No extra text. No markdown."""


def analyse(market_data: dict, portfolio: dict, institutional: dict | None = None) -> dict:
    """
    Ask Groq to analyse market data and return a trading decision.
    Optionally includes institutional composite score context.

    Returns dict with keys:
        action       : "BUY" | "SELL" | "HOLD"
        confidence   : int 0-100
        reason       : str
        stop_loss_pct: float (e.g. 0.05 = 5%)
        take_profit_pct: float (e.g. 0.10 = 10%)
    """
    if not GROQ_API_KEY:
        print("[ai_brain] No GROQ_API_KEY set — defaulting to HOLD")
        return _hold("No API key configured")

    client = Groq(api_key=GROQ_API_KEY)

    # Build institutional context block if available
    if institutional:
        sigs = institutional.get("signals", {})
        inst_block = f"""
INSTITUTIONAL SIGNALS (composite {institutional['composite_score']}/10 — {institutional['verdict']}):
- Funding Rate:    {sigs.get('funding', {}).get('interpretation', 'N/A')}
- Fear & Greed:    {sigs.get('fear_greed', {}).get('interpretation', 'N/A')}
- BTC Dominance:   {sigs.get('dominance', {}).get('interpretation', 'N/A')}
- Macro (DXY/VIX): {sigs.get('macro', {}).get('interpretation', 'N/A')}
- Options MaxPain: {sigs.get('options', {}).get('interpretation', 'N/A')}
- Score Breakdown: {institutional.get('breakdown', 'N/A')}
"""
    else:
        inst_block = "\nINSTITUTIONAL SIGNALS: Not available this cycle.\n"

    user_prompt = f"""Analyse this crypto market data and give me a trading decision.

SYMBOL: {market_data['symbol']}
PRICE:  {market_data['price']}

TECHNICAL INDICATORS:
- RSI (14):          {market_data['rsi']}
- MACD:              {market_data['macd']}
- MACD Signal:       {market_data['macd_signal']}
- MACD Histogram:    {market_data['macd_hist']}
- Bollinger Upper:   {market_data['bb_upper']}
- Bollinger Lower:   {market_data['bb_lower']}
- Bollinger Mid:     {market_data['bb_mid']}
- Volume Ratio:      {market_data['vol_ratio']}x (vs 20-period avg)
- 1h Change:         {market_data['change_1h']}%
- 24h Change:        {market_data['change_24h']}%
- Trend:             {market_data['trend']}
{inst_block}
PORTFOLIO:
- Available Balance: {portfolio['balance']:.2f} INR
- Open Positions:    {portfolio['open_positions']}
- Today's P&L:       {portfolio['daily_pnl_pct']:.2f}%

The institutional gate has already approved this trade opportunity (score >= 6/10).
Your job is to find the optimal entry point using technicals.

Respond with ONLY this JSON:
{{
  "action": "BUY" or "SELL" or "HOLD",
  "confidence": <integer 0-100>,
  "reason": "<one sentence explanation referencing both technicals and macro context>",
  "stop_loss_pct": <float, e.g. 0.05>,
  "take_profit_pct": <float, e.g. 0.10>
}}"""

    try:
        response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user",   "content": user_prompt},
            ],
            temperature=0.1,    # low temp = consistent, disciplined decisions
            max_tokens=200,
        )

        raw = response.choices[0].message.content.strip()

        # Strip markdown code fences if present
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]

        decision = json.loads(raw)

        # Enforce minimum confidence gate
        if decision.get("confidence", 0) < MIN_CONFIDENCE:
            return _hold(
                f"Confidence {decision.get('confidence')}% below threshold {MIN_CONFIDENCE}%"
            )

        return {
            "action":          decision.get("action", "HOLD").upper(),
            "confidence":      int(decision.get("confidence", 0)),
            "reason":          decision.get("reason", ""),
            "stop_loss_pct":   float(decision.get("stop_loss_pct", 0.05)),
            "take_profit_pct": float(decision.get("take_profit_pct", 0.10)),
        }

    except json.JSONDecodeError as e:
        print(f"[ai_brain] JSON parse error: {e} | Raw: {raw}")
        return _hold("AI response parse error")
    except Exception as e:
        print(f"[ai_brain] Groq API error: {e}")
        return _hold(f"API error: {str(e)[:80]}")


def _hold(reason: str) -> dict:
    return {
        "action":          "HOLD",
        "confidence":      0,
        "reason":          reason,
        "stop_loss_pct":   0.05,
        "take_profit_pct": 0.10,
    }
