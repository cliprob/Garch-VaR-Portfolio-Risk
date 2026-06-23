from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.data_utils import (
    clean_ticker_for_filename,
    compute_returns,
    descriptive_stats,
    observations_between,
    standardize_price_frame,
)


def test_clean_ticker_for_filename_removes_market_special_characters():
    assert clean_ticker_for_filename("^NDX") == "ndx"
    assert clean_ticker_for_filename("GBP/USD=X") == "gbpusdx"
    assert clean_ticker_for_filename("BRK.B-USD\\TEST") == "brk_b_usdtest"


def test_standardize_price_frame_keeps_valid_close_series_sorted_by_date():
    raw = pd.DataFrame(
        {
            "Date": ["2024-01-03", "bad-date", "2024-01-02", "2024-01-02"],
            "Open": [102, 999, 100, 101],
            "Close": ["103", "999", "100", "101"],
        }
    )

    standardized = standardize_price_frame(raw)

    assert standardized is not None
    assert standardized["Date"].tolist() == [
        pd.Timestamp("2024-01-02"),
        pd.Timestamp("2024-01-03"),
    ]
    assert standardized["Close"].tolist() == [101, 103]


def test_standardize_price_frame_rejects_non_positive_prices():
    raw = pd.DataFrame(
        {
            "Date": ["2024-01-01", "2024-01-02"],
            "Close": [100, 0],
        }
    )

    assert standardize_price_frame(raw) is None


def test_compute_returns_uses_equal_weights_that_sum_to_one_by_default():
    prices = _price_frame()

    asset_simple, _, portfolio_simple, _ = compute_returns(prices, ["asset_a", "asset_b"])

    expected_equal_weight_return = asset_simple[["asset_a", "asset_b"]].mean(axis=1)
    np.testing.assert_allclose(
        portfolio_simple["portfolio_simple_return"],
        expected_equal_weight_return,
    )


def test_compute_returns_rejects_mismatched_or_invalid_weights():
    prices = _price_frame()

    with pytest.raises(ValueError, match="number of weights"):
        compute_returns(prices, ["asset_a", "asset_b"], weights=[1.0])

    with pytest.raises(ValueError, match="sum to 1"):
        compute_returns(prices, ["asset_a", "asset_b"], weights=[0.6, 0.6])


def test_compute_returns_aggregates_simple_returns_before_log_transform():
    prices = _price_frame()

    asset_simple, asset_log, portfolio_simple, portfolio_log = compute_returns(
        prices,
        ["asset_a", "asset_b"],
        weights=[0.25, 0.75],
    )

    np.testing.assert_allclose(
        asset_simple.loc[0, ["asset_a", "asset_b"]].to_numpy(dtype=float),
        [0.10, -0.20],
    )
    np.testing.assert_allclose(
        asset_log.loc[0, ["asset_a", "asset_b"]].to_numpy(dtype=float),
        np.log([1.10, 0.80]),
    )
    np.testing.assert_allclose(portfolio_simple.loc[0, "portfolio_simple_return"], -0.125)
    np.testing.assert_allclose(portfolio_log.loc[0, "portfolio_return"], np.log1p(-0.125))

    weighted_asset_log_return = 0.25 * np.log1p(0.10) + 0.75 * np.log1p(-0.20)
    assert not np.isclose(portfolio_log.loc[0, "portfolio_return"], weighted_asset_log_return)


def test_compute_returns_rejects_non_positive_prices():
    prices = _price_frame()
    prices.loc[1, "asset_a"] = 0

    with pytest.raises(ValueError, match="strictly positive"):
        compute_returns(prices, ["asset_a", "asset_b"])


def test_observations_between_counts_inclusive_date_range():
    data = pd.DataFrame(
        {
            "Date": pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-04"]),
            "value": [1, 2, 3],
        }
    )

    assert observations_between(data, "Date", "2024-01-02", "2024-01-04") == 2


def test_descriptive_stats_returns_expected_sample_statistics():
    data = pd.DataFrame(
        {
            "asset_a": [1.0, 2.0, 3.0],
            "asset_b": [2.0, 4.0, 6.0],
        }
    )

    stats = descriptive_stats(data, ["asset_a", "asset_b"])

    assert stats.loc["asset_a", "count"] == 3
    assert stats.loc["asset_a", "mean"] == 2.0
    assert stats.loc["asset_a", "min"] == 1.0
    assert stats.loc["asset_a", "max"] == 3.0
    assert np.isclose(stats.loc["asset_a", "std"], 1.0)
    assert "skewness" in stats.columns
    assert "kurtosis" in stats.columns


def _price_frame():
    return pd.DataFrame(
        {
            "Date": pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03"]),
            "asset_a": [100.0, 110.0, 121.0],
            "asset_b": [100.0, 80.0, 88.0],
        }
    )
