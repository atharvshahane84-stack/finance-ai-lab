"""All money and share counts in crores. Rates on the model API are percentages."""

import math
from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

GROUPS = {
    "Income": {
        "revenue": "Operating revenue",
        "ebit": "Operating EBIT",
        "da": "D&A incl. impairment",
        "ebitda": "EBITDA proxy",
        "interest": "Finance costs",
        "profit": "Profit to owners",
        "rd": "R&D spend",
        "shares": "Shares (crore)",
    },
    "Balance sheet": {
        "assets": "Total assets",
        "equity": "Owners’ equity",
        "nci": "Non-controlling interest",
        "debt": "Debt incl. leases",
        "current_assets": "Current assets",
        "cash": "Cash & equivalents",
        "investments": "Current investments",
        "inventory": "Inventory",
        "receivables": "Trade receivables",
        "current_liabilities": "Current liabilities",
    },
    "Cash flows": {
        "cfo": "Operating cash flow",
        "capex": "Capital expenditure",
        "fcf": "Cash after capex",
        "cfi": "Investing cash flow",
        "cff": "Financing cash flow",
    },
    "Profitability": {
        "growth": "Revenue growth",
        "profit_growth": "Profit growth",
        "margin": "Net margin",
        "op_margin": "EBIT margin",
        "roe": "Return on equity",
        "roa": "ROA (owner profit)",
    },
    "Liquidity": {
        "current": "Current ratio",
        "quick": "Quick ratio",
        "cash_ratio": "Cash ratio",
    },
    "Solvency": {
        "de": "Debt / equity",
        "coverage": "Interest coverage",
        "debt_assets": "Debt / assets",
    },
    "Activity": {
        "turnover": "Asset turnover",
        "dso": "Receivable days",
        "inventory_sales": "Inventory / sales",
    },
    "Cash quality": {
        "conversion": "Operating cash / profit",
        "fcf_margin": "Cash after capex / sales",
        "multiplier": "Equity multiplier",
    },
}
LABEL = {k: v for group in GROUPS.values() for k, v in group.items()}
PERCENT = set(GROUPS["Profitability"]) | {
    "debt_assets",
    "inventory_sales",
    "fcf_margin",
}
RATIOS = list(GROUPS)[3:]
MULTIPLE = set().union(*(GROUPS[g] for g in RATIOS)) - PERCENT - {"dso"}


def fmt(value, key="", digits=None):
    if pd.isna(value) or not math.isfinite(value):
        return "—"
    if digits is None:
        digits = 1 if key in PERCENT or key == "dso" else 2
    unit = (
        "%"
        if key in PERCENT
        else "×"
        if key in MULTIPLE
        else " d"
        if key == "dso"
        else ""
    )
    return f"{value:,.{digits}f}{unit}"


def calculate(raw):
    """Return time series for one company. Never substitute a closing balance for an average."""
    x = raw.sort_values("year").set_index("year").copy()
    last = x.shift().where(x.index.to_series().diff().eq(1), axis=0)

    def avg(k):
        return (x[k] + last[k]) / 2

    def div(a, b):
        return a / b.where(b > 0)

    x["ebitda"] = x.ebit + x.da
    x["fcf"] = x.cfo - x.capex
    x["growth"] = 100 * div(x.revenue - last.revenue, last.revenue)
    x["profit_growth"] = 100 * div(x.profit - last.profit, last.profit)
    x["margin"] = 100 * div(x.profit, x.revenue)
    x["op_margin"] = 100 * div(x.ebit, x.revenue)
    x["roe"] = 100 * div(x.profit, avg("equity"))
    x["roa"] = 100 * div(x.profit, avg("assets"))
    x["current"] = div(x.current_assets, x.current_liabilities)
    x["quick"] = div(x.cash + x.investments + x.receivables, x.current_liabilities)
    x["cash_ratio"] = div(x.cash, x.current_liabilities)
    x["de"] = div(x.debt, x.equity)
    x["coverage"] = div(x.ebit, x.interest)
    x["debt_assets"] = 100 * div(x.debt, x.assets)
    x["turnover"] = div(x.revenue, avg("assets"))
    x["dso"] = 365 * div(avg("receivables"), x.revenue)
    x["inventory_sales"] = 100 * div(x.inventory, x.revenue)
    x["conversion"] = div(x.cfo, x.profit)
    x["fcf_margin"] = 100 * div(x.fcf, x.revenue)
    x["multiplier"] = div(avg("assets"), avg("equity"))
    return x.replace([np.inf, -np.inf], np.nan)


