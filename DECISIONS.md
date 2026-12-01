# DECISIONS.md — Gold market-risk project (VaR / ES)

Status: exploration finished. The choices below are **final**. A refactor must
not change them or any numerical result (see "Refactor constraints").

**Reference snapshot.** The figures below document the original November 24, 2026
run. The current project files use the November 27, 2026 snapshot with 5,258
log returns and 4,258 out-of-sample forecasts in the main backtest. The
[README](README.md) and [exported tables](data/) report the current results.
Any future refactor should record which snapshot it uses for equivalence checks.

## 1. Research question

How large can a one-day loss on gold be, and which VaR estimates hold up in an
out-of-sample backtest? ES estimates the severity of losses beyond the VaR threshold.

Models compared: historical simulation, parametric normal, Monte Carlo (normal),
GARCH(1,1) with normal shocks, GARCH(1,1) with Student-t shocks.

## 2. Fixed choices

| Item | Decision | Why |
|---|---|---|
| Asset | **GLD** (gold ETF), daily, via yfinance | Free, stable, reproducible. Spot (LBMA/XAUUSD) has licensing/availability problems. Tracks spot with small tracking error and ~0.4% expense ratio. Stated as a limitation. |
| Sample | 2006-01-03 → 2026-11-24 (5,256 log returns) | Covers 2008, 2013, 2020, 2022. |
| Returns | Daily log returns | |
| Horizon | 1 day | |
| Confidence levels | 95% and 99% (sensitivity: 90%–99.5%) | |
| Position size | USD 1,000,000 (for dollar figures only) | |
| Parametric VaR | **Normal only.** No static Student-t. | A single static t does not address time-varying volatility. |
| Monte Carlo | Simulated from a normal fitted to returns (1,000,000 draws, seed 42) | Therefore ≈ parametric normal **by construction**; kept as a baseline. |
| Student-t | Used **only as the shock distribution inside GARCH** | This is where it matters (see results). |
| GARCH | GARCH(1,1), constant mean, returns scaled to percent (`arch` package) | |
| Backtest | Rolling, **no look-ahead**; window 1000 days; GARCH re-estimated every 20 days; vol updated daily with fixed parameters in between | Out-of-sample days: 4,256 (from ~2010). |
| Tests | Kupiec POF (frequency), Christoffersen independence, conditional coverage; reject if p < 0.05 | |
| Expected breaches | (1 − confidence) × number of OOS days → 42.6 at 99%, 212.8 at 95% | |

## 3. Explicitly out of scope

- Macro regression (real rates, USD, VIX) — dropped by the author's decision.
- ES backtesting; multi-asset/portfolio VaR; multi-day horizons.
- Spot gold data.

## 4. Key results (reference values)

**Return distribution (full sample):** daily std 1.174% (annualized 18.6%), skewness −0.45,
excess kurtosis 6.37, Jarque-Bera p ≈ 0, ADF p ≈ 0 (returns stationary), worst day −9.27 std.

**Static 1-day VaR / ES (%, full sample):**

| Conf. | Method | VaR | ES |
|---|---|---|---|
| 99% | historical | 3.43 | 4.62 |
| 99% | parametric normal | 2.70 | 3.09 |
| 99% | Monte Carlo (normal) | 2.69 | 3.09 |
| 95% | historical | 1.86 | 2.84 |
| 95% | parametric normal | 1.90 | 2.39 |
| 95% | Monte Carlo (normal) | 1.90 | 2.39 |

**GARCH(1,1)-normal (full sample):** alpha 0.063, beta 0.9275, persistence 0.9905;
standardized-residual excess kurtosis 2.43 (raw: 6.37). Normal shocks still leave heavy tails.

**Out-of-sample backtest (4,256 days):**

| Conf. | Model | Breaches (expected) | Kupiec p | Independence p |
|---|---|---|---|---|
| 99% | historical | 55 (42.6) | 0.067 | 0.0006 (reject) |
| 99% | normal | 84 | 0.0000 (reject) | 0.0002 (reject) |
| 99% | GARCH-normal | 78 | 0.0000 (reject) | 0.017 (reject) |
| 99% | **GARCH-t** | **52** | **0.160** | **0.165** |
| 95% | historical | 214 (212.8) | 0.933 | 0.015 (reject) |
| 95% | normal | 217 | 0.768 | 0.010 (reject) |
| 95% | **GARCH-normal** | **226** | **0.358** | **0.764** |
| 95% | GARCH-t | 253 | 0.006 (reject) | 0.795 |

**Conclusions:**

1. Normal-based models (static and GARCH) systematically understate 99% tail risk.
2. GARCH-t is the only model that was not rejected by either test at 99% in the
   main backtest. In the current [window sensitivity analysis](data/sens_window.csv),
   it is also the only model that was not rejected by either test across all five
   window lengths (500–2,000 days). The historical model was not rejected by either
   test at 500 days, and the rolling normal benchmark was rejected at every length.
3. At 95%, GARCH-t slightly under-covers (≈5.7–6.0% breaches) because the unit-variance
   Student-t has a smaller 95% quantile than the normal; GARCH-normal is best there.
4. ES is far more sensitive to the tail assumption than VaR (99% ES moves ≈34% across
   nu = 3 … normal, VaR ≈11%).
5. In fast crises (2013, 2020) breaches still cluster; a one-day VaR does not capture slow
   drawdowns (2022: about −21% max drawdown with almost no breaches).

## 5. Limitations (to state in the README)

One asset (an ETF, not spot); one-day horizon; only VaR backtested (not ES); 2008 lies
outside the backtest window (it is used for the training window); many tests run at
once, so single borderline p-values may be chance; stress-scenario dates are approximate
labels; far-tail hypothetical shocks (−20%, −30%) are model extrapolations far beyond
observed data (worst observed day ≈ −10.8%).

## 6. Refactor constraints

1. **Do not change any decision in section 2.** Ask before adding models, dependencies or
   changing the data source.
2. **Freeze the data.** Re-downloading GLD changes the sample (new days are appended).
   Keep a snapshot `data/gold_prices.csv`; the pipeline and tests must read the snapshot,
   with a separate, optional "refresh data" command.
3. **Numerical equivalence with `/reference` outputs:** deterministic parts (returns,
   historical/normal VaR/ES, Monte Carlo with seed 42, Kupiec/Christoffersen given a breach
   series) must match to 1e-6. GARCH-based numbers may differ slightly across platforms/
   library versions: require relative tolerance ≤ 1e-3 **and identical integer breach counts**.
4. No look-ahead in the backtest: a day's VaR may use only data strictly before that day.
5. Do not edit `.ipynb` files programmatically; read them and write new `.py` files.
   Keep `/notebooks` untouched.
6. Target structure: `src/goldrisk/` (data, returns, var_models, garch, backtest, stress,
   sensitivity, plots), `tests/`, `scripts/run_pipeline.py`, `app/streamlit_app.py`,
   `README.md`, `requirements.txt`.
7. Dashboard (Streamlit): VaR/ES over time, breaches, backtest table, stress scenarios,
   confidence-level selector; read precomputed results from `/reference`-style CSVs so it
   starts fast.

## 7. Reference outputs to save before refactoring

`data/gold_prices.csv`, `gold_returns.csv`, `summary_stats.csv`, `var_es_results.csv`,
`garch_params.csv`, `garch_var.csv`, `backtest_var.csv`, `backtest_results.csv`,
`stress_historical.csv`, `stress_hypothetical.csv`, `stress_vol_multiplier.csv`,
`sens_confidence.csv`, `sens_nu.csv`, `sens_window.csv` — copy them into `/reference`.
