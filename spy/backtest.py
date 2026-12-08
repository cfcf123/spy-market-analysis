"""Conservative daily-bar backtest for the four Task B setup families.

Signals are confirmed on a completed daily close. Left-side entries are next-session open
after reversal confirmation. Right-side entries require a breakout close followed by a
retest/failed retest within five sessions, then enter at the following open.
Unadjusted OHLC is used. Every trade is force-closed within three trading sessions. Same-bar stop/target ambiguity resolves
against the strategy (stop first). This is research output, not a forecast or order signal.
"""
from datetime import datetime, timezone
from statistics import median

KEYS=("left_pullback_long","right_breakout_long","left_rebound_short","right_breakdown_short")
COST_BPS_PER_SIDE=2.0
MAX_HOLD_DAYS=3
RETEST_WINDOW=2
MIN_HISTORY=80
WARMUP=34


def _atr(candles,end,period=14):
    start=max(1,end-period)
    trs=[]
    for i in range(start,end):
        c=candles[i]; prev=float(candles[i-1]["close"])
        trs.append(max(float(c["high"])-float(c["low"]),
                       abs(float(c["high"])-prev),abs(float(c["low"])-prev)))
    return sum(trs)/len(trs) if trs else None


def _exit_trade(candles,entry_index,side,entry,stop,target,max_hold=MAX_HOLD_DAYS):
    last=min(len(candles)-1,entry_index+max_hold-1)
    for j in range(entry_index,last+1):
        c=candles[j]; op=float(c["open"]); hi=float(c["high"]); lo=float(c["low"])
        if side=="long":
            if op<=stop: return op,j,"gap_stop"
            if op>=target: return target,j,"gap_target"
            if lo<=stop: return stop,j,"stop"
            if hi>=target: return target,j,"target"
        else:
            if op>=stop: return op,j,"gap_stop"
            if op<=target: return target,j,"gap_target"
            if hi>=stop: return stop,j,"stop"
            if lo<=target: return target,j,"target"
    return float(candles[last]["close"]),last,"time_exit"


def _signal(key,candles,i,atr):
    window=candles[i-20:i]
    prior_high=max(float(x["high"]) for x in window)
    prior_low=min(float(x["low"]) for x in window)
    c=candles[i]; op=float(c["open"]); hi=float(c["high"]); lo=float(c["low"]); cl=float(c["close"])
    prev_close=float(candles[i-1]["close"])
    if key=="left_pullback_long":
        lower,upper=prior_low-.05*atr,prior_low+.15*atr
        if lo<=upper and hi>=lower and cl>op and cl>prev_close:
            return "long",prior_low-.65*atr,"support_touch_bullish_close"
    elif key=="right_breakout_long":
        if cl>prior_high:
            return "long",prior_high-.45*atr,"breakout_close"
    elif key=="left_rebound_short":
        lower,upper=prior_high-.15*atr,prior_high+.05*atr
        if hi>=lower and lo<=upper and cl<op and cl<prev_close:
            return "short",prior_high+.65*atr,"resistance_touch_bearish_close"
    elif key=="right_breakdown_short":
        if cl<prior_low:
            return "short",prior_low+.45*atr,"breakdown_close"
    return None


def _retest_entry(key,candles,breakout_index,atr):
    """Return (entry_index, stop, trigger_name) only after a confirmed retest."""
    window=candles[breakout_index-20:breakout_index]
    level=(max(float(x["high"]) for x in window) if key=="right_breakout_long"
           else min(float(x["low"]) for x in window))
    end=min(len(candles)-1,breakout_index+RETEST_WINDOW+1)
    for j in range(breakout_index+1,end):
        c=candles[j]; hi=float(c["high"]); lo=float(c["low"]); close=float(c["close"])
        if key=="right_breakout_long":
            stop=level-.45*atr
            if lo<=level+.15*atr and lo>stop and close>level:
                return j+1,stop,"breakout_close_then_retest_hold"
        else:
            stop=level+.45*atr
            if hi>=level-.15*atr and hi<stop and close<level:
                return j+1,stop,"breakdown_close_then_failed_retest"
    return None


def _summarize(trades):
    if not trades:
        return {"trade_count":0,"status":"no_trades"}
    rs=[float(t["net_r"]) for t in trades]
    wins=[x for x in rs if x>0]; losses=[x for x in rs if x<0]
    gross_win=sum(wins); gross_loss=abs(sum(losses))
    equity=peak=drawdown=0.0
    for r in rs:
        equity+=r; peak=max(peak,equity); drawdown=max(drawdown,peak-equity)
    return {"trade_count":len(rs),"status":"low_sample" if len(rs)<30 else "sample_available",
        "win_rate_pct":round(len(wins)/len(rs)*100,2),
        "expectancy_r":round(sum(rs)/len(rs),4),
        "average_win_r":round(sum(wins)/len(wins),4) if wins else None,
        "average_loss_r":round(sum(losses)/len(losses),4) if losses else None,
        "profit_factor":round(gross_win/gross_loss,3) if gross_loss else None,
        "max_drawdown_r":round(drawdown,3),"cumulative_r":round(sum(rs),3),
        "median_holding_days":median([int(t["holding_days"]) for t in trades])}


