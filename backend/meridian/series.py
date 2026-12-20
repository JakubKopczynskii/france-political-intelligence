"""
Market and macro data series with provenance and redistribution rules.

Every series declares where it comes from and what the public site may show:
  full          raw values may be published (with attribution)
  derived_only  only returns / changes / statistics may be published (e.g. Yahoo)

Providers return a pandas Series indexed by date (Timestamp, naive) with float values.
"""
from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from html import unescape

import pandas as pd

from meridian import fetch


@dataclass(frozen=True)
class SeriesSpec:
    id: str
    label: str
    unit: str                 # "%", "index", "USD/bbl", "USD per EUR", ...
    frequency: str            # "daily" | "monthly"
    provider: str
    source_id: str            # key into research/sources/register.yaml
    redistribution: str       # "full" | "derived_only"
    region: str
    asset_class: str          # "rates" | "fx" | "equity" | "commodity" | "macro"
    params: dict = field(default_factory=dict)
    change_unit: str = "pct"  # how to express changes: "pct" (returns) or "bp" (yields) or "pp"


SERIES: dict[str, SeriesSpec] = {s.id: s for s in [
    # --- Government bond yields ---
    SeriesSpec("us_10y", "US 10-year Treasury yield", "%", "daily", "fed_h15", "fed-h15", "full", "US", "rates",
               {"column": "RIFLGFCY10_N.B"}, "bp"),
    SeriesSpec("us_3m", "US 3-month Treasury yield", "%", "daily", "fed_h15", "fed-h15", "full", "US", "rates",
               {"column": "RIFLGFCM03_N.B"}, "bp"),
    SeriesSpec("us_2y", "US 2-year Treasury yield", "%", "daily", "fed_h15", "fed-h15", "full", "US", "rates",
               {"column": "RIFLGFCY02_N.B"}, "bp"),
    SeriesSpec("uk_10y", "UK 10-year gilt yield (nominal zero-coupon)", "%", "daily", "boe_iadb", "boe-iadb", "full",
               "UK", "rates", {"code": "IUDMNZC"}, "bp"),
    SeriesSpec("uk_bank_rate", "Bank of England Bank Rate", "%", "daily", "boe_iadb", "boe-iadb", "full", "UK",
               "rates", {"code": "IUDBEDR"}, "bp"),
    SeriesSpec("ea_10y_aaa", "Euro area AAA government 10-year yield", "%", "daily", "ecb", "ecb-data-portal", "full",
               "EU", "rates", {"key": "YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y"}, "bp"),
    SeriesSpec("de_10y", "Germany 10-year government yield (monthly)", "%", "monthly", "ecb", "ecb-data-portal", "full",
               "EU", "rates", {"key": "IRS/M.DE.L.L40.CI.0000.EUR.N.Z"}, "bp"),
    SeriesSpec("fr_10y", "France 10-year government yield (monthly)", "%", "monthly", "ecb", "ecb-data-portal", "full",
               "EU", "rates", {"key": "IRS/M.FR.L.L40.CI.0000.EUR.N.Z"}, "bp"),
    SeriesSpec("it_10y", "Italy 10-year government yield (monthly)", "%", "monthly", "ecb", "ecb-data-portal", "full",
               "EU", "rates", {"key": "IRS/M.IT.L.L40.CI.0000.EUR.N.Z"}, "bp"),
    # --- FX (ECB reference rates) ---
    SeriesSpec("eurusd", "EUR/USD (ECB reference rate)", "USD per EUR", "daily", "ecb", "ecb-data-portal", "full",
               "EU", "fx", {"key": "EXR/D.USD.EUR.SP00.A"}),
    SeriesSpec("eurgbp", "EUR/GBP (ECB reference rate)", "GBP per EUR", "daily", "ecb", "ecb-data-portal", "full",
               "EU", "fx", {"key": "EXR/D.GBP.EUR.SP00.A"}),
    SeriesSpec("gbpusd", "GBP/USD (cross of ECB reference rates)", "USD per GBP", "daily", "ecb_cross",
               "ecb-data-portal", "full", "UK", "fx", {"num": "EXR/D.USD.EUR.SP00.A", "den": "EXR/D.GBP.EUR.SP00.A"}),
    SeriesSpec("usdcny", "USD/CNY (cross of ECB reference rates)", "CNY per USD", "daily", "ecb_cross",
               "ecb-data-portal", "full", "CN", "fx", {"num": "EXR/D.CNY.EUR.SP00.A", "den": "EXR/D.USD.EUR.SP00.A"}),
    SeriesSpec("usdjpy", "USD/JPY (cross of ECB reference rates)", "JPY per USD", "daily", "ecb_cross",
               "ecb-data-portal", "full", "JP", "fx", {"num": "EXR/D.JPY.EUR.SP00.A", "den": "EXR/D.USD.EUR.SP00.A"}),
    # --- Commodities ---
    SeriesSpec("brent", "Brent crude oil spot", "USD/bbl", "daily", "eia", "eia", "full", "GLOBAL", "commodity",
               {"series": "RBRTE"}),
    SeriesSpec("gold", "Gold (COMEX front-month futures)", "USD/oz", "daily", "yahoo", "yahoo-finance",
               "derived_only", "GLOBAL", "commodity", {"ticker": "GC=F"}),
    # --- Equity indices (Yahoo: derived statistics only) ---
    SeriesSpec("spx", "S&P 500", "index", "daily", "yahoo", "yahoo-finance", "derived_only", "US", "equity",
               {"ticker": "^GSPC"}),
    SeriesSpec("ftse", "FTSE 100", "index", "daily", "yahoo", "yahoo-finance", "derived_only", "UK", "equity",
               {"ticker": "^FTSE"}),
    SeriesSpec("cac", "CAC 40", "index", "daily", "yahoo", "yahoo-finance", "derived_only", "EU", "equity",
               {"ticker": "^FCHI"}),
    SeriesSpec("dax", "DAX", "index", "daily", "yahoo", "yahoo-finance", "derived_only", "EU", "equity",
               {"ticker": "^GDAXI"}),
    SeriesSpec("stoxx600", "STOXX Europe 600", "index", "daily", "yahoo", "yahoo-finance", "derived_only", "EU",
               "equity", {"ticker": "^STOXX"}),
    SeriesSpec("hsi", "Hang Seng", "index", "daily", "yahoo", "yahoo-finance", "derived_only", "CN", "equity",
               {"ticker": "^HSI"}),
    SeriesSpec("nikkei", "Nikkei 225", "index", "daily", "yahoo", "yahoo-finance", "derived_only", "JP", "equity",
               {"ticker": "^N225"}),
    SeriesSpec("ndx", "NASDAQ-100", "index", "daily", "yahoo", "yahoo-finance", "derived_only", "US", "equity",
               {"ticker": "^NDX"}),
    SeriesSpec("sox", "PHLX Semiconductor index", "index", "daily", "yahoo", "yahoo-finance", "derived_only", "US",
               "equity", {"ticker": "^SOX"}),
    SeriesSpec("rsp", "Invesco S&P 500 Equal Weight ETF (RSP)", "USD", "daily", "yahoo", "yahoo-finance", "derived_only",
               "US", "equity", {"ticker": "RSP"}),
    SeriesSpec("exv5", "iShares STOXX Europe 600 Automobiles & Parts (EXV5.DE, ETF)", "EUR", "daily", "yahoo",
               "yahoo-finance", "derived_only", "EU", "equity", {"ticker": "EXV5.DE"}),
    SeriesSpec("vix", "CBOE Volatility Index (VIX)", "index", "daily", "yahoo", "yahoo-finance", "derived_only",
               "US", "equity", {"ticker": "^VIX"}, "pp"),
    # --- Covered companies (adjusted for splits and dividends; local currency) ---
    SeriesSpec("nvda", "NVIDIA (NVDA, USD)", "USD", "daily", "yahoo", "yahoo-finance", "derived_only", "US",
               "equity", {"ticker": "NVDA"}),
    SeriesSpec("aapl", "Apple (AAPL, USD)", "USD", "daily", "yahoo", "yahoo-finance", "derived_only", "US",
               "equity", {"ticker": "AAPL"}),
    SeriesSpec("mbg", "Mercedes-Benz Group (MBG.DE, EUR, Xetra)", "EUR", "daily", "yahoo", "yahoo-finance",
               "derived_only", "EU", "equity", {"ticker": "MBG.DE"}),
    # --- Macro ---
    SeriesSpec("uk_cpi", "UK CPI inflation, annual rate (ONS D7G7)", "%", "monthly", "ons", "ons", "full", "UK",
               "macro", {"uri": "/economy/inflationandpriceindices/timeseries/d7g7/mm23"}, "pp"),
    SeriesSpec("ea_hicp", "Euro area HICP inflation, annual rate", "%", "monthly", "ecb", "ecb-data-portal", "full",
               "EU", "macro", {"key": "ICP/M.U2.N.000000.4.ANR"}, "pp"),
]}


