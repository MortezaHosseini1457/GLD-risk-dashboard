# GLD Risk Dashboard

[Open the live Streamlit dashboard](https://gld-risk-dashboard-79izktqy9wcrq9h9zkgc4y.streamlit.app/)

A Python research notebook and interactive Streamlit dashboard for measuring downside risk in a long position in SPDR Gold Shares (GLD), a gold ETF. The project asks how much a GLD position could lose over one trading day, how often the estimated loss threshold was exceeded, and how the estimates change when volatility rises.

The included snapshot contains 5,259 daily prices from January 3, 2006 through November 27, 2026, yielding 5,258 daily log returns. The November 30 row was excluded because the original export was recorded before the session closed. The notebook processes historical GLD prices sourced through Yahoo Finance. The dashboard reads its exported tables and displays the forecast reference date.

![Out-of-sample 99% VaR backtest for GLD](figures/08_backtest_var99.png)

## What the dashboard shows

| Tab | What you can explore |
| --- | --- |
| **Overview** | GLD's price and daily returns, sample size, and daily and annualized volatility. |
| **VaR and ES** | Compare full-sample risk estimates with a GARCH-t forecast for the next trading day. Change the confidence level or position size to see the dollar impact. |
| **Backtest** | Compare actual daily returns with each model's VaR threshold. Inspect breach dates, counts and statistical test results. |
| **Stress and sensitivity** | Compare historical drawdowns, hypothetical daily shocks and volatility multipliers. Explore sensitivity to confidence, tail thickness and backtest window length. |

## How risk is measured

**Value at Risk (VaR)** is a loss threshold. A calibrated one-day 99% VaR should be exceeded on about 1% of trading days over time. **Expected Shortfall (ES)** estimates the average loss in the tail beyond that threshold under the selected model.

The notebook estimates risk from empirical historical returns, a fitted normal distribution, and Monte Carlo draws from a normal distribution. It also fits GARCH(1,1) models with normal and Student-t innovations. GARCH updates the volatility estimate as new returns arrive. Student-t innovations allow more probability in the far tails than normal innovations at the same variance.

The out-of-sample backtest uses a rolling 1,000-trading-day window and refits the GARCH models every 20 trading days. It evaluates 4,258 forecasts against observed returns. The Kupiec test checks breach frequency, the Christoffersen independence test checks whether breaches cluster, and the conditional coverage test combines the two. These tests evaluate VaR. ES validation is outside the scope of this backtest.

## Findings from the included snapshot

- **The distribution has heavy tails.** Daily return volatility was 1.17%, and the worst daily log return was −10.84%. At 99% confidence, historical ES was about $45,200 for a $1 million position, compared with about $30,500 under the fitted normal distribution.
- **Backtest performance depends on confidence.** At 95%, GARCH normal recorded 226 breaches against about 213 expected. At 99%, GARCH-t recorded 52 against about 43 expected, while the rolling normal benchmark recorded 84. The frequency and independence tests did not reject GARCH normal at 95% or GARCH-t at 99% at the 5% significance level.
- **GARCH-t's 99% VaR held up across all five tested window lengths.** Neither the frequency nor the independence test rejected it at the 5% significance level for windows of 500, 750, 1,000, 1,500, and 2,000 trading days. Both tests rejected the rolling normal benchmark at every window length. [Window sensitivity results](data/sens_window.csv)
- **Elevated volatility materially changes next-day risk.** The GARCH-t forecast estimated 1.91% daily volatility and roughly $48,000 in 99% VaR for a $1 million position. Doubling forecast volatility in the stress scenario raised that VaR to roughly $94,100.

## Method choices

The [decision log](DECISIONS.md) records the model choices, original reference results, and constraints for future refactoring.

- **Forecasts and benchmarks.** GARCH-t combines time-varying volatility with Student-t innovations. Rolling historical and normal estimates provide benchmarks. Full-sample estimates summarize the historical distribution, while next-day forecasts depend on volatility at the snapshot date.
- **Common evaluation dates.** The window sensitivity analysis uses the same 3,258 out-of-sample days for all five window lengths and refits GARCH-t every 40 trading days. This keeps changes in the evaluation period from influencing the window comparison.

## Limitations

- The analysis covers a single long position in the GLD ETF and a one-trading-day VaR and ES horizon.
- Only VaR is backtested. The historical 2008 crisis predates the out-of-sample backtest, and historical scenario boundaries are approximate.
- Test p-values are reported individually without adjustment for multiple comparisons across models, confidence levels and windows. A result that is not rejected is evidence about performance on this sample, and the tests across windows share evaluation days.
- Hypothetical shock probabilities and return periods depend on the assumed distribution and forecast volatility.

## Repository layout

| Path | Contents |
| --- | --- |
| [`app.py`](app.py) | Streamlit application and dashboard controls |
| [`gold.ipynb`](gold.ipynb) | Data preparation, model estimation, backtesting and scenario analysis |
| [`DECISIONS.md`](DECISIONS.md) | Method choices, original reference results and refactoring constraints |
| [`data/`](data/) | Price and return snapshots, forecasts, backtest results and scenario tables |
| [`figures/`](figures/) | Plots exported by the notebook |
| [`requirements.txt`](requirements.txt) | Python dependencies for running the dashboard |
| [`.gitignore`](.gitignore) | Excludes local environments, caches, notebook checkpoints and secrets |

## Run locally

Use Python 3.11 or newer. From the project root, run:

```sh
python -m venv .venv
```

Activate the environment with `.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` in a POSIX shell. Then run:

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

The app reads the committed CSV snapshots in `data/`. It requires no API key or live market data. Dates in the dashboard identify the snapshot used for the forecast.

## Regenerate the data

In the notebook kernel, install the analysis dependencies with `%pip install yfinance pandas numpy scipy statsmodels matplotlib arch tzdata`. Restart the kernel and use **Run All** in `gold.ipynb` with the project root as the working directory. By default, the notebook uses the committed `data/gold_prices.csv` snapshot and regenerates tables in `data/` and plots in `figures/`.

To refresh the snapshot from Yahoo Finance, set `REFRESH_PRICES = True` in the first cell before running the notebook. The download excludes the current New York calendar date, so the latest session becomes eligible on the following New York date. Update the snapshot dates and findings in this README after refreshing.

The exported dollar estimates use a base long position of USD 1 million. The app rescales those estimates for the selected position size. Percentage VaR and ES are in log-return units. The backtest evaluates VaR coverage and independence.

## Publish on GitHub

The CSVs in `data/` are required for the dashboard to open from a fresh clone. Create an empty repository on GitHub, then run these commands from the project root with your repository URL.

```sh
git init -b main
git add app.py README.md DECISIONS.md requirements.txt .gitignore gold.ipynb data figures
git commit -m "Add GLD risk dashboard"
git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
git push -u origin main
```

For Streamlit Community Cloud, select that repository and set the entry point to `app.py`.
