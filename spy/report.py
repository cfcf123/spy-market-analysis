"""Markdown report; all user-facing event times are Singapore time."""
from datetime import datetime
from zoneinfo import ZoneInfo

SGT=ZoneInfo("Asia/Singapore")


def render(data, quality, analysis, context=None, macro=None, backtest=None, validation=None, news=None):
    context=context or {"instruments":{},"breadth":{"status":"not_implemented"}}
    macro=macro or {"events":[],"sources":[]}
    backtest=backtest or {"status":"not_run","strategies":{}}
    validation=validation or {"status":"not_run"}
    news=news or {"status":"not_run","items":[],"sources":[]}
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
    lines += ["", "## 跨市场背景（已完成日线，仅作背景，不是实时执行报价）"]
    for key in ("QQQ","VIX","US10Y","DXY"):
        item=context.get("instruments",{}).get(key,{})
        if item.get("status")=="ok":
            lines.append(f"- {key}（{item.get('label')}）：{item.get('close')}；前收 {item.get('previous_close')}；日变动 {item.get('change_pct')}%；新鲜度 {item.get('freshness')}；数据年龄 {item.get('data_age_seconds')}秒；数据时间 {item.get('latest_completed_session')} UTC；来源 {item.get('source')}")
        else:
            lines.append(f"- {key}：不可用；{item.get('error','数据源未返回有效数据')}")
    breadth=context.get("breadth",{})
    lines.append(f"- 市场宽度：{breadth.get('status')}；{breadth.get('reason','')}")
    lines += ["", "## 未来14天宏观事件（官方日历；新加坡时间）"]
    if macro.get("events"):
        for event in macro["events"]:
            time_text=(event.get("scheduled_date_sgt","日期待核实")+"（日期级，无精确发布时间）") if event.get("time_precision")=="date_only" else event.get("scheduled_at_sgt","日期待核实")
            precision=event.get("time_precision")
            alert=event.get("alert_state")
            extra="；官方页面未提供精确发布时间，不能按分钟预警" if precision=="date_only" else ""
            lines.append(f"- {time_text}｜{event.get('event')}｜{event.get('title')}｜来源：{event.get('source')}｜状态：{alert}{extra}")
    else:
        lines.append("- 当前窗口内未检出已确认事件，或官方日历源不可用；请查看下方数据源状态。")
    for source in macro.get("sources",[]):
        lines.append(f"- 日历源状态：{source.get('source')} = {source.get('status')}" + (f"；错误：{source.get('error')}" if source.get("error") else ""))
        for issue in source.get("errors",[]):
            lines.append(f"  - 来源提示：{issue}")
    lines += ["", "## 近72小时消息面扫描（新闻线索；新加坡时间）"]
    lines.append(f"- 消息扫描状态：{news.get('status')}；窗口：最近{news.get('window_hours',72)}小时；条目：{len(news.get('items',[]))}条")
    if news.get("items"):
        for item in news["items"]:
            lines.append(f"- [{item.get('potential_impact')}] {item.get('published_at_sgt')}｜{item.get('category')}｜{item.get('title')}｜{item.get('publisher')}｜{item.get('url')}")
            if item.get("summary"):
                lines.append(f"  - 摘要：{item.get('summary')}")
            lines.append("  - 核验状态：仅标题/摘要线索，重大消息需点开原文或官方来源核验；影响等级不代表涨跌方向。")
    else:
        lines.append("- 当前未取得可用的近期新闻条目；不可将其解释为没有重大消息。")
    for source in news.get("sources",[]):
        lines.append(f"- 新闻源 {source.get('category')}：{source.get('status')}；抓取条数：{source.get('items',0)}")
    for limitation in news.get("limitations",[]):
        lines.append(f"- 消息面限制：{limitation}")
    lines += ["", "## 四策略历史验证（SPY日线；不是未来胜率）"]
    if backtest.get("status")=="ok":
        lines.append(f"- 回测区间：{backtest.get('start_date')} 至 {backtest.get('end_date')}；日线样本 {backtest.get('candle_count')} 根")
        for key in ("left_pullback_long","right_breakout_long","left_rebound_short","right_breakdown_short"):
            item=backtest.get("strategies",{}).get(key,{})
            m=item.get("metrics",{})
            if m.get("trade_count",0):
                h=item.get("holdout_metrics",{})
                lines.append(f"- {key}：全样本 {m.get('trade_count')} 笔；胜率 {m.get('win_rate_pct')}%；每笔期望 {m.get('expectancy_r')}R；PF {m.get('profit_factor')}；最大回撤 {m.get('max_drawdown_r')}R；累计 {m.get('cumulative_r')}R；样本 {m.get('status')}。末40%留出样本：{h.get('trade_count',0)}笔，期望 {h.get('expectancy_r','N/A')}R，PF {h.get('profit_factor','N/A')}，样本 {h.get('status')}")
            else:
                lines.append(f"- {key}：无有效交易样本")
        lines.append("- 回测规则：左侧反转确认后下一交易日开盘；右侧突破收盘后须在2个交易日内回踩/反抽确认，再下一交易日开盘；TP1=1.2R；同K线止损/止盈同时触及时按止损先发生处理。")
        lines.append("- 回测使用未复权OHLC；每边假设2bp滑点；持仓最多3个交易日，第三个交易日强制退出。该模块仅研究1～3日价格波动，不分析分红。")
        for limitation in backtest.get("limitations",[]):
            lines.append(f"- 限制：{limitation}")
    else:
        lines.append(f"- 回测状态：{backtest.get('status')}；有效日线样本：{backtest.get('candle_count','N/A')}")
    lines += ["", "## 滚动样本外验证与成本敏感性（1～3日持仓约束）"]
    if validation.get("status") == "ok":
        lines.append(f"- 验证日线样本：{validation.get('candle_count')}根；初始开发样本后分为{len(validation.get('walk_forward', []))}个连续测试窗口。")
        for fold in validation.get("walk_forward", []):
            lines.append(f"- 窗口{fold.get('fold')}：{fold.get('test_start')} 至 {fold.get('test_end')}；{fold.get('bar_count')}根")
            for key, result in fold.get("strategies", {}).items():
                metrics = result.get("metrics", result)
                lines.append(f"  - {key}：{metrics.get('trade_count', 0)}笔；期望 {metrics.get('expectancy_r', 'N/A')}R；PF {metrics.get('profit_factor', 'N/A')}；样本 {metrics.get('status', 'N/A')}")
        coverage = validation.get("regime_coverage", {})
        lines.append(f"- 市场状态分类：{coverage.get('regime_definition')}；分类日期 {coverage.get('classified_signal_dates')}；未来数据泄漏：{coverage.get('lookahead')}")
        lines.append("- 市场状态分层（全样本描述性统计，不是独立样本外验证）：")
        for key, regimes in validation.get("regime_analysis", {}).items():
            for regime, metrics in regimes.items():
                if regime == "unclassified" or metrics.get("trade_count", 0):
                    lines.append(f"  - {key} / {regime}：{metrics.get('trade_count', 0)}笔；期望 {metrics.get('expectancy_r', 'N/A')}R；PF {metrics.get('profit_factor', 'N/A')}；样本 {metrics.get('status', 'N/A')}")
        for key, scenarios in validation.get("cost_sensitivity", {}).items():
            vals = "；".join(f"{cost}: {m.get('expectancy_r', 'N/A')}R / PF {m.get('profit_factor', 'N/A')} / {m.get('trade_count', 0)}笔" for cost, m in scenarios.items())
            lines.append(f"- 成本敏感性 {key}（每边）：{vals}")
        for limitation in validation.get("limitations", []):
            lines.append(f"- 验证限制：{limitation}")
    else:
        lines.append(f"- 验证状态：{validation.get('status')}；样本：{validation.get('candle_count', 'N/A')}")
    lines += ["", "## 执行边界",
        "- 交易研究周期：1～3个交易日；技术判断优先采用1小时与15分钟数据，日线只作背景.",
        f"- 当前执行状态：{analysis.get('execution_state')}",
        "- 本程序只作人工分析，不连接券商、不自动下单。",
        "- 做空默认只作观察，除非另行确认账户具备真实卖空权限。",
        "- 盘前、盘后和休市不作为正常时段执行信号。",
        "- 所有技术位使用未复权OHLC，未将复权收盘价混入技术结构。",
        "- Yahoo Finance 为非官方公共行情接口，数据可能延迟、限流或变更。",
        "- 宏观日历以BLS、BEA、美联储官方发布日程为准；官方可能临时调整。"]
    return "\n".join(lines)+"\n"