# ---------------------------------------------------------------- providers

def _ecb(key: str, start: str | None) -> pd.Series:
    flow, series_key = key.split("/", 1)
    url = f"https://data-api.ecb.europa.eu/service/data/{flow}/{series_key}?format=csvdata"
    if start:
        url += f"&startPeriod={start}"
    rows = csv.DictReader(io.StringIO(fetch.get(url, ttl_hours=12).decode("utf-8")))
    data = {r["TIME_PERIOD"]: float(r["OBS_VALUE"]) for r in rows if r.get("OBS_VALUE") not in (None, "", "NaN")}
    s = pd.Series(data, dtype=float)
    s.index = pd.to_datetime(s.index)
    return s.sort_index()


def _fed_h15(column: str, start: str | None) -> pd.Series:
    # All Treasury constant maturities, daily, one CSV (cached once per run for every column).
    url = ("https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&series=bf17364827e38702b42a58cf8eaa3f78"
           f"&from=01/01/1962&to=12/31/{date.today().year}&filetype=csv&label=include&layout=seriescolumn")
    text = fetch.get(url, ttl_hours=12, browser_agent=True).decode("utf-8")
    lines = text.splitlines()
    header_idx = next(i for i, l in enumerate(lines) if l.startswith('"Time Period"'))
    header = next(csv.reader([lines[header_idx]]))
    col = header.index(column)
    data = {}
    for row in csv.reader(lines[header_idx + 1:]):
        if len(row) > col and re.match(r"\d{4}-\d{2}-\d{2}$", row[0]) and row[col] not in ("", "ND"):
            data[row[0]] = float(row[col])
    s = pd.Series(data, dtype=float)
    s.index = pd.to_datetime(s.index)
    s = s.sort_index()
    return s[s.index >= start] if start else s


