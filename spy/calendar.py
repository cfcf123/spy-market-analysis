"""NYSE calendar helpers; fail closed if calendar data is unavailable."""
from datetime import datetime, timezone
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
    session = session_for_date(now.astimezone(ET).date())
    if not session:
        state = "closed_or_holiday"
        regular = False
    else:
        op, cl = datetime.fromisoformat(session["open_utc"]), datetime.fromisoformat(session["close_utc"])
        regular = op <= now.astimezone(timezone.utc) <= cl
        state = "regular" if regular else ("pre_market" if now < op else "after_hours")
    result = {"is_session": bool(session), "is_regular": regular, "state": state,
              "now_utc": now.astimezone(timezone.utc).isoformat(), "session": session}
    if session:
        result["open_sgt"] = op.astimezone(SGT).isoformat()
        result["close_sgt"] = cl.astimezone(SGT).isoformat()
    return result
