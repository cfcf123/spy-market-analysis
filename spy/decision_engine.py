"""SPY direction evidence and four independent conditional setup scores."""
from .indicators import calculate

TFS=("1M","1w","1d","1h","15m")
WEIGHTS={"1M":0.0,"1w":.05,"1d":.15,"1h":.35,"15m":.45}
KEYS=("left_pullback_long","right_breakout_long","left_rebound_short","right_breakdown_short")


def _evidence(candles):
    m=calculate(candles)
    if m.get("status")!="ok":
        return None
    score=0.0
    for a,b,w in ((m["last_close"],m["ema20"],.25),(m["ema20"],m["ema50"],.25),
                  (m["ema50"],m["ema200"],.20),(m["macd"],m["macd_signal9"],.15)):
        if a is not None and b is not None:
            score+=(1 if a>b else -1 if a<b else 0)*w
    r=m.get("rsi14")
    if r is not None:
        score+=.15 if r>=58 else -.15 if r<=42 else 0
    return max(-1,min(1,score)),m


def _worst_r(zone,stop,target,side):
    ratios=[]
    for fill in zone:
        risk=fill-stop if side=="long" else stop-fill
        reward=target-fill if side=="long" else fill-target
        if risk<=0 or reward<=0:
            return None
        ratios.append(reward/risk)
    return min(ratios)


def _candidate(score,zone,stop,tp1,tp2,side,trigger,invalidation,permission):
    r1=_worst_r(zone,stop,tp1,side)
    r2=_worst_r(zone,stop,tp2,side)
    if r1 is None or r2 is None:
        return {"status":"unavailable","reason":"Invalid entry/stop/target geometry"}
    return {"status":"conditional","strategy_score":round(score,1),
        "entry_zone":[round(x,2) for x in zone],"stop_loss":round(stop,2),
        "take_profit_1":round(tp1,2),"take_profit_2":round(tp2,2),
        "tp1_worst_fill_r":round(r1,2),"tp2_worst_fill_r":round(r2,2),
        "priority_eligible":r1>=1.0,
        "signal_grade":"A" if score>=80 and r1>=1 else "B" if score>=70 and r1>=1 else "C/observe",
        "side":side,"trigger":trigger,"invalidation":invalidation,
        "execution_permission":permission,"note":"Conditional analysis only; no order is submitted."}