def _boe_iadb(code: str, start: str | None) -> pd.Series:
    start_d = date.fromisoformat(start) if start else date(1990, 1, 1)
    url = ("https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes"
           f"&Datefrom={start_d.strftime('%d/%b/%Y')}&Dateto=now&SeriesCodes={code}"
           "&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N")
    text = fetch.get(url, ttl_hours=12, browser_agent=True).decode("utf-8", errors="replace")
    if not text.startswith("DATE"):
        raise fetch.FetchError(f"Bank of England database returned an unexpected page for {code}")
    data = {}
    for row in csv.DictReader(io.StringIO(text)):
        v = row.get(code, "").strip()
        if v:
            data[datetime.strptime(row["DATE"], "%d %b %Y")] = float(v)
    return pd.Series(data, dtype=float).sort_index()


def _ons(uri: str, start: str | None) -> pd.Series:
    url = f"https://www.ons.gov.uk/generator?format=csv&uri={uri}"
    text = fetch.get(url, ttl_hours=12, browser_agent=True).decode("utf-8", errors="replace")
    data = {}
    for row in csv.reader(io.StringIO(text)):
        if len(row) == 2 and re.match(r"^\d{4} [A-Z]{3}$", row[0]):
            data[datetime.strptime(row[0].title(), "%Y %b")] = float(row[1])
    s = pd.Series(data, dtype=float).sort_index()
    return s[s.index >= start] if start else s


def _eia(series: str, start: str | None) -> pd.Series:
    url = f"https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=pet&s={series.lower()}&f=d"
    html = fetch.get(url, ttl_hours=12, browser_agent=True).decode("utf-8", errors="replace")
    return parse_eia_weekly_table(html, start)


def parse_eia_weekly_table(html: str, start: str | None = None) -> pd.Series:
    """EIA daily history pages: one table row per week, first cell 'YYYY Mon-DD to Mon-DD',
    then five cells Monday..Friday. Holiday cells are empty, so cells are read positionally."""
    data = {}
    for row in re.findall(r"<tr>(.*?)</tr>", html, flags=re.S):
        cells = [unescape(re.sub(r"<[^>]+>", "", c)).replace("\xa0", " ").strip()
                 for c in re.findall(r"<td[^>]*>(.*?)</td>", row, flags=re.S)]
        if len(cells) != 6:
            continue
        m = re.match(r"(\d{4}) ([A-Z][a-z]{2})-\s*(\d{1,2}) to", cells[0])
        if not m:
            continue
        monday = datetime.strptime(f"{m.group(1)} {m.group(2)} {m.group(3)}", "%Y %b %d")
        for i, v in enumerate(cells[1:]):
            try:
                data[monday + pd.Timedelta(days=i)] = float(v)
            except ValueError:
                continue
    s = pd.Series(data, dtype=float).sort_index()
    return s[s.index >= start] if start else s


