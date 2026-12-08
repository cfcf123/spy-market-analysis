"""NYSE calendar helpers with separate regular, pre/post-market and overnight states."""
from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
SGT = ZoneInfo("Asia/Singapore")


def _cal():
    try:
        import exchange_calendars as xcals
        return xcals.get_calendar("XNYS")
    except Exception as exc:
        raise RuntimeError(f"XNYS calendar unavailable: {exc}") from exc


def session_for_date(day):
    label = day.isoformat()
    try:
        row = _cal().schedule.loc[label]
    except KeyError:
        return None
    return {"session_date": label,
        "open_utc": row["open"].to_pydatetime().astimezone(timezone.utc).isoformat(),
        "close_utc": row["close"].to_pydatetime().astimezone(timezone.utc).isoformat()}


def session_state(now=None):
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    local = now.astimezone(ET)
    session = session_for_date(local.date())
    regular = False
    if not session:
        state = "closed_or_holiday"
        op = cl = None
    else:
        op, cl = datetime.fromisoformat(session["open_utc"]), datetime.fromisoformat(session["close_utc"])
        utc_now = now.astimezone(timezone.utc)
        if op <= utc_now <= cl:
            state, regular = "regular", True
        elif local.time() < time(4, 0) or local.time() >= time(20, 0):
            state = "overnight_closed"
        elif utc_now < op:
            state = "pre_market"
        else:
            state = "after_hours"
    result = {"is_session": bool(session), "is_regular": regular, "state": state,
        "now_utc": now.astimezone(timezone.utc).isoformat(), "session": session}
    if session:
        result["open_sgt"] = op.astimezone(SGT).isoformat()
        result["close_sgt"] = cl.astimezone(SGT).isoformat()
    return result
