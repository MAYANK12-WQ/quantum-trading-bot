# -*- coding: utf-8 -*-
"""
agent_swarm.py
4-agent debate system — the trading equivalent of a war room.

                    ┌─────────────────────────┐
                    │     ORCHESTRATOR        │
                    │   (Gemini 1.5 Flash)    │
                    │  reads all 3 votes and  │
                    │  makes the final call   │
                    └────────┬────────────────┘
          ┌─────────────────┬┴──────────────────┐
          ▼                 ▼                    ▼
  ┌───────────────┐ ┌───────────────┐  ┌────────────────┐
  │  TECHNICAL    │ │    MACRO      │  │   SENTIMENT    │
  │   ANALYST     │ │   ANALYST     │  │    SCOUT       │
  │ (Groq 70B)   │ │ (Gemini Flash)│  │ (Gemini Flash) │
  │               │ │               │  │                │
  │ RSI/MACD/BB   │ │ Funding rate  │  │ Free news feed │
  │ Volume/Trend  │ │ F&G/DXY/VIX   │  │ Headline NLP   │
  │ EMA cross     │ │ BTC.D/MaxPain │  │ Event risk     │
  └───────────────┘ └───────────────┘  └────────────────┘

Rules:
  - Each agent votes: BUY / SELL / HOLD + confidence 0-100
  - Each agent writes a human-like reasoning paragraph
  - Orchestrator reads all 3, decides final action
  - Trade only when orchestrator confidence >= 65%
  - If 2+ agents disagree: orchestrator defaults to HOLD
"""

import json
import requests
from groq import Groq
import google.generativeai as genai
from config import GROQ_API_KEY, GEMINI_API_KEY, GROQ_MODEL, GEMINI_MODEL, MIN_CONFIDENCE


# ── Init AI clients ───────────────────────────────────────────────────────────
_groq_client = None
_gemini_model = None


def _groq():
    global _groq_client
    if _groq_client is None and GROQ_API_KEY:
        _groq_client = Groq(api_key=GROQ_API_KEY)
    return _groq_client


def _gemini():
    global _gemini_model
    if _gemini_model is None and GEMINI_API_KEY:
        genai.configure(api_key=GEMINI_API_KEY)
        _gemini_model = genai.GenerativeModel(GEMINI_MODEL)
    return _gemini_model


def _ask_groq(prompt: str, system: str, max_tokens: int = 300) -> str:
    client = _groq()
    if not client:
        return '{"vote":"HOLD","confidence":0,"reasoning":"Groq unavailable","key_signal":"API error"}'
    resp = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[{"role": "system", "content": system},
                  {"role": "user",   "content": prompt}],
        temperature=0.15,
        max_tokens=max_tokens,
    )
    return resp.choices[0].message.content.strip()


def _ask_gemini(prompt: str, max_retries: int = 2) -> str:
    model = _gemini()
    if not model:
        return '{"vote":"HOLD","confidence":0,"reasoning":"Gemini unavailable","key_signal":"API error"}'
    for attempt in range(max_retries):
        try:
            resp = model.generate_content(prompt)
            return resp.text.strip()
        except Exception as e:
            if attempt == max_retries - 1:
                print(f"[swarm] Gemini error: {e}")
                return '{"vote":"HOLD","confidence":0,"reasoning":"Gemini error","key_signal":"API error"}'


def _parse_vote(raw: str, agent_name: str) -> dict:
    """Parse agent JSON vote safely."""
    try:
        text = raw
        if "```" in text:
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        vote = json.loads(text.strip())
        return {
            "agent":      agent_name,
            "vote":       vote.get("vote", "HOLD").upper(),
            "confidence": int(vote.get("confidence", 0)),
            "reasoning":  vote.get("reasoning", ""),
            "key_signal": vote.get("key_signal", ""),
        }
    except Exception:
        return {
            "agent":      agent_name,
            "vote":       "HOLD",
            "confidence": 0,
            "reasoning":  f"Parse error: {raw[:100]}",
            "key_signal": "error",
        }


