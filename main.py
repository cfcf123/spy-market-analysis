import json
from pathlib import Path
from spy.collector import collect
from spy.context import collect_context
from spy.backtest import run_backtests
from spy.validation import run_validation
from spy.macro_calendar import collect_macro_events
from spy.validator import validate
from spy.decision_engine import analyze
from spy.report import render
from spy.news import collect_news

OUT=Path("output")


def _write(name,value):
    (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding="utf-8")


def main():
    OUT.mkdir(exist_ok=True)
    data=collect()
    quality=validate(data)
    analysis=analyze(data,quality)
    context=collect_context()
    macro=collect_macro_events(days_ahead=3)
    news=collect_news(hours_back=72)
    candles=data.get("timeframes",{}).get("1d",{}).get("candles",[])
    backtest=run_backtests(candles)
    validation=run_validation(candles)
    _write("spy-market-data.json",data)
    _write("spy-data-quality.json",quality)
    _write("spy-trade-analysis.json",analysis)
    _write("spy-market-context.json",context)
    _write("spy-macro-events.json",macro)
    _write("spy-news.json",news)
    _write("spy-backtest.json",backtest)
    _write("spy-validation.json",validation)
    report=render(data,quality,analysis,context,macro,backtest,validation,news)
    (OUT/"spy-report.md").write_text(report,encoding="utf-8")
    print(report)


if __name__=="__main__":
    main()
