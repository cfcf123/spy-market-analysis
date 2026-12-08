"""Official-source US macro event calendar; exact times only where source publishes them."""
import re
import urllib.request
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from zoneinfo import ZoneInfo

ET=ZoneInfo("America/New_York")
SGT=ZoneInfo("Asia/Singapore")
BLS_ICS="https://www.bls.gov/schedule/news_release/bls.ics"
BEA_URL="https://www.bea.gov/news/schedule/full"
FED_URL="https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
MONTHS={m:i for i,m in enumerate(("January","February","March","April","May","June","July","August","September","October","November","December"),1)}


def _fetch(url):
    req=urllib.request.Request(url,headers={"User-Agent":"TaskB-SPY/1.0 (+official macro calendar reader)"})
    with urllib.request.urlopen(req,timeout=20) as r:
        body=r.read()
        modified=r.headers.get("Last-Modified")
        return body.decode("utf-8",errors="replace"),modified


def _parse_ics_datetime(line):
    if ":" not in line:
        return None
    value=line.split(":",1)[1].strip()
    if value.endswith("Z"):
        return datetime.strptime(value,"%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc).astimezone(ET)
    if "T" in value:
        return datetime.strptime(value,"%Y%m%dT%H%M%S").replace(tzinfo=ET)
    return datetime.strptime(value,"%Y%m%d").replace(tzinfo=ET)


def _bls_events(now):
    """Prefer the official BLS iCalendar; fall back to official month pages if ICS is blocked."""
    try:
        body,modified=_fetch(BLS_ICS)
        unfolded=re.sub(r"\\r?\\n[ \\t]", "", body)
        events=[]
        for block in unfolded.split("BEGIN:VEVENT")[1:]:
            block=block.split("END:VEVENT",1)[0]
            lines=block.splitlines()
            start_line=next((x for x in lines if x.startswith("DTSTART")),None)
            summary_line=next((x for x in lines if x.startswith("SUMMARY")),None)
            if not start_line or not summary_line:
                continue
            when=_parse_ics_datetime(start_line)
            title=summary_line.split(":",1)[-1].replace("\\\\,",",").replace("\\\\;",";")
            if not when or not re.search(r"Consumer Price Index|Employment Situation|Producer Price Index|Job Openings and Labor Turnover|Productivity and Costs|Employment Cost Index|Import and Export Price Indexes",title,re.I):
                continue
            kind=("CPI" if re.search("Consumer Price Index",title,re.I) else
                  "Employment" if re.search("Employment Situation",title,re.I) else
                  "PPI" if re.search("Producer Price Index",title,re.I) else
                  "JOLTS" if re.search("Job Openings",title,re.I) else
                  "Productivity" if re.search("Productivity",title,re.I) else "ECI" if re.search("Employment Cost Index",title,re.I) else "ImportExportPrices")
            events.append({"event":kind,"title":title,"source":"BLS","source_url":BLS_ICS,
                "scheduled_at_et":when.isoformat(),"time_precision":"exact","impact":"medium" if kind=="ImportExportPrices" else "high"})
        return {"status":"ok","source":"BLS official iCalendar","source_url":BLS_ICS,
            "source_last_modified":modified,"events":events}
    except Exception as ics_error:
        events=[]; pages=[]; errors=[f"BLS iCalendar unavailable: {type(ics_error).__name__}: {ics_error}"]
        months=[(now.year,now.month)]
        next_month=1 if now.month==12 else now.month+1
        next_year=now.year+1 if now.month==12 else now.year
        months.append((next_year,next_month))
        for year,month in months:
            url=f"https://blsmon1.bls.gov/schedule/{year}/{month:02d}_sched_list.htm"
            try:
                html,modified=_fetch(url)
                parser=_Rows(); parser.feed(html)
                pages.append({"url":url,"last_modified":modified})
                for row in parser.rows:
                    joined=" ".join(row)
                    match=re.search(r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),\s*(20\d{2})\s+(\d{1,2}:\d{2})\s*([AP]M)",joined,re.I)
                    if not match:
                        continue
                    title=joined[match.end():].strip(" |")
                    if not re.search(r"Consumer Price Index|Employment Situation|Producer Price Index|Job Openings and Labor Turnover|Productivity and Costs|Employment Cost Index",title,re.I):
                        continue
                    mon,day,yr,clock,ap=match.groups()
                    hour,minute=map(int,clock.split(":")); hour=(hour%12)+(12 if ap.upper()=="PM" else 0)
                    when=datetime(int(yr),MONTHS[mon.title()],int(day),hour,minute,tzinfo=ET)
                    kind=("CPI" if re.search("Consumer Price Index",title,re.I) else
                          "Employment" if re.search("Employment Situation",title,re.I) else
                          "PPI" if re.search("Producer Price Index",title,re.I) else
                          "JOLTS" if re.search("Job Openings",title,re.I) else
                          "Productivity" if re.search("Productivity",title,re.I) else "ECI" if re.search("Employment Cost Index",title,re.I) else "ImportExportPrices")
                    events.append({"event":kind,"title":title,"source":"BLS","source_url":url,
                        "scheduled_at_et":when.isoformat(),"time_precision":"exact","impact":"medium" if kind=="ImportExportPrices" else "high"})
            except Exception as exc:
                errors.append(f"{url}: {type(exc).__name__}: {exc}")
        return {"status":("partial" if errors else "ok") if pages else "unavailable","source":"BLS official monthly release schedule",
            "source_url":"https://www.bls.gov/schedule/2026/","pages":pages,"errors":errors,"events":events}


class _Rows(HTMLParser):
    def __init__(self):
        super().__init__(); self.rows=[]; self.row=None; self.cell=None
    def handle_starttag(self,tag,attrs):
        if tag=="tr": self.row=[]
        elif tag in ("td","th") and self.row is not None: self.cell=[]
    def handle_data(self,data):
        if self.cell is not None: self.cell.append(data)
    def handle_endtag(self,tag):
        if tag in ("td","th") and self.cell is not None:
            self.row.append(" ".join("".join(self.cell).split())); self.cell=None
        elif tag=="tr" and self.row is not None:
            self.rows.append(self.row); self.row=None


def _bea_events(now):
    body,modified=_fetch(BEA_URL)
    parser=_Rows(); parser.feed(body)
    events=[]
    for row in parser.rows:
        joined=" | ".join(row)
        if not re.search(r"GDP|Personal Income and Outlays|International Trade in Goods and Services",joined,re.I):
            continue
        match=re.search(r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2})(?:,\s*(20\d{2}))?\b",joined)
        if not match:
            continue
        month,day,year=match.groups()
        year=int(year) if year else now.year
        if not match.group(3) and (year,MONTHS[month],int(day)) < (now.year,now.month,now.day):
            year+=1
        tm=re.search(r"\b(\d{1,2}:\d{2})\s*([AP]M)\b",joined,re.I)
        when=None
        if tm:
            hour,minute=map(int,tm.group(1).split(":"))
            ap=tm.group(2).upper()
            hour=(hour%12)+(12 if ap=="PM" else 0)
            when=datetime(year,MONTHS[month],int(day),hour,minute,tzinfo=ET)
        title=next((x for x in row if re.search(r"GDP|Personal Income and Outlays|International Trade in Goods and Services",x,re.I)),joined)
        kind="PCE" if re.search("Personal Income and Outlays",title,re.I) else "GDP" if re.search("GDP",title,re.I) else "Trade"
        events.append({"event":kind,"title":title,"source":"BEA","source_url":BEA_URL,
            "scheduled_at_et":when.isoformat() if when else datetime(year,MONTHS[month],int(day),tzinfo=ET).isoformat(),
            "time_precision":"exact" if when else "date_only","impact":"high" if kind in ("PCE","GDP") else "medium"})
    return {"status":"ok","source":"BEA official release schedule","source_url":BEA_URL,
        "source_last_modified":modified,"events":events}