# ── Agent 1: Technical Analyst — BNF Method (Groq) ───────────────────────────
def technical_analyst(market_data: dict) -> dict:
    """
    Embodies BNF's mean-reversion philosophy: bottom-fish deeply oversold assets,
    ignore fundamentals, rely purely on technicals, detach from the money.
    BNF turned $15K into $150M doing exactly this on Japanese equities.
    """
    system = """You are BNF — the Japanese master trader who turned $15,000 into $150 million.
Your philosophy:
  - You are a MEAN REVERSION specialist. You bottom-fish assets that are heavily oversold.
  - You IGNORE company/coin fundamentals entirely. Price and chart only.
  - You look for the "elastic band" — price stretched too far from its mean, ready to snap back.
  - RSI below 30 = elastic stretched. RSI above 70 = elastic compressed. You act on extremes only.
  - You hold positions 2-6 candles waiting for the trend change. Not scalping, not long-term.
  - You monitor 30+ signals simultaneously to maintain market pulse.
  - A GOOD losing trade is better than a BAD winning trade — discipline over outcome.
  - You view this as a game, not money. Detachment is your edge.
  - You NEVER chase a move. You ONLY enter after clear exhaustion of the current move.
  - Volume spike at a price extreme = capitulation = your favourite entry signal.
Respond ONLY with valid JSON. No markdown. No extra text."""

    price       = market_data['price']
    bb_mid      = market_data.get('bb_mid', price)
    bb_lower    = market_data.get('bb_lower', price)
    bb_upper    = market_data.get('bb_upper', price)
    bb_range    = bb_upper - bb_lower if bb_upper > bb_lower else 1
    bb_position = round(((price - bb_lower) / bb_range) * 100, 1)  # 0=at lower, 100=at upper

    prompt = f"""You are BNF. Analyse {market_data['symbol']} for a mean-reversion opportunity.

PRICE EXHAUSTION SIGNALS:
  Current Price   : {price}
  RSI (14)        : {market_data['rsi']} {"<< OVERSOLD — elastic stretched" if market_data['rsi'] < 30 else (">> OVERBOUGHT — potential short" if market_data['rsi'] > 70 else "— neutral, wait for extreme")}
  BB Position     : {bb_position}% (0=at lower band, 100=at upper band)
  Price vs BB Mid : {"BELOW mid — potential bounce zone" if price < bb_mid else "ABOVE mid — elevated, caution"}

MOMENTUM EXHAUSTION:
  MACD Histogram  : {market_data['macd_hist']} {"— weakening momentum (good for reversal)" if abs(float(str(market_data['macd_hist']).replace('nan','0'))) < 0.001 else ""}
  1h Change       : {market_data['change_1h']}% {"<< sharp drop — capitulation?" if float(str(market_data.get('change_1h',0)).replace('nan','0')) < -2 else ""}
  24h Change      : {market_data['change_24h']}% {"<< heavily sold — elastic stretched" if float(str(market_data.get('change_24h',0)).replace('nan','0')) < -5 else ""}

VOLUME CONFIRMATION:
  Volume Ratio    : {market_data['vol_ratio']}x {"<< HIGH VOLUME at extreme = capitulation signal" if float(str(market_data.get('vol_ratio',1)).replace('nan','1')) > 2 else ""}

TREND (EMA):
  {market_data['trend']}

BNF Rule: Only BUY if RSI < 35 AND price near BB lower band (BB position < 25%).
Only SELL if RSI > 65 AND BB position > 75%. Otherwise HOLD.

{{
  "vote": "BUY" or "SELL" or "HOLD",
  "confidence": <0-100>,
  "reasoning": "<2 sentences in BNF style: where is the elastic stretched and why>",
  "key_signal": "<single technical factor driving your vote>"
}}"""

    raw = _ask_groq(prompt, system)
    return _parse_vote(raw, "TechnicalAnalyst[BNF]")


