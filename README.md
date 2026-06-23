# Portfolio Value-at-Risk with GARCH-Family Models

This project estimates one-day Value-at-Risk (VaR) for an equally weighted multi-asset portfolio using GARCH-family volatility models. It was built as a time-series econometrics project and polished as a GitHub portfolio piece: the repository shows the full path from data collection and return construction to model selection, diagnostics, rolling VaR forecasts, and backtesting.

## Portfolio Note

This repository demonstrates a reproducible quant finance workflow for portfolio Value-at-Risk estimation using GARCH-family volatility models.

The project is intentionally transparent: it shows data collection, calendar synchronization, return construction, model selection, diagnostics, rolling VaR forecasts, and backtesting rather than presenting VaR as a black-box number.

## Why This Project Exists

Financial return series rarely behave like clean normal random variables. They show volatility clustering, heavy tails, and time-varying risk. This project demonstrates how those empirical facts can be handled with transparent Python modeling rather than a black-box risk number.

The analysis answers three practical questions:

- how to construct a synchronized equal-weight portfolio across assets with different trading calendars,
- whether a simple `GARCH(1,1)` model or an asymmetric `EGARCH(1,1,1)` model is more appropriate,
- whether 1% and 5% rolling VaR forecasts pass basic out-of-sample coverage checks.

## Portfolio and Data

The portfolio assigns a constant 20% weight to each instrument:

- NASDAQ-100 equity index,
- ORLEN company stock,
- GBP/USD currency pair,
- XAU/USD spot gold proxy,
- Ethereum.

The data pipeline uses Stooq direct CSV downloads as the primary source and keeps yfinance as an emergency fallback. The final modeling dataset is built on a common observed-date calendar so that returns are computed only when all five instruments have observed prices.

## Methodology

The project uses daily portfolio log-returns created from correctly aggregated simple returns. The in-sample window is used for model selection and diagnostics, while the out-of-sample window is reserved for rolling one-step-ahead VaR evaluation.

The modeling workflow includes:

- stationarity, normality, tail, Ljung-Box, and ARCH-effect diagnostics,
- GARCH candidate search over multiple `(p, q)` orders with Student-t innovations,
- EGARCH candidate search with an asymmetric term and Student-t innovations,
- residual, sign-bias, PIT, stability, and news-impact diagnostics,
- rolling walk-forward VaR forecasts at 1% and 5%,
- Kupiec unconditional coverage tests for VaR violations.

## Results Snapshot

The selected models are:

- `GARCH(1,1)` with Student-t innovations,
- `EGARCH(1,1,1)` with Student-t innovations.

The simpler GARCH model is more stable and parsimonious in this sample. EGARCH provides a small advantage at the 1% VaR level, but the asymmetry parameter is not statistically significant and the backtests do not justify a strong claim that EGARCH dominates GARCH.

Both selected models produce acceptable out-of-sample VaR coverage under Kupiec tests, while still showing mild risk underestimation through slightly elevated violation counts.

## Example Output

![Out-of-sample 5% VaR backtest](report/figures/fig_oos_var_5pct.png)

## Repository Layout

```text
.
|-- .github/
|   `-- workflows/ci.yml     # Python and Docker checks
|-- data/
|   |-- raw/                 # downloaded price files
|   `-- processed/           # synchronized prices and return series
|-- notebooks/
|   |-- 01_data_preparation.ipynb
|   `-- 02_garch_var_modeling.ipynb
|-- outputs/
|   |-- figures/             # generated diagnostic and VaR charts
|   `-- tables/              # generated model, diagnostic, and backtest tables
|-- report/
|   |-- figures/             # publication-ready report figures
|   |-- main.tex
|   |-- main.pdf
|   `-- generate_report_figures.py
|-- src/
|   `-- data_utils.py
|-- tests/
|   `-- test_data_utils.py
|-- Dockerfile
|-- Makefile
|-- requirements-lock.txt
|-- requirements.txt
`-- README.md
```

## Reproducibility Quickstart

### Local Python

Python 3.11 is the Docker and CI baseline.

```bash
python -m pip install -r requirements.txt
make check
```

For a fully pinned environment, install from the lockfile:

```bash
python -m pip install -r requirements-lock.txt
make check
```

### Docker

```bash
docker build -t cliprob/garch-var-portfolio-risk:portfolio-check .
docker run --rm cliprob/garch-var-portfolio-risk:portfolio-check make check
```

### Full notebook reproduction

```bash
make run-notebooks
```

The full notebook workflow may take longer because it performs time-series modeling and rolling VaR evaluation.

## Engineering Additions

This repository includes:

- `Makefile` automation for checks, notebook execution, report figure generation, and Docker builds;
- `Dockerfile` for environment-level reproducibility;
- GitHub Actions CI for Python and Docker checks;
- deterministic unit tests for data preparation utilities;
- dependency lock support through `requirements-lock.txt`.

## Reproduce the Analysis Manually

Create and activate a virtual environment, then install dependencies:

```bash
python -m pip install -r requirements.txt
```

Run the notebooks in order:

```text
notebooks/01_data_preparation.ipynb
notebooks/02_garch_var_modeling.ipynb
```

The repository includes generated tables, figures, and processed CSV files so that results can be inspected without rerunning the entire pipeline.

## Data Access Notes

No API key is committed to the repository. To refresh Stooq downloads, set an environment variable:

```powershell
$env:STOOQ_API_KEY = "your_api_key_here"
```

Alternatively, create a local `stooq_api_key.txt` file in the project root. That file is intentionally ignored by Git.

## Skills Demonstrated

- time-series data preparation and calendar synchronization,
- financial return engineering and equal-weight portfolio construction,
- GARCH/EGARCH volatility modeling with Student-t innovations,
- out-of-sample risk forecasting and VaR backtesting,
- reproducible Python notebooks with saved figures, tables, and a LaTeX report.
