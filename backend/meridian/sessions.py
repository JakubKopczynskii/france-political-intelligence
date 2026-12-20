"""Exchange sessions: which trading day first reflects a piece of news.

Only used when a source documents the time the news was first public (`first_public_time`, with a timezone, in
company_event_meta.yaml). Otherwise the event keeps the coarse `timing` label (pre_market / intraday / after_close) from
company_events.yaml and the metadata marks it `timing_basis: assumed`. No time of day is ever guessed here.

  NVDA, AAPL  NASDAQ    09:30-16:00 America/New_York (regular session; pre/after-hours are outside it)
  MBG.DE      Xetra     09:00-17:30 Europe/Berlin
Weekends and exchange holidays are handled by the price calendar itself (`equity.locate`): a timestamp that falls on a
non-trading day maps to the next trading day, and an after-close timestamp maps to the next session.
"""
from __future__ import annotations

from datetime import datetime, time
from zoneinfo import ZoneInfo

EXCHANGES = {
    "NVDA": ("NASDAQ", "America/New_York", time(9, 30), time(16, 0)),
    "AAPL": ("NASDAQ", "America/New_York", time(9, 30), time(16, 0)),
    "MBG.DE": ("Xetra", "Europe/Berlin", time(9, 0), time(17, 30)),
}


def classify(ticker: str, when: datetime) -> dict:
    """Where a timezone-aware timestamp falls in the local trading day: pre_market, intraday or after_close.

    Weekends are returned as 'non_trading_day'; the caller then moves to the next trading day. Holidays are not known
    here: the price calendar decides (the event day is the first date present in the price index)."""
    if when.tzinfo is None:
        raise ValueError("timestamp must carry a timezone")
    name, tz, open_, close = EXCHANGES[ticker]
    local = when.astimezone(ZoneInfo(tz))
    if local.weekday() >= 5:
        session = "non_trading_day"
    elif local.time() < open_:
        session = "pre_market"
    elif local.time() < close:
        session = "intraday"
    else:
        session = "after_close"
    return {"exchange": name, "local_time": local.isoformat(), "local_date": local.date().isoformat(), "session": session}


def timing_for(ticker: str, when: datetime) -> tuple[str, str]:
    """(event date, timing label) for `equity.locate`. Non-trading days become pre_market on that date, which the calendar
    then rolls forward to the next trading day."""
    c = classify(ticker, when)
    return c["local_date"], ("pre_market" if c["session"] == "non_trading_day" else c["session"])