# ── Agent 2: Macro Analyst — Soros Reflexivity (Gemini) ──────────────────────
def macro_analyst(institutional: dict) -> dict:
    """
    Embodies George Soros's Reflexivity Theory: find trends whose premise is false,
    bet against the consensus when macro conditions show feedback loop reversal.
    Soros broke the Bank of England using this exact macro divergence framework.
    """
    if not institutional or not institutional.get("signals"):
        return {
            "agent": "MacroAnalyst[Soros]",
            "vote": "HOLD",
            "confidence": 0,
            "reasoning": "Institutional signals unavailable — Soros would wait for data.",
            "key_signal": "no data",
        }

    sigs  = institutional["signals"]
    score = institutional["composite_score"]

    prompt = f"""You are George Soros. Not the persona — the METHODOLOGY.
Your framework: Reflexivity Theory.
  - Markets are NOT efficient. Participant BIASES create feedback loops that drive prices away from reality.
  - Your job: find the DIVERGENCE between prevailing market bias and fundamental reality.
  - When the crowd believes a narrative that is WRONG, you bet against it.
  - "It is not whether you are right or wrong that matters, but how much you make when right and lose when wrong."
  - ASYMMETRIC RETURNS: You are not looking for 50% win rates. You are looking for 1 trade that pays 5x.
  - ACKNOWLEDGE FALLIBILITY: If macro signals conflict, you do NOT trade. Uncertainty is not an edge.
  - The "boring" truth: systematic, statistical, and dull. If it feels exciting, it's gambling.
  - CONTRARIAN CORE: Money is made by discounting the obvious and betting on the unexpected.

Key questions you always ask:
  1. What does the crowd currently believe about this market?
  2. Is that belief creating a self-reinforcing feedback loop (boom)?
  3. Is that feedback loop about to be DISCREDITED by the data?
  4. Is the Fear/Greed reading at an EXTREME that the crowd is ignoring?
Respond ONLY with valid JSON (no markdown, no extra text).

INSTITUTIONAL COMPOSITE: {score}/10 ({institutional['verdict']})

REFLEXIVITY SIGNALS:
  Funding Rate   : {sigs.get('funding',{}).get('interpretation','N/A')}
  (High positive funding = crowd ALL-IN long = Soros sells into them)

  Fear & Greed   : {sigs.get('fear_greed',{}).get('interpretation','N/A')}
  (Extreme greed = narrative is peaking = contrarian SELL. Extreme fear = narrative is false = contrarian BUY)

  BTC Dominance  : {sigs.get('dominance',{}).get('interpretation','N/A')}
  (BTC.D rising = risk-off rotation = dollar narrative strengthening)

  DXY / VIX      : {sigs.get('macro',{}).get('interpretation','N/A')}
  (DXY falling + VIX calm = global risk-on = reflexive crypto tailwind)

  Options MaxPain: {sigs.get('options',{}).get('interpretation','N/A')}
  (Institutional positioning via options = where smart money expects price to go)

  Breakdown      : {institutional.get('breakdown','N/A')}

Apply Soros reflexivity: Is the current macro narrative TRUE or FALSE?
Is the crowd creating a self-fulfilling boom (fade it) or a false panic (buy it)?

{{
  "vote": "BUY" or "SELL" or "HOLD",
  "confidence": <0-100>,
  "reasoning": "<2 sentences: what the reflexivity loop is doing and why you're fading/following it>",
  "key_signal": "<the single macro divergence that drives your contrarian view>"
}}"""

    raw = _ask_gemini(prompt)
    return _parse_vote(raw, "MacroAnalyst[Soros]")