def _fed_events(now):
    body,modified=_fetch(FED_URL)
    text=re.sub(r"<[^>]+>"," ",body)
    text=re.sub(r"\s+"," ",text)
    section=re.search(r"2026 FOMC Meetings(.*?)(?:2025 FOMC Meetings|2025\s)",text,re.I)
    if not section:
        section=re.search(r"2027 FOMC Meetings(.*?)(?:2026 FOMC Meetings|2026\s)",text,re.I)
    if not section:
        return {"status":"unavailable","source":"Federal Reserve FOMC calendar","source_url":FED_URL,
            "error":"Could not isolate current-year FOMC meeting dates from official page.","events":[]}
    year=now.year if f"{now.year} FOMC Meetings" in text else now.year+1
    events=[]
    for m in re.finditer(r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2})\s*[-–]\s*(\d{1,2})\s*(\*)?",section.group(1),re.I):
        month=m.group(1).title(); day=int(m.group(3))
        dt=datetime(year,MONTHS[month],day,tzinfo=ET)
        if dt.date() < now.astimezone(ET).date():
            continue
        events.append({"event":"FOMC","title":f"FOMC meeting / policy decision window ({month} {m.group(2)}-{day})",
            "source":"Federal Reserve","source_url":FED_URL,"scheduled_at_et":dt.isoformat(),
            "time_precision":"date_only","impact":"high",
            "note":"Official calendar lists meeting dates, not a precise release time; do not infer a 14:00 ET timestamp."})
    return {"status":"ok","source":"Federal Reserve official FOMC calendar","source_url":FED_URL,
        "source_last_modified":modified,"events":events}