def _run_one(key,candles,start_index=WARMUP,cost_bps=COST_BPS_PER_SIDE,include_trades=False):
    trades=[]; i=max(WARMUP,start_index)
    while i<len(candles)-1:
        atr=_atr(candles,i)
        if not atr or atr<=0:
            i+=1; continue
        signal=_signal(key,candles,i,atr)
        if not signal:
            i+=1; continue
        side,stop,reason=signal
        signal_index=i
        if key in ("right_breakout_long","right_breakdown_short"):
            retest=_retest_entry(key,candles,i,atr)
            if retest is None:
                i+=1; continue
            entry_index,stop,reason=retest
            signal_index=entry_index-1
        else:
            entry_index=i+1
        if entry_index>=len(candles):
            break
        raw_entry=float(candles[entry_index]["open"])
        risk=raw_entry-stop if side=="long" else stop-raw_entry
        if risk<=0:
            i+=1; continue
        target=raw_entry+1.2*risk if side=="long" else raw_entry-1.2*risk
        raw_exit,exit_index,exit_reason=_exit_trade(candles,entry_index,side,raw_entry,stop,target)
        slip=float(cost_bps)/10000
        if side=="long":
            fill_entry=raw_entry*(1+slip); fill_exit=raw_exit*(1-slip)
            risk_fill=fill_entry-stop
            net_r=(fill_exit-fill_entry)/risk_fill if risk_fill>0 else 0
        else:
            fill_entry=raw_entry*(1-slip); fill_exit=raw_exit*(1+slip)
            risk_fill=stop-fill_entry
            net_r=(fill_entry-fill_exit)/risk_fill if risk_fill>0 else 0
        trades.append({"signal_date":datetime.fromtimestamp(candles[signal_index]["close_time"],timezone.utc).date().isoformat(),
            "breakout_date":datetime.fromtimestamp(candles[i]["close_time"],timezone.utc).date().isoformat() if signal_index!=i else None,
            "entry_date":datetime.fromtimestamp(candles[entry_index]["open_time"],timezone.utc).date().isoformat(),
            "exit_date":datetime.fromtimestamp(candles[exit_index]["close_time"],timezone.utc).date().isoformat(),
            "side":side,"signal":reason,"entry":round(raw_entry,4),"stop":round(stop,4),
            "target_1_2r":round(target,4),"exit":round(raw_exit,4),"exit_reason":exit_reason,
            "holding_days":exit_index-entry_index+1,"net_r":round(net_r,4)})
        i=max(i+1,exit_index+1)
    result={"strategy":key,"metrics":_summarize(trades),"recent_trades":trades[-10:]}
    if include_trades:
        result["trades"]=trades
    return result


def run_backtests(candles):
    now=datetime.now(timezone.utc).isoformat()
    if len(candles)<MIN_HISTORY:
        return {"schema_version":"task-b-backtest-v1","status":"insufficient_history",
            "generated_at":now,"candle_count":len(candles),"strategies":{}}
    stamps=[x["open_time"] for x in candles]
    if stamps!=sorted(stamps) or len(stamps)!=len(set(stamps)):
        raise ValueError("Backtest candles must be unique and chronological")
    split=max(WARMUP+1,int(len(candles)*.60))
    results={}
    for key in KEYS:
        full=_run_one(key,candles)
        holdout=_run_one(key,candles,start_index=split)
        full["holdout_metrics"]=holdout["metrics"]
        results[key]=full
    return {"schema_version":"task-b-backtest-v1","status":"ok","generated_at":now,
        "symbol":"SPY","timeframe":"1d","candle_count":len(candles),
        "start_date":datetime.fromtimestamp(stamps[0],timezone.utc).date().isoformat(),
        "end_date":datetime.fromtimestamp(candles[-1]["close_time"],timezone.utc).date().isoformat(),
        "holdout_start_date":datetime.fromtimestamp(stamps[split],timezone.utc).date().isoformat(),
        "methodology":{"signal_confirmation":"completed daily close",
            "left_side_entry":"next regular-session open after reversal confirmation",
            "right_side_entry":"breakout close then retest/failed retest within two sessions; enter next open",
            "target":"TP1 at 1.2R","stop_target_same_bar":"stop first (conservative)",
            "slippage_bps_each_side":COST_BPS_PER_SIDE,
            "maximum_holding_sessions":MAX_HOLD_DAYS,\n            "analysis_horizon":"1-3 trading sessions; positions are force-closed by the third session",
            "chronological_holdout":"first 60% development sample; final 40% untouched chronological holdout",
            "price_basis":"unadjusted OHLC; short-horizon price movement only; no dividend analysis",
            "shorts":"hypothetical strategy research; no account short permission assumed",
            "minimum_trades_for_sample_available":30},
        "strategies":results,
        "limitations":["Daily bars cannot reveal intraday price path; stop-first resolves ambiguous bars conservatively.",
            "Daily bars cannot resolve intraday execution path; use intraday confirmation for live decisions.",
            "Two basis points of slippage per side is a fixed assumption, not a measured fill model.",
            "The holdout is one chronological split, not multiple market-regime walk-forward tests.",
            "Results are historical descriptive statistics, not future win probabilities."]}