# ── Agent 3: Sentiment Scout (Gemini) ────────────────────────────────────────
def sentiment_scout(symbol: str) -> dict:
    """
    Fetches live crypto news headlines (free, no key) and scores sentiment.
    Uses Gemini to interpret event risk like a news desk analyst.
    """
    coin = "BTC" if "BTC" in symbol else "ETH"
    headlines = _fetch_news_headlines(coin)

    if not headlines:
        return {
            "agent": "SentimentScout",
            "vote": "HOLD",
            "confidence": 30,
            "reasoning": "No news data available. Defaulting to neutral.",
            "key_signal": "no news feed",
        }

    prompt = f"""You are a crypto news desk analyst. Read these {coin} headlines from the last 6 hours.
Determine if sentiment is BULLISH, BEARISH, or NEUTRAL.
Cast a trading vote based purely on news flow and event risk.
Respond ONLY with valid JSON (no markdown).

HEADLINES:
{chr(10).join(f'  - {h}' for h in headlines[:8])}

Vote: BUY (bullish news), SELL (bearish/risk-off news), or HOLD (mixed/neutral).
Only vote BUY/SELL if headlines are clearly directional.

{{
  "vote": "BUY" or "SELL" or "HOLD",
  "confidence": <0-100>,
  "reasoning": "<2 sentences: what the news flow tells you>",
  "key_signal": "<most impactful headline or theme>"
}}"""

    raw = _ask_gemini(prompt)
    return _parse_vote(raw, "SentimentScout")


def _fetch_news_headlines(coin: str) -> list:
    """Free CryptoCompare news API — no key required."""
    try:
        r = requests.get(
            "https://min-api.cryptocompare.com/data/v2/news/",
            params={"lang": "EN", "categories": f"{coin},Trading,Market", "lTs": 0},
            timeout=8,
        )
        r.raise_for_status()
        articles = r.json().get("Data", [])[:8]
        return [a.get("title", "") for a in articles if a.get("title")]
    except Exception as e:
        print(f"[swarm] News fetch error: {e}")
        return []


