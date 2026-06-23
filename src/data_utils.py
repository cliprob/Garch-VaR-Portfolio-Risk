"""Utilities for the first data-preparation stage of the VaR project."""

from __future__ import annotations

from io import StringIO
import os
from pathlib import Path
from typing import Iterable
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd


STOOQ_CSV_URL = "https://stooq.com/q/d/l/"
_PANDAS_DATAREADER_COMPAT_PATCHED = False


def clean_ticker_for_filename(ticker: str) -> str:
    """Return a filesystem-friendly ticker label."""

    return (
        ticker.replace("^", "")
        .replace("/", "")
        .replace("\\", "")
        .replace(".", "_")
        .replace("-", "_")
        .replace("=", "")
        .lower()
    )


def standardize_price_frame(raw: pd.DataFrame) -> pd.DataFrame | None:
    """Keep Date and Close, sort ascending, and validate positive close prices."""

    if raw is None or raw.empty:
        return None

    df = raw.copy()

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [col[0] if isinstance(col, tuple) else col for col in df.columns]

    if "Date" not in df.columns:
        if isinstance(df.index, pd.DatetimeIndex) or df.index.name == "Date":
            df = df.reset_index()
        else:
            return None

    if "Date" not in df.columns or "Close" not in df.columns:
        return None

    price = df[["Date", "Close"]].copy()
    price["Date"] = pd.to_datetime(price["Date"], errors="coerce").dt.normalize()
    price["Close"] = pd.to_numeric(price["Close"], errors="coerce")
    price = price.dropna(subset=["Date", "Close"])
    price = price.drop_duplicates(subset=["Date"], keep="last")
    price = price.sort_values("Date").reset_index(drop=True)

    if price.empty or (price["Close"] <= 0).any():
        return None

    return price


def patch_pandas_datareader_for_pandas_3() -> None:
    """Patch pandas-datareader 0.10 imports when running with pandas 3.x.

    pandas-datareader 0.10 calls pandas.util._decorators.deprecate_kwarg with
    the pandas 2.x signature. pandas 3.x added the warning class as the first
    argument. This compatibility wrapper keeps the old call form working.
    """

    global _PANDAS_DATAREADER_COMPAT_PATCHED
    if _PANDAS_DATAREADER_COMPAT_PATCHED:
        return

    try:
        import inspect
        from pandas.util import _decorators
    except Exception:
        return

    original = _decorators.deprecate_kwarg
    parameters = list(inspect.signature(original).parameters)
    if not parameters or parameters[0] != "klass":
        _PANDAS_DATAREADER_COMPAT_PATCHED = True
        return

    def compat_deprecate_kwarg(*args, **kwargs):
        if len(args) >= 2 and not isinstance(args[0], type):
            old_arg_name = args[0]
            new_arg_name = args[1]
            mapping = args[2] if len(args) >= 3 else kwargs.pop("mapping", None)
            stacklevel = kwargs.pop("stacklevel", 2)
            return original(
                FutureWarning,
                old_arg_name,
                new_arg_name,
                mapping=mapping,
                stacklevel=stacklevel,
            )
        return original(*args, **kwargs)

    _decorators.deprecate_kwarg = compat_deprecate_kwarg
    _PANDAS_DATAREADER_COMPAT_PATCHED = True


def fetch_from_stooq_pandas_datareader(
    symbol: str,
    start: str,
    end: str,
) -> pd.DataFrame | None:
    """Fetch Stooq data through pandas_datareader and return Date/Close or None."""

    try:
        patch_pandas_datareader_for_pandas_3()
        from pandas_datareader import data as pdr

        raw = pdr.DataReader(symbol, "stooq", start=start, end=end)
    except Exception:
        return None

    price = standardize_price_frame(raw)
    return price


def fetch_from_stooq_csv(
    symbol: str,
    start: str,
    end: str,
    api_key: str | None = None,
) -> pd.DataFrame | None:
    """Fetch Stooq data through the public CSV endpoint and return Date/Close or None."""

    params = {
        "s": symbol.lower(),
        "d1": pd.Timestamp(start).strftime("%Y%m%d"),
        "d2": pd.Timestamp(end).strftime("%Y%m%d"),
        "i": "d",
    }
    if api_key:
        params["apikey"] = api_key

    url = f"{STOOQ_CSV_URL}?{urlencode(params)}"
    request = Request(url, headers={"User-Agent": "Mozilla/5.0"})

    try:
        text = urlopen(request, timeout=30).read().decode("utf-8", errors="replace")
    except Exception:
        return None

    if not text.strip():
        return None
    if "Get your apikey" in text or "apikey" in text[:500].lower():
        return None

    try:
        raw = pd.read_csv(StringIO(text))
    except Exception:
        return None

    price = standardize_price_frame(raw)
    return price


def fetch_from_yfinance(symbol: str, start: str, end: str) -> pd.DataFrame | None:
    """Fetch Yahoo Finance data through yfinance and return Date/Close or None."""

    try:
        import yfinance as yf

        raw = yf.download(
            symbol,
            start=start,
            end=pd.Timestamp(end) + pd.Timedelta(days=1),
            progress=False,
            auto_adjust=False,
            threads=False,
        )
    except Exception:
        return None

    price = standardize_price_frame(raw)
    return price


def get_stooq_api_key(key_file: Path | str | None = None) -> str | None:
    """Read the Stooq API key from the environment or an optional local file."""

    env_key = os.getenv("STOOQ_API_KEY")
    if env_key:
        return env_key.strip()

    if key_file is not None:
        path = Path(key_file)
        if path.exists():
            file_key = path.read_text(encoding="utf-8-sig").strip().lstrip("\ufeff")
            if file_key:
                return file_key

    return None


