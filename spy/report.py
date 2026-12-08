"""Markdown report; user-facing clock is Singapore time."""
from datetime import datetime
from zoneinfo import ZoneInfo

SGT=ZoneInfo("Asia/Singapore")


def render(data, quality, analysis):
    q=data.get("reference_price",{})
    d=analysis.get("direction_weights_pct",{})
    lines=["# SPY 任务B市场分析报告",
        f"- 采集完成UTC：{data.get('collection_completed_at')}",
        f"- 报告时间新加坡：{datetime.now(SGT).isoformat()}",
        f"- 美股时段：{quality.get('session',{}).get('state')}",
        f"- 实时参考报价：{q.get('price')}；状态：{q.get('status')}；来源：{q.get('source')}",
        f"- 报价时间：{q.get('observed_at')}；年龄秒数：{q.get('age_seconds')}",
        f"- 数据质量：{quality.get('overall')}；提示：{'；'.join(quality.get('warnings',[])) or '无'}",
        "", "## 方向证据权重（不是胜率）",
        f"- 看多：{d.get('long','N/A')}%",
        f"- 看空：{d.get('short','N/A')}%",
        f"- 观望：{d.get('neutral','N/A')}%",
        "", "## 四策略相对权重（不是胜率、仓位或成交概率）"]
    weights=analysis.get("strategy_weights_pct")
    for key in ("left_pullback_long","right_breakout_long","left_rebound_short","right_breakdown_short"):
        x=analysis.get("strategies",{}).get(key,{})
        lines.append(f"- {key}：{weights.get(key,0) if weights else 'N/A'}%；状态：{x.get('status')}；评分：{x.get('strategy_score','N/A')}")
        if x.get("status")=="conditional":
            lines += [f"  - 入场：{x['entry_zone'][0]:.2f}–{x['entry_zone'][1]:.2f}",
                f"  - 止损：{x['stop_loss']:.2f}；TP1：{x['take_profit_1']:.2f}；TP2：{x['take_profit_2']:.2f}",
                f"  - TP1最差成交价：{x['tp1_worst_fill_r']:.2f}R；优先资格：{x['priority_eligible']}",
                f"  - 触发：{x['trigger']}；失效：{x['invalidation']}",
                f"  - 执行权限：{x['execution_permission']}"]
        else:
            lines.append(f"  - 原因：{x.get('reason','数据不足')}")
    lines += ["","## 执行边界",
        f"- 当前执行状态：{analysis.get('execution_state')}",
        "- 本程序只分析，不连接券商、不自动下单。",
        "- 做空默认只作观察，除非另行确认账户具备真实卖空权限。",
        "- 盘前、盘后和休市不作为正常时段执行信号。",
        "- 所有技术位使用未复权OHLC，未将复权收盘价混入技术结构。"]
    return "\n".join(lines)+"\n"