# ── Orchestrator — Valentini Execution Rules (Gemini) ─────────────────────────
def orchestrator(votes: list, market_data: dict, portfolio: dict) -> dict:
    """
    Embodies Fabio Valentini's execution philosophy:
    - WRONG FAST: if the trade is wrong, lose small and get out immediately
    - ASYMMETRIC R:R: target 5R-10R on winners, never more than 1R on losers
    - SELECTIVITY: you don't make money being active, you make money choosing the BEST setups
    - RISK THE PROFIT: once you have daily gains, only risk those gains — not your principal
    - NO setup = NO trade. Walk away until the market shows clear momentum.
    """
    vote_summary = "\n".join([
        f"  [{v['agent']:25}] {v['vote']:4} ({v['confidence']}%) — {v['reasoning'][:100]}"
        for v in votes
    ])

    buy_votes  = sum(1 for v in votes if v["vote"] == "BUY")
    sell_votes = sum(1 for v in votes if v["vote"] == "SELL")
    hold_votes = sum(1 for v in votes if v["vote"] == "HOLD")
    avg_conf   = sum(v["confidence"] for v in votes) / len(votes) if votes else 0

    # Dynamic R:R based on conviction level
    agreement = max(buy_votes, sell_votes)
    if agreement == 3:
        suggested_tp = 0.15   # unanimous: target 3R
        suggested_sl = 0.05
        rr_note = "UNANIMOUS — target 3R (15% TP / 5% SL)"
    elif agreement == 2:
        suggested_tp = 0.10   # majority: standard 2R
        suggested_sl = 0.05
        rr_note = "MAJORITY — target 2R (10% TP / 5% SL)"
    else:
        suggested_tp = 0.10
        suggested_sl = 0.05
        rr_note = "SPLIT — HOLD unless overwhelming reason"

    prompt = f"""You are Fabio Valentini — elite order flow trader and execution master.
Your philosophy:
  - SELECTIVITY OVER ACTIVITY: You only take the BEST 1-2 setups per session. Not every signal.
  - WRONG FAST: Every losing trade must be contained. Tight stop. No averaging down. No "waiting".
  - ASYMMETRIC RETURNS: You don't care about win rate. You care about magnitude.
    A 40% win rate with 5R winners BEATS a 70% win rate with 1R winners. Always.
  - RISK THE PROFIT: Today's P&L is {portfolio['daily_pnl_pct']:+.1f}%. If positive, you trade more freely.
    If negative, you are MORE selective — protect the remaining capital.
  - NO MOMENTUM = NO TRADE: If the market is not moving with clear directional energy, you walk away.
  - THE AAA SETUP: You only trade when price tests a key level (Value Area High/Low) AND shows absorption.
    Absorption = sellers hitting the market but price NOT moving down = buyers absorbing = imminent squeeze.
  - 2+ agents must agree. If they split, the market is uncertain. Walk away.

ANALYST DEBATE SUMMARY:
{vote_summary}

VOTE COUNT: BUY={buy_votes} | SELL={sell_votes} | HOLD={hold_votes} | Avg Confidence={avg_conf:.0f}%
CONVICTION LEVEL: {rr_note}

EXECUTION CONTEXT:
  Symbol        : {market_data['symbol']}
  Current Price : {market_data['price']}
  Trend         : {market_data['trend']}
  Portfolio     : {portfolio['balance']:.2f} INR | Daily P&L: {portfolio['daily_pnl_pct']:+.1f}%

Valentini Rule: Need 2+ agents in agreement to trade. Split = HOLD always.
Set asymmetric risk: Stop loss tight (wrong fast). Take profit generous (let it run).
Respond ONLY with valid JSON (no markdown, no extra text).

{{
  "action": "BUY" or "SELL" or "HOLD",
  "confidence": <0-100>,
  "reason": "<1 sentence: which agents agreed + what the setup is + Valentini execution rationale>",
  "stop_loss_pct": {suggested_sl},
  "take_profit_pct": {suggested_tp},
  "r_multiple_target": "<e.g. 2R, 3R>",
  "dissenting_view": "<what the minority agent argued>",
  "valentini_note": "<is this a high-conviction AAA setup or forced trade?>"
}}"""

    raw = _ask_gemini(prompt)
    try:
        text = raw
        if "```" in text:
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        d = json.loads(text.strip())
        action = d.get("action", "HOLD").upper()
        conf   = int(d.get("confidence", 0))

        # Hard rule: split vote = HOLD (Valentini selectivity)
        if buy_votes == sell_votes and buy_votes > 0:
            return _swarm_hold(
                f"Split vote BUY={buy_votes} SELL={sell_votes} — Valentini rule: no clarity = no trade",
                votes,
            )

        # Enforce confidence gate
        if conf < MIN_CONFIDENCE:
            return _swarm_hold(
                f"Orchestrator confidence {conf}% below {MIN_CONFIDENCE}% threshold — wrong fast, stay out",
                votes,
            )

        return {
            "action":           action,
            "confidence":       conf,
            "reason":           d.get("reason", ""),
            "stop_loss_pct":    float(d.get("stop_loss_pct", suggested_sl)),
            "take_profit_pct":  float(d.get("take_profit_pct", suggested_tp)),
            "r_multiple":       d.get("r_multiple_target", "2R"),
            "dissenting_view":  d.get("dissenting_view", ""),
            "valentini_note":   d.get("valentini_note", ""),
            "votes":            votes,
            "vote_tally":       {"buy": buy_votes, "sell": sell_votes, "hold": hold_votes},
        }
    except Exception as e:
        print(f"[swarm] Orchestrator parse error: {e} | raw: {raw[:200]}")
        return _swarm_hold("Orchestrator parse error", votes)


def _swarm_hold(reason: str, votes: list) -> dict:
    return {
        "action":          "HOLD",
        "confidence":      0,
        "reason":          reason,
        "stop_loss_pct":   0.05,
        "take_profit_pct": 0.10,
        "dissenting_view": "",
        "votes":           votes,
        "vote_tally":      {},
    }


