from pathlib import Path

import pandas as pd
import streamlit as st


DATA = Path(__file__).resolve().parent / "data"
MODELS = {
    "hist": "Historical",
    "normal": "Static normal",
    "garch_normal": "GARCH normal",
    "garch_t": "GARCH-t",
    "historical": "Historical",
    "parametric_normal": "Static normal",
    "monte_carlo": "Monte Carlo (normal)",
    "garch_t_next_day": "GARCH-t next day",
}


@st.cache_data
def read_csv(path, modified_ns):
    return pd.read_csv(path)


def load(name):
    path = DATA / f"{name}.csv"
    if not path.is_file():
        st.error(f"Missing {path.name}. Run the notebook and include its data exports.")
        st.stop()
    return read_csv(path, path.stat().st_mtime_ns)


def money(value):
    return f"${value:,.0f}"


def format_return_period(years):
    if years > 1_000_000:
        return "Over 1 million years"
    if years < 0.01:
        return "<0.01"
    return f"{years:,.2f}".rstrip("0").rstrip(".")


st.set_page_config(page_title="GLD Risk Dashboard", layout="wide")
prices = load("gold_prices").set_index("Date").sort_index()
returns = load("gold_returns").set_index("Date").sort_index()
prices.index = pd.to_datetime(prices.index)
returns.index = pd.to_datetime(returns.index)
returns["Daily log return (%)"] = returns["log_return"] * 100
stats = load("summary_stats").rename(columns={"Unnamed: 0": "metric"}).set_index("metric")["value"]

st.title("GLD Risk Dashboard")
st.caption(f"SPDR Gold Shares · Data through {prices.index[-1]:%Y-%m-%d}")
confidence = st.sidebar.radio("Confidence level", [0.95, 0.99], index=1, format_func=lambda x: f"{x:.0%}")
position = st.sidebar.number_input("Long position (USD)", min_value=0, value=1_000_000, step=10_000)
position_scale = position / 1_000_000
level = round(confidence * 100)

with st.expander("Method & limitations"):
    st.markdown(
        "- The analysis covers one gold ETF (GLD) and a one-trading-day VaR and ES horizon.\n"
        "- Backtesting evaluates VaR breach frequency and independence. ES has no backtest here.\n"
        "- The 2008 crisis predates the out-of-sample backtest. Historical scenario dates are approximate."
    )

overview, risk_tab, backtest, scenarios = st.tabs(
    ["Overview", "VaR and ES", "Backtest", "Stress and sensitivity"]
)

with overview:
    observations, daily, annual = st.columns(3)
    observations.metric("Daily returns", f"{stats['number_of_observation']:,.0f}")
    daily.metric("Daily volatility", f"{stats['std_daily']:.2%}")
    annual.metric("Annualized volatility", f"{stats['annualized_vol']:.2%}")
    st.subheader("GLD price (USD)")
    st.line_chart(prices["price"])
    st.subheader("Daily log return (%)")
    st.line_chart(returns["Daily log return (%)"])

stress = load("stress_vol_multiplier")
selected_stress = stress.loc[stress["confidence"].eq(confidence)].copy()
forecast = selected_stress.loc[selected_stress["vol_multiplier"].eq(1)].iloc[0]

with risk_tab:
    st.subheader("GARCH-t one-day forecast")
    sigma, var, es = st.columns(3)
    sigma.metric("Daily volatility", f"{forecast['daily_vol_pct']:.2f}%")
    var.metric(f"{level}% VaR", money(forecast["VaR_usd"] * position_scale))
    es.metric(f"{level}% ES", money(forecast["ES_usd"] * position_scale))
    st.caption(f"Forecast based on data through {returns.index[-1]:%Y-%m-%d}. VaR is a loss threshold. ES estimates loss in the tail beyond that threshold.")
    comparison = load("var_es_results")
    columns = ["VaR_pct", "ES_pct", "VaR_usd", "ES_usd"]
    comparison = comparison.loc[comparison["confidence"].eq(confidence)].set_index("method")[columns]
    comparison.loc["garch_t_next_day"] = forecast[columns]
    comparison.index = comparison.index.map(MODELS)
    comparison[["VaR_usd", "ES_usd"]] *= position_scale
    st.subheader("Full-sample estimates and next-day forecast")
    st.caption("Percentage losses use log-return units. Dollar amounts use the notebook's simple-return conversion.")
    st.dataframe(comparison.rename_axis("Model").round(2))