def _yahoo(ticker: str, start: str | None) -> pd.Series:
    # Uses yfinance (unofficial). Values are cached locally and NEVER published raw (derived_only).
    from meridian.paths import HTTP_CACHE_DIR
    HTTP_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache = HTTP_CACHE_DIR / f"yahoo_{re.sub(r'[^A-Za-z0-9]', '_', ticker)}.csv"
    now = datetime.now(timezone.utc)
    if cache.exists():
        age_h = (now.timestamp() - cache.stat().st_mtime) / 3600
        if age_h < 12 or fetch.OFFLINE:
            s = pd.read_csv(cache, index_col=0, parse_dates=True).iloc[:, 0]
            fetch.FETCH_LOG.append(fetch.FetchRecord("query1.finance.yahoo.com", f"yfinance:{ticker}", True, True,
                                                     False, 200, now.isoformat()))
            return s.astype(float)
    if fetch.OFFLINE:
        raise fetch.FetchError(f"offline mode and no cached Yahoo data for {ticker}")
    import yfinance as yf
    from services.yahoo import apply_vpn_workaround
    apply_vpn_workaround()
    try:
        df = yf.download(ticker, start=start or "2000-01-01", auto_adjust=True, progress=False, threads=False)
    except Exception as exc:
        df = None
        err = str(exc)
    if df is None or df.empty:
        fetch.FETCH_LOG.append(fetch.FetchRecord("query1.finance.yahoo.com", f"yfinance:{ticker}", False, False,
                                                 False, None, now.isoformat(), "no data returned"))
        if cache.exists():   # stale fallback
            return pd.read_csv(cache, index_col=0, parse_dates=True).iloc[:, 0].astype(float)
        raise fetch.FetchError(f"Yahoo returned no data for {ticker}")
    close = df["Close"]
    if isinstance(close, pd.DataFrame):
        close = close.iloc[:, 0]
    close.index = pd.to_datetime(close.index).tz_localize(None)
    close = close.dropna().astype(float)
    close.rename("close").to_csv(cache)
    fetch.FETCH_LOG.append(fetch.FetchRecord("query1.finance.yahoo.com", f"yfinance:{ticker}", True, False, False,
                                             200, now.isoformat()))
    return close


_cache: dict[str, pd.Series] = {}
# Each provider is fetched once per run with a fixed history start, then sliced. This keeps request
# counts low (one request per series per run, served from the disk cache afterwards).
CANONICAL_START = "1985-01-01"


def _fetch_full(spec: SeriesSpec) -> pd.Series:
    p = spec.params
    start = CANONICAL_START
    if spec.provider == "ecb":
        return _ecb(p["key"], start[:4])
    if spec.provider == "ecb_cross":
        return (_ecb(p["num"], start[:4]) / _ecb(p["den"], start[:4])).dropna()
    if spec.provider == "fed_h15":
        return _fed_h15(p["column"], None)
    if spec.provider == "boe_iadb":
        return _boe_iadb(p["code"], "1990-01-01")
    if spec.provider == "ons":
        return _ons(p["uri"], None)
    if spec.provider == "eia":
        return _eia(p["series"], None)
    if spec.provider == "yahoo":
        return _yahoo(p["ticker"], start)
    raise ValueError(spec.provider)


def load(series_id: str, start: str | None = "2000-01-01") -> pd.Series:
    """Fetch a series by id (memoised per process), optionally from `start`."""
    spec = SERIES[series_id]
    if series_id not in _cache:
        s = _fetch_full(spec)
        s.name = series_id
        _cache[series_id] = s
    s = _cache[series_id]
    return s[s.index >= pd.Timestamp(start)] if start else s


def try_load(series_id: str, start: str | None = "2000-01-01") -> tuple[pd.Series | None, str | None]:
    try:
        s = load(series_id, start)
        if s.empty:
            return None, "no observations returned"
        return s, None
    except Exception as exc:
        return None, f"{type(exc).__name__}: {str(exc)[:200]}"


def staleness_days(spec: SeriesSpec, last_obs: pd.Timestamp, today: date | None = None) -> tuple[int, bool]:
    """Days since the last observation and whether that is stale for the series frequency."""
    today = today or date.today()
    age = (today - last_obs.date()).days
    limit = 6 if spec.frequency == "daily" else 75   # monthly data is published with a ~1-2 month lag
    return age, age > limit