# ── Hormozi Capital Safety Check ──────────────────────────────────────────────
def _hormozi_capital_check(portfolio: dict) -> tuple[bool, str]:
    """
    Hormozi rule: never trade scared money. If balance is critically low,
    protect the principal — no trades until capital is healthy.
    '$100K escape velocity' principle: build the base, don't gamble it away.
    """
    balance     = portfolio.get("balance", 0)
    daily_pnl   = portfolio.get("daily_pnl_pct", 0)
    open_pos    = portfolio.get("open_positions", 0)

    # Hard floor: if balance < 20% of starting, stop trading
    from config import STARTING_BALANCE
    if balance < STARTING_BALANCE * 0.20:
        return False, f"Hormozi rule: balance {balance:.0f} < 20% of starting capital. Protect the principal."

    # Daily loss > 12%: call it a day (Valentini: walk away when market takes you)
    if daily_pnl < -12:
        return False, f"Valentini rule: daily loss {daily_pnl:.1f}% exceeds -12%. No more trades today."

    return True, "Capital healthy — cleared for trading"


# ── Master entry point ────────────────────────────────────────────────────────
def run_swarm(market_data: dict, portfolio: dict, institutional: dict) -> dict:
    """
    Run the full 4-agent debate and return final decision.
    Philosophy stack:
      BNF (Technical)  → mean reversion, bottom fishing, technical extremes
      Soros (Macro)    → reflexivity, contrarian, fade the false narrative
      News (Sentiment) → event risk, momentum catalysts
      Valentini (Orch) → wrong fast, asymmetric R:R, selectivity
      Hormozi (Gate)   → capital protection, never trade scared money
    """
    symbol = market_data.get("symbol", "BTCUSDT")

    # ── Hormozi gate: protect capital first ───────────────
    capital_ok, capital_msg = _hormozi_capital_check(portfolio)
    if not capital_ok:
        print(f"[swarm] HORMOZI GATE: {capital_msg}")
        return {
            "action": "HOLD", "confidence": 0,
            "reason": capital_msg,
            "stop_loss_pct": 0.05, "take_profit_pct": 0.10,
            "swarm_votes": [], "vote_tally": {},
        }

    print(f"[swarm] {symbol}: War room opening — BNF + Soros + Valentini")
    print(f"[swarm] {symbol}: {capital_msg}")

    # ── Run the 3 specialist agents ────────────────────────
    tech  = technical_analyst(market_data)
    macro = macro_analyst(institutional)
    sent  = sentiment_scout(symbol)

    votes = [tech, macro, sent]

    # Print the debate like a real trading desk
    print(f"[swarm] ┌── AGENT DEBATE ────────────────────────────────────")
    print(f"[swarm] │ BNF   [Technical] → {tech['vote']:4} ({tech['confidence']:3}%) | {tech['key_signal'][:50]}")
    print(f"[swarm] │ Soros [Macro]     → {macro['vote']:4} ({macro['confidence']:3}%) | {macro['key_signal'][:50]}")
    print(f"[swarm] │ News  [Sentiment] → {sent['vote']:4} ({sent['confidence']:3}%) | {sent['key_signal'][:50]}")
    print(f"[swarm] └───────────────────────────────────────────────────")

    # ── Valentini orchestrator makes final call ────────────
    decision = orchestrator(votes, market_data, portfolio)

    verdict_line = f"{decision['action']} ({decision['confidence']}%) — {decision['reason'][:70]}"
    r_note = decision.get("r_multiple", "2R")
    print(f"[swarm] VALENTINI FINAL: {verdict_line}")
    if decision["action"] != "HOLD":
        print(f"[swarm] Target R-multiple: {r_note} | SL={decision['stop_loss_pct']*100:.1f}% TP={decision['take_profit_pct']*100:.1f}%")

    # Attach votes for logging
    decision["swarm_votes"] = [
        {"agent": v["agent"], "vote": v["vote"], "confidence": v["confidence"], "signal": v["key_signal"]}
        for v in votes
    ]

    return decision