def checks(x):
    r = x.iloc[-1]
    prev = x.iloc[-2] if len(x) > 1 and x.index[-1] == x.index[-2] + 1 else None
    result = []
    if prev is not None:
        if r.margin < prev.margin:
            result.append(
                (
                    "Net margin narrowed",
                    f"Down {prev.margin - r.margin:.2f} percentage points. Check tax, exceptional items and product mix.",
                )
            )
        if (
            r.receivables > prev.receivables * (1 + r.growth / 100)
            and prev.receivables > 0
        ):
            result.append(
                (
                    "Receivables grew faster than sales",
                    f"Receivables changed by {100 * (r.receivables / prev.receivables - 1):+.1f}% versus {r.growth:+.1f}% for revenue. Review ageing and credit terms.",
                )
            )
        if r.fcf < prev.fcf:
            result.append(
                (
                    "Less cash after capex",
                    f"Down INR {prev.fcf - r.fcf:,.1f} cr. Separate changes in operating cash from investment spending.",
                )
            )
    if r.current < 1:
        result.append(
            (
                "Liquidity gap",
                "Current liabilities exceed current assets. Check maturities.",
            )
        )
    if r.coverage < 2:
        result.append(
            (
                "Low interest cover",
                "Operating EBIT covers less than twice finance costs.",
            )
        )
    if r.cfo < r.profit and r.profit > 0:
        result.append(
            (
                "Cash conversion below 1x",
                "Operating cash flow fell short of owner profit. Review working capital and taxes.",
            )
        )
    if r.equity <= 0 or r.profit <= 0:
        result.append(
            (
                "Loss or non-positive equity",
                "Returns and earnings multiples may have limited meaning.",
            )
        )
    if r.fcf < 0:
        result.append(
            (
                "Negative cash after capex",
                "Capital spending exceeded operating cash flow. Review funding sources.",
            )
        )
    return result


@dataclass(frozen=True)
class Assumptions:
    growth: float = 8
    margin: float = 20
    tax: float = 25
    reinvest: float = 30
    wacc: float = 11
    terminal: float = 4
    roic: float = 15
    investments: float = 0
    adjustment: float = 0


def wacc(risk_free, beta, premium, cost_debt, weight_debt, tax):
    w = weight_debt / 100
    return (risk_free + beta * premium) * (1 - w) + cost_debt * (1 - tax / 100) * w


def dcf(row, a):
    """Explicit five-year FCFF and constant-ROIC perpetuity."""
    if not all(math.isfinite(v) for v in vars(a).values()):
        raise ValueError("Assumptions must be finite.")
    if not (a.wacc > a.terminal >= 0 and a.roic > a.terminal):
        raise ValueError(
            "WACC and terminal ROIC must both exceed non-negative terminal growth."
        )
    if not (
        -100 < a.growth
        and 0 < a.margin <= 100
        and 0 <= a.tax < 100
        and 0 <= a.reinvest <= 100
        and 0 <= a.investments <= 100
    ):
        raise ValueError(
            "Check growth, positive margin, tax and allocation percentages."
        )
    if (
        not all(
            math.isfinite(row[k])
            for k in ["cash", "investments", "debt", "nci", "shares", "revenue"]
        )
        or row.shares <= 0
    ):
        raise ValueError(
            "A complete closing balance sheet and positive shares are required."
        )
    years = np.arange(1, 6)
    sales = row.revenue * (1 + a.growth / 100) ** years
    nopat = sales * a.margin / 100 * (1 - a.tax / 100)
    flows = nopat * (1 - a.reinvest / 100)
    discounted = flows / (1 + a.wacc / 100) ** years
    terminal_flow = nopat[-1] * (1 + a.terminal / 100) * (1 - a.terminal / a.roic)
    pv_terminal = (
        terminal_flow / ((a.wacc - a.terminal) / 100) / (1 + a.wacc / 100) ** 5
    )
    ev = discounted.sum() + pv_terminal
    equity = (
        ev
        + row.cash
        + row.investments * a.investments / 100
        - row.debt
        - row.nci
        + a.adjustment
    )
    table = pd.DataFrame(
        {
            "Revenue": sales,
            "NOPAT": nopat,
            "Reinvestment": nopat - flows,
            "FCFF": flows,
            "PV of FCFF": discounted,
        },
        index=years + int(row.name),
    )
    return dict(
        table=table,
        terminal=pv_terminal,
        explicit=discounted.sum(),
        ev=ev,
        equity=equity,
        price=equity / row.shares,
        weight=100 * pv_terminal / ev,
    )


def sensitivity(row, a):
    def cell(w, g):
        try:
            return dcf(row, replace(a, wacc=w, terminal=g))["price"]
        except ValueError:
            return np.nan

    rates = [a.wacc + i for i in range(-2, 3)]
    growths = [a.terminal + i * 0.5 for i in range(-2, 3)]
    return pd.DataFrame(
        [[cell(w, g) for g in growths] for w in rates],
        columns=[f"{g:g}%" for g in growths],
        index=[f"{w:g}%" for w in rates],
    )


def multiples(row, price):
    if price <= 0:
        return {}
    cap = price * row.shares
    ev = cap + row.debt + row.nci - row.cash
    return {
        k: n / d if d > 0 else np.nan
        for k, n, d in [
            ("P/E", cap, row.profit),
            ("P/B", cap, row.equity),
            ("EV / EBITDA", ev, row.ebitda),
            ("P/S", cap, row.revenue),
        ]
    }