def fetch_asset(
    asset_name: str,
    stooq_candidates: Iterable[str],
    yfinance_fallback: str,
    start: str,
    end: str,
    stooq_api_key: str | None = None,
    prefer_stooq_csv: bool = True,
) -> tuple[pd.DataFrame, dict[str, str | int]]:
    """Fetch one asset using Stooq first and yfinance only as a fallback."""

    stooq_api_key = stooq_api_key if stooq_api_key is not None else os.getenv("STOOQ_API_KEY")
    stooq_candidates = list(stooq_candidates)
    attempted: list[str] = []

    source_order = ["direct_stooq_csv", "pandas_datareader/Stooq"]
    if not prefer_stooq_csv:
        source_order.reverse()

    for source in source_order:
        for symbol in stooq_candidates:
            attempted.append(f"{source}:{symbol}")
            if source == "direct_stooq_csv":
                price = fetch_from_stooq_csv(symbol, start, end, api_key=stooq_api_key)
            else:
                price = fetch_from_stooq_pandas_datareader(symbol, start, end)
            if price is not None:
                return price, _metadata(asset_name, source, symbol, price)

    attempted.append(f"yfinance:{yfinance_fallback}")
    price = fetch_from_yfinance(yfinance_fallback, start, end)
    if price is not None:
        return price, _metadata(asset_name, "yfinance", yfinance_fallback, price)

    raise RuntimeError(
        f"All data sources failed for {asset_name}. Attempted tickers: "
        f"{', '.join(attempted)}."
    )


def _metadata(
    asset_name: str,
    selected_source: str,
    selected_ticker: str,
    price: pd.DataFrame,
) -> dict[str, str | int]:
    """Create the metadata dictionary requested for each downloaded asset."""

    return {
        "asset_name": asset_name,
        "selected_source": selected_source,
        "selected_ticker": selected_ticker,
        "first_date": price["Date"].min().date().isoformat(),
        "last_date": price["Date"].max().date().isoformat(),
        "n_observations": int(price.shape[0]),
    }


def merge_price_series(price_frames: dict[str, pd.DataFrame], how: str = "outer") -> pd.DataFrame:
    """Merge downloaded Close series into a single Date-indexed table."""

    merged: pd.DataFrame | None = None
    for clean_name, price in price_frames.items():
        series = price.rename(columns={"Close": clean_name})
        merged = series if merged is None else merged.merge(series, on="Date", how=how)

    if merged is None:
        raise ValueError("No downloaded series were provided for merging.")

    return merged.sort_values("Date").reset_index(drop=True)


def missing_values_summary(prices_outer: pd.DataFrame, asset_columns: list[str]) -> pd.DataFrame:
    """Summarize missing values after the outer date merge."""

    total_rows = len(prices_outer)
    rows = []
    for column in asset_columns:
        missing = int(prices_outer[column].isna().sum())
        rows.append(
            {
                "asset": column,
                "missing_values": missing,
                "missing_percentage": 100 * missing / total_rows if total_rows else np.nan,
            }
        )
    return pd.DataFrame(rows)


def compute_returns(
    prices: pd.DataFrame,
    asset_columns: list[str],
    weights: Iterable[float] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Compute simple and log returns for assets and the equally weighted portfolio.

    The function returns component simple returns, component log-returns,
    portfolio simple returns, and the corrected portfolio log-return. The
    portfolio is aggregated in simple-return space first, then transformed to a
    log-return.
    """

    if not asset_columns:
        raise ValueError("At least one asset column is required.")

    if weights is None:
        weights_array = np.repeat(1 / len(asset_columns), len(asset_columns))
    else:
        weights_array = np.asarray(list(weights), dtype=float)

    if len(weights_array) != len(asset_columns):
        raise ValueError("The number of weights must match the number of assets.")
    if not np.isclose(weights_array.sum(), 1):
        raise ValueError("Portfolio weights must sum to 1.")

    prices_only = prices[asset_columns].apply(pd.to_numeric, errors="coerce")
    if prices_only.isna().any().any() or (prices_only <= 0).any().any():
        raise ValueError("Asset prices must be numeric and strictly positive.")

    asset_simple_returns = prices[["Date"]].copy()
    asset_simple_returns[asset_columns] = prices_only.pct_change()
    asset_simple_returns = asset_simple_returns.dropna().reset_index(drop=True)

    asset_log_returns = prices[["Date"]].copy()
    asset_log_returns[asset_columns] = np.log(prices_only / prices_only.shift(1))
    asset_log_returns = asset_log_returns.dropna().reset_index(drop=True)

    portfolio_simple_returns = asset_simple_returns[["Date"]].copy()
    portfolio_simple_returns["portfolio_simple_return"] = (
        asset_simple_returns[asset_columns].mul(weights_array, axis=1).sum(axis=1)
    )

    portfolio_log_returns = portfolio_simple_returns[["Date"]].copy()
    portfolio_log_returns["portfolio_return"] = np.log1p(
        portfolio_simple_returns["portfolio_simple_return"]
    )

    return (
        asset_simple_returns,
        asset_log_returns,
        portfolio_simple_returns,
        portfolio_log_returns,
    )


def descriptive_stats(data: pd.DataFrame, value_columns: list[str]) -> pd.DataFrame:
    """Return descriptive statistics required in the first project stage."""

    stats = data[value_columns].agg(["count", "mean", "std", "min", "max"]).T
    stats["skewness"] = data[value_columns].skew()
    stats["kurtosis"] = data[value_columns].kurtosis()
    return stats


def observations_between(data: pd.DataFrame, date_column: str, start: str, end: str) -> int:
    """Count observations in an inclusive date interval."""

    dates = pd.to_datetime(data[date_column])
    mask = (dates >= pd.Timestamp(start)) & (dates <= pd.Timestamp(end))
    return int(mask.sum())