def analyze(data,quality):
    frames=data.get("timeframes",{})
    ref=data.get("reference_price",{})
    quality_frames=quality.get("symbols",{}).get("SPY",{}).get("timeframes",{})
    usable={tf:quality_frames.get(tf,{}).get("status")=="usable" for tf in TFS}
    evidence={}
    for tf in TFS:
        block=frames.get(tf,{})
        # Critical gate: never score a timeframe that the validator rejected as stale/insufficient.
        if usable[tf] and block.get("status")=="ok":
            item=_evidence(block.get("candles",[]))
            if item:
                evidence[tf]={"score":item[0],"indicators":item[1]}
    available=[(evidence[k]["score"],WEIGHTS[k]) for k in evidence if WEIGHTS[k]>0]
    coverage=sum(w for _,w in available)
    raw=sum(s*w for s,w in available)/coverage if coverage else 0
    spread=max((s for s,_ in available),default=0)-min((s for s,_ in available),default=0) if available else 1
    confidence=max(0,min(1,coverage*(1-min(.65,spread*.45))))
    bull,bear=max(0,raw)*confidence,max(0,-raw)*confidence
    neutral=max(.05,1-bull-bear)
    total=bull+bear+neutral
    directions={"long":round(100*bull/total,1),"short":round(100*bear/total,1),"neutral":round(100*neutral/total,1)}
    daily=frames.get("1d",{}).get("candles",[]) if usable["1d"] else []
    if not daily:
        return {"symbol":"SPY","status":"insufficient_valid_daily_data","direction_weights_pct":directions,
            "strategy_weights_pct":None,"strategies":{},"execution_state":"data_unavailable",
            "excluded_timeframes":[tf for tf in TFS if not usable[tf]]}
    price=float(ref["price"]) if isinstance(ref.get("price"),(int,float)) else float(daily[-1]["close"])
    live=bool(ref.get("execution_allowed")) and bool(quality.get("session",{}).get("is_regular"))
    h1_valid=usable["1h"] and len(frames.get("1h",{}).get("candles",[]))>=20
    h1=frames.get("1h",{}).get("candles",[]) if h1_valid else []
    structure_tf="1h" if h1_valid else "1d"
    structure=h1[-24:] if h1_valid else daily[-3:]
    trigger_tf="15m" if usable["15m"] else "1h" if h1_valid else "1d"
    m=evidence.get("1h",{}).get("indicators") or evidence.get("1d",{}).get("indicators",{})
    atr=m.get("atr14")
    if not atr or atr<=0:
        return {"symbol":"SPY","status":"insufficient_atr","direction_weights_pct":directions,
            "strategy_weights_pct":None,"strategies":{},"execution_state":"data_unavailable"}
    hi=max(float(x["high"]) for x in structure)
    lo=min(float(x["low"]) for x in structure)
    short_permission="observation_only_unless_account_short_permission_confirmed"
    permission_long="manual_only" if live else "observe_only_outside_regular_session_or_no_fresh_quote"
    setups={}
    zone=[lo-.05*atr,lo+.15*atr]
    if price-zone[1]>=.5*atr:
        stop=lo-.65*atr
        risk=zone[1]-stop
        setups[KEYS[0]]=_candidate(60+max(0,raw)*15,zone,stop,
            zone[1]+max(1.2*risk,.8*atr),zone[1]+max(2*risk,1.5*atr),"long",
            f"进入支撑区后等待{trigger_tf}收盘止跌/收复结构确认，不因触价自动成交",
            "收盘有效跌破结构低点及止损位",permission_long)
    else:
        setups[KEYS[0]]={"status":"unavailable","reason":"支撑区距离现价不足0.5 ATR"}
    zone=[hi-.10*atr,hi+.05*atr]
    stop=hi-.45*atr
    risk=zone[1]-stop
    setups[KEYS[1]]=_candidate(62+max(0,raw)*18,zone,stop,
        zone[1]+max(1.2*risk,.8*atr),zone[1]+max(2*risk,1.5*atr),"long",
        f"{trigger_tf}收盘有效突破近20根结构高点，随后回踩至原高点附近并收盘守稳，再考虑进场",
        "收盘重新跌回原结构区间并破坏突破位",permission_long)
    zone=[hi-.15*atr,hi+.05*atr]
    if zone[0]-price>=.5*atr:
        stop=hi+.65*atr
        risk=stop-zone[0]
        setups[KEYS[2]]=_candidate(60+max(0,-raw)*15,zone,stop,
            zone[0]-max(1.2*risk,.8*atr),zone[0]-max(2*risk,1.5*atr),"short",
            f"进入压力区后等待{trigger_tf}收盘受阻/跌回压力区下方确认",
            "收盘有效站上结构高点及止损位",short_permission)
    else:
        setups[KEYS[2]]={"status":"unavailable","reason":"压力区距离现价不足0.5 ATR"}
    zone=[lo-.05*atr,lo+.10*atr]
    stop=lo+.45*atr
    risk=stop-zone[1]
    setups[KEYS[3]]=_candidate(62+max(0,-raw)*18,zone,stop,
        zone[0]-max(1.2*risk,.8*atr),zone[0]-max(2*risk,1.5*atr),"short",
        f"{trigger_tf}收盘有效跌破近20根结构低点，等待反抽至原低点附近受阻、收盘无法站回，再考虑进场",
        "收盘重新站回原结构区间并突破失效位",short_permission)
    eligible={k:v for k,v in setups.items() if v.get("status")=="conditional" and v.get("priority_eligible")}
    if eligible:
        denominator=sum(max(1,float(v["strategy_score"])) for v in eligible.values())
        weights={k:round(max(1,float(eligible[k]["strategy_score"]))/denominator*100,1) if k in eligible else 0.0 for k in KEYS}
        last=list(eligible)[-1]
        weights[last]=round(weights[last]+100-sum(weights.values()),1)
    else:
        weights=None
    return {"symbol":"SPY","status":"ok","reference_price":ref.get("price"),
        "analytical_reference_price":round(price,2),"direction_weights_pct":directions,
        "strategy_weights_pct":weights,"strategies":setups,
        "execution_state":"manual_review_required" if live else "observe_only",
        "coverage_pct":round(coverage*100,1),"timeframe_evidence":evidence,
        "excluded_timeframes":[tf for tf in TFS if not usable[tf]],
        "market_structure":{"timeframe":structure_tf,"recent_high":round(hi,2),
            "recent_low":round(lo,2),"atr14":round(atr,4)},
        "risk_policy":{"tp1_worst_fill_minimum_r":1.0,
            "strategy_weights_are_relative_priority_not_win_probability":True,
            "short_execution_permission":short_permission}}
