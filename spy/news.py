"""Short-horizon SPY news monitor using Google News RSS discovery.

Headlines are evidence, not trade signals. Publisher, timestamp and source URL are
retained; uncertain or unverified reports are never promoted to confirmed facts.
"""
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from html import unescape

QUERIES = (
    ("SPY_S&P500", '(SPY OR "S&P 500" OR Wall Street)'),
    ("FED_RATES", '(Federal Reserve OR Fed OR FOMC OR interest rates OR Powell)'),
    ("US_MACRO", '(CPI OR PCE OR payrolls OR jobs report OR GDP OR Treasury yields)'),
    ("POLICY_TRADE", '(tariffs OR trade policy OR fiscal policy OR government shutdown OR regulation)'),
    ("RISK_SHOCKS", '(geopolitical OR oil prices OR banking stress OR credit markets)'),
)
BASE = "https://news.google.com/rss/search"
SGT = __import__("zoneinfo").ZoneInfo("Asia/Singapore")
ET = __import__("zoneinfo").ZoneInfo("America/New_York")


def _fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 TaskB-SPY/1.0", "Accept": "application/rss+xml, application/xml"})
    with urllib.request.urlopen(request, timeout=15) as response:
        return response.read()


def _clean(value):
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", value or ""))).strip()


def _impact(title, summary):
    text = (title + " " + summary).lower()
    high = ("federal reserve", "fomc", "powell", "cpi", "pce", "payroll", "jobs report",
            "tariff", "sanction", "war ", "military strike", "shutdown", "default",
            "emergency", "rate decision", "interest rate")
    medium = ("gdp", "retail sales", "jobless claims", "treasury yield", "oil price",
              "earnings", "guidance", "inflation", "bank", "credit")
    if any(term in text for term in high):
        return "high"
    if any(term in text for term in medium):
        return "medium"
    return "low"


def collect_news(now=None, hours_back=72, max_items=40):
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=hours_back)
    events, sources, seen = [], [], set()
    for category, query in QUERIES:
        params = urllib.parse.urlencode({"q": query + " when:3d", "hl": "en-US", "gl": "US", "ceid": "US:en"})
        url = BASE + "?" + params
        try:
            root = ET.fromstring(_fetch(url))
            count = 0
            for item in root.findall("./channel/item"):
                title = _clean(item.findtext("title"))
                link = (item.findtext("link") or "").strip()
                published_raw = item.findtext("pubDate")
                summary = _clean(item.findtext("description"))
                if not title or not link or not published_raw:
                    continue
                try:
                    published = parsedate_to_datetime(published_raw).astimezone(timezone.utc)
                except (TypeError, ValueError, OverflowError):
                    continue
                if published < cutoff or published > now + timedelta(minutes=10) or link in seen:
                    continue
                seen.add(link)
                source_node = item.find("source")
                publisher = _clean(source_node.text if source_node is not None else "")
                events.append({
                    "category": category, "title": title, "summary": summary[:600],
                    "publisher": publisher or "publisher_not_identified", "url": link,
                    "published_at_utc": published.isoformat(),
                    "published_at_sgt": published.astimezone(SGT).isoformat(),
                    "age_hours": round((now-published).total_seconds()/3600, 1),
                    "potential_impact": _impact(title, summary),
                    "verification": "headline_only_requires_primary_source_check",
                })
                count += 1
            sources.append({"category": category, "status": "ok", "url": url, "items": count})
        except Exception as exc:
            sources.append({"category": category, "status": "unavailable",
                            "url": url, "error": f"{type(exc).__name__}: {exc}"})
    events.sort(key=lambda x: ({"high": 0, "medium": 1, "low": 2}[x["potential_impact"]], -datetime.fromisoformat(x["published_at_utc"]).timestamp()))
    return {
        "schema_version": "task-b-news-v1", "generated_at_utc": now.isoformat(),
        "window_hours": hours_back, "status": "ok" if events else "unavailable",
        "items": events[:max_items], "sources": sources,
        "limitations": [
            "Google News RSS is a discovery layer, not a primary source or a guarantee of completeness.",
            "Headlines and snippets are not treated as verified facts; confirm material claims at the linked publisher or official source.",
            "Impact labels are keyword-based triage, not a prediction of price direction.",
            "News timestamps may reflect publisher updates; duplicates are removed by article URL.",
        ],
    }
