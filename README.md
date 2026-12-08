# SPY Market Analysis — Task B

独立、只读的 SPY 分析仓库，与任务A隔离。

## 固定规则
- 标的：SPY（SPDR S&P 500 ETF Trust）。
- 多空双向分析；做空默认是观察信号，除非账户确认有真实卖空权限。
- 以美股正常交易时段为主要决策时段；盘前、盘后和休市仅作观察。
- 仅用户手动触发；无 cron、定时任务、watchdog、券商连接或自动下单。
- 方向权重与四策略权重分开；权重不是胜率、仓位或成交概率。
- TP1按整个入场区间最差成交价计算，至少1R才有优先资格。
- 技术位使用未复权OHLC；复权收盘价只保留作元数据，不混合计算。

## 数据源
第一阶段使用无需密钥的 Yahoo Finance chart 公共接口。保留报价时间、数据源、交易时段、时区、复权口径和采集时间。报价缺失或过期时，不以K线收盘价冒充实时价，并关闭即时执行状态。

## 第二阶段数据模块
- 跨市场背景：QQQ、VIX、美国10年期收益率代理（^TNX）、美元指数代理（DX-Y.NYB），只使用已完成日线作背景，不当作实时执行报价。
- 宏观日历：BLS官方iCalendar、BEA官方发布日程、美联储FOMC官方日历；所有可确认时间转换为新加坡时间。
- FOMC官方页面只给会议日期而未给精确发布时间时，保留日期级预警，不猜测14:00 ET。
- 市场宽度暂未接入可信数据源，报告明确标记not_implemented。

## 历史验证
- SPY日线历史窗口扩展至约5年。
- 四策略独立回测：收盘确认后下一交易日开盘进场；TP1按1.2R；同日止损/止盈冲突按止损先触发处理。
- 固定双边滑点假设各2bp；未复权OHLC，不计股息；报告明确样本数、胜率、每笔期望R、Profit Factor和最大回撤。
- 30笔以下标记low_sample；历史回测不等于未来胜率，也不直接改变策略权重。

## 运行
Python 3.11+
pip install -r requirements.txt
python -m unittest discover -s tests -v
python main.py

## GitHub Actions
无定时触发。仅 manual-trigger.txt 的 push 或 Actions 页面手动 workflow_dispatch 可运行；普通代码提交不会触发采集。

本项目只生成分析和条件点位，不连接券商、不提交订单，也不构成投资建议。Yahoo Finance 是非官方公共接口，可能延迟、限流或变更。
