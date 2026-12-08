import json
from pathlib import Path
from spy.collector import collect
from spy.validator import validate
from spy.decision_engine import analyze
from spy.report import render

OUT=Path("output")


def main():
    OUT.mkdir(exist_ok=True)
    data=collect()
    quality=validate(data)
    analysis=analyze(data,quality)
    (OUT/"spy-market-data.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
    (OUT/"spy-data-quality.json").write_text(json.dumps(quality,ensure_ascii=False,indent=2),encoding="utf-8")
    (OUT/"spy-trade-analysis.json").write_text(json.dumps(analysis,ensure_ascii=False,indent=2),encoding="utf-8")
    (OUT/"spy-report.md").write_text(render(data,quality,analysis),encoding="utf-8")
    print(render(data,quality,analysis))


if __name__=="__main__":
    main()