def _decorate(event,now):
    dt=datetime.fromisoformat(event["scheduled_at_et"])
    if dt.tzinfo is None: dt=dt.replace(tzinfo=ET)
    event["scheduled_at_sgt"]=dt.astimezone(SGT).isoformat()
    event["scheduled_date_sgt"]=dt.astimezone(SGT).date().isoformat()
    delta=(dt.astimezone(timezone.utc)-now).total_seconds()
    if event["time_precision"]=="date_only":
        event["alert_state"]="date_only_watch"
    elif delta < -300:
        event["alert_state"]="released_or_passed_over_5m"
    elif delta <= 86400:
        event["alert_state"]="pre_event_warning"
    else:
        event["alert_state"]="scheduled"
    event["seconds_until_event"]=round(delta)
    return event


def collect_macro_events(days_ahead=14,now=None):
    now=now or datetime.now(timezone.utc)
    source_results=[]
    for fn in (lambda:_bls_events(now),lambda:_bea_events(now),lambda:_fed_events(now)):
        try: source_results.append(fn())
        except Exception as exc:
            source_results.append({"status":"unavailable","source":"official calendar adapter",
                "events":[],"error":f"{type(exc).__name__}: {exc}"})
    cutoff=now+timedelta(days=days_ahead)
    events=[]
    for source in source_results:
        for event in source.get("events",[]):
            dt=datetime.fromisoformat(event["scheduled_at_et"])
            if dt.tzinfo is None: dt=dt.replace(tzinfo=ET)
            if now-timedelta(minutes=5) <= dt.astimezone(timezone.utc) <= cutoff:
                events.append(_decorate(dict(event),now))
    events.sort(key=lambda x:x["scheduled_at_et"])
    return {"schema_version":"task-b-macro-v1","generated_at":now.isoformat(),
        "window_days":days_ahead,"sources":source_results,"events":events,
        "limitations":["Only official BLS, BEA and Federal Reserve schedules are included.",
            "FOMC dates are date-only unless the official source provides an exact time.",
            "Calendar dates may be revised by agencies; verify the source before trading.",
            "Forecasts, consensus estimates and actual-release surprises are not supplied."]}