with backtest:
    results = load("backtest_results")
    selected_results = results.loc[results["confidence"].eq(confidence)].set_index("model")
    p_values = {
        "kupiec_p": "Kupiec p-value",
        "indep_p": "Independence p-value",
        "cond_cov_p": "Conditional coverage p-value",
    }
    summary = selected_results[["breaches", "expected", *p_values]].copy()
    summary["Result"] = summary[list(p_values)].ge(0.05).all(axis=1).map(
        {True: "Not rejected", False: "Rejected"}
    )
    summary.index = summary.index.map(MODELS)
    summary = summary.rename_axis("Model").reset_index()
    st.subheader(f"{level}% VaR backtest comparison")
    st.caption("A model is flagged if any of the three tests rejects at the 5% significance level.")
    st.dataframe(
        summary,
        hide_index=True,
        column_config={
            "breaches": "Observed breaches",
            "expected": st.column_config.NumberColumn("Expected breaches", format="%.1f"),
            **{
                key: st.column_config.NumberColumn(label, format="%.3g")
                for key, label in p_values.items()
            },
        },
    )

    model = st.selectbox("Backtest model", ["garch_t", "garch_normal", "hist", "normal"], format_func=MODELS.get)
    thresholds = load("backtest_var").set_index("Date")
    thresholds.index = pd.to_datetime(thresholds.index)
    chart = returns[["Daily log return (%)"]].join(-thresholds[f"{model}_{level}"], how="inner")
    chart = chart.rename(columns={f"{model}_{level}": "VaR threshold (%)"})
    breaches = chart.loc[chart["Daily log return (%)"] < chart["VaR threshold (%)"]]
    st.line_chart(chart)
    st.scatter_chart(breaches["Daily log return (%)"])
    st.caption("The second chart shows days when the observed return fell below the VaR threshold.")
    row = selected_results.loc[model]
    actual, expected, rate = st.columns(3)
    actual.metric("Observed breaches", f"{row['breaches']:,}")
    expected.metric("Expected breaches", f"{row['expected']:,.1f}")
    rate.metric("Breach rate", f"{row['breach_rate_pct']:.2f}%")
    tests = pd.Series({
        "Kupiec frequency": row["kupiec_p"],
        "Christoffersen independence": row["indep_p"],
        "Conditional coverage": row["cond_cov_p"],
    }, name="p-value").rename_axis("Test").to_frame()
    tests["Result at 5%"] = tests["p-value"].ge(0.05).map({True: "Not rejected", False: "Rejected"})
    st.dataframe(tests)

with scenarios:
    st.subheader("Historical scenarios")
    history = load("stress_historical").set_index("scenario")
    history["pnl_total_usd"] *= position_scale
    history["pnl_max_drawdown_usd"] *= position_scale
    history["GARCH-t 99% breaches"] = history["garch_t_99_breaches"].astype("Int64").where(history["garch_t_99_days"].gt(0))
    st.caption("Missing breach counts indicate periods outside the evaluation sample.")
    st.dataframe(history[[
        "start", "end", "total_return_pct", "worst_day_pct", "max_drawdown_pct",
        "pnl_total_usd", "pnl_max_drawdown_usd", "GARCH-t 99% breaches",
    ]].round(2))
    st.subheader("Hypothetical daily shocks")
    shocks = load("stress_hypothetical").set_index("shock_pct")
    shocks["pnl_usd"] *= position_scale
    periods = {
        "return_period_years_garch_t": "GARCH-t return period (years)",
        "return_period_years_normal": "Normal return period (years)",
    }
    for column in periods:
        shocks[column] = shocks[column].map(format_return_period)
    st.caption("Return periods are model estimates at the forecast volatility.")
    st.dataframe(shocks[["pnl_usd", *periods]].rename(columns=periods))
    st.subheader(f"Volatility stress at {level}% confidence")
    selected_stress[["VaR_usd", "ES_usd"]] *= position_scale
    st.line_chart(selected_stress.set_index("vol_multiplier")[["VaR_usd", "ES_usd"]])
    st.subheader("Sensitivity")
    view = st.radio("Sensitivity parameter", ["Confidence", "Tail thickness", "Backtest window"], horizontal=True)
    if view == "Confidence":
        sensitivity = load("sens_confidence")
        sensitivity["confidence_pct"] = sensitivity["confidence"] * 100
        metric = st.radio("Risk measure", ["VaR_pct", "ES_pct"], horizontal=True)
        st.caption("Historical and normal estimates use the full sample. GARCH-t is conditional on volatility at the forecast date.")
        st.line_chart(sensitivity.pivot(index="confidence_pct", columns="model", values=metric).rename(columns=MODELS))
    elif view == "Tail thickness":
        tails = load("sens_nu").set_index("nu")[[f"VaR{level}_pct", f"ES{level}_pct"]]
        st.caption("Daily volatility is held fixed. Infinite degrees of freedom correspond to the normal limit.")
        st.dataframe(tails.round(3))
    else:
        windows = load("sens_window")
        windows = windows.loc[windows["confidence"].eq(confidence)].copy()
        windows["model"] = windows["model"].map(MODELS)
        st.dataframe(windows[["window", "model", "n_days", "expected", "breaches", "kupiec_p", "indep_p"]], hide_index=True)
