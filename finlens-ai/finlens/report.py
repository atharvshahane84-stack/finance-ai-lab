"""Print-ready, selectable-text research brief."""

from io import BytesIO

import pandas as pd
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen.canvas import Canvas

from finlens.engine import LABEL, checks, dcf, fmt, sensitivity


def summary(x):
    r = x.iloc[-1]
    if len(x) < 2 or x.index[-2] != r.name - 1:
        return f"FY{r.name} sales reached INR {r.revenue:,.1f} crore. Net margin was {r.margin:.2f}%. Add the previous year for a growth comparison."
    p = x.iloc[-2]
    direction = "rose" if r.growth >= 0 else "fell"
    cash_change = r.fcf - p.fcf
    cash = f"Cash after capex was INR {r.fcf:,.1f} crore."
    if pd.notna(cash_change):
        movement = "increased" if cash_change >= 0 else "decreased"
        cash = f"Cash after capex {movement} by INR {abs(cash_change):,.1f} crore to INR {r.fcf:,.1f} crore."
    return (
        f"FY{r.name} revenue {direction} {abs(r.growth):.1f}% year over year. Net margin moved from "
        f"{p.margin:.2f}% to {r.margin:.2f}%. " + cash
    )


def make_pdf(ticker, x, a, peer=None, notes=""):
    stream = BytesIO()
    c = Canvas(stream, pagesize=A4)
    r = x.iloc[-1]
    c.setTitle(f"FinLens AI | {ticker} FY{r.name}")
    c.setAuthor("FinLens AI")
    ink = "#11343e"
    teal = "#077a67"
    muted = "#526c75"
    white = "#ffffff"
    pages = 0

    def text(left, y, value, size=10, bold=False, color=ink, right=False, width=510):
        font = "Helvetica-Bold" if bold else "Helvetica"
        value = (
            str(value).replace("₹", "INR ").encode("cp1252", "replace").decode("cp1252")
        )
        size = min(size, size * width / max(c.stringWidth(value, font, size), 1))
        c.setFillColor(color)
        c.setFont(font, size)
        (c.drawRightString if right else c.drawString)(left, y, value)

    def page(label):
        nonlocal pages
        if pages:
            c.showPage()
        pages += 1
        c.setFillColor(ink)
        c.rect(0, 754, 596, 88, fill=1, stroke=0)
        text(40, 808, "FINLENS    /    EQUITY RESEARCH", 10, True, "#88efd2")
        text(40, 774, label, 23, True, white)
        text(555, 808, f"{ticker}   /   FY{r.name}", 10, True, white, True)
        text(
            40,
            26,
            "Educational model   /   INR crore unless stated   /   No live prices",
            9,
            False,
            muted,
        )
        text(555, 26, str(pages), 10, True, teal, True)
        return 721

    def heading(y, label):
        text(40, y, label, 14, True, teal)
        return y - 22

    def prose(y, s):
        for line in simpleSplit(s.replace("₹", "INR "), "Helvetica", 10.5, 506):
            text(40, y, line, 10.5)
            y -= 15
        return y - 9

    def grid(y, header, rows, first=156):
        space = (510 - first) / (len(header) - 1)
        for j, row in enumerate([header] + rows):
            c.setFillColor("#dceeea" if j == 0 else "#f1f6f6" if j % 2 else white)
            c.rect(39, y - 7, 516, 21, fill=1, stroke=0)
            for i, value in enumerate(row):
                text(
                    46 if i == 0 else 546 - (len(header) - 1 - i) * space,
                    y,
                    value,
                    9.5,
                    j == 0,
                    ink,
                    i != 0,
                    first - 10 if i == 0 else space - 5,
                )
            y -= 21
        return y - 13

    y = page("Operating performance")
    y = prose(y, summary(x))
    recent = x.tail(5)
    y = heading(y, "Financial history")
    keys = [
        "revenue",
        "profit",
        "margin",
        "roe",
        "op_margin",
        "de",
        "current",
        "dso",
        "cfo",
        "capex",
        "fcf",
    ]
    y = grid(
        y,
        ["Measure"] + [f"FY{i}" for i in recent.index],
        [[LABEL[k]] + [fmt(v, k) for v in recent[k]] for k in keys],
    )
    y = heading(y, "Peer snapshot" if peer is not None else "Ratio snapshot")
    obs = [r] if peer is None else [r, peer]
    keys = ["growth", "margin", "roe", "current", "de", "turnover"]
    y = grid(
        y,
        ["Company", "Growth", "Margin", "ROE", "Current", "D/E", "Turnover"],
        [[o.ticker] + [fmt(o[k], k) for k in keys] for o in obs],
        111,
    )
    y = heading(y, "Coverage and conventions")
    for o in obs:
        source = {
            "SUNPHARMA": "Sun Pharma FY26 annual report, pp. 5, 238–241 and 243–244.",
            "CIPLA": "Cipla FY26 annual report, ten-year highlights and consolidated statements.",
        }.get(o.ticker, "Local user import, unverified.")
        y = prose(y, o.ticker + "  /  " + source)
    prose(
        y,
        "Dashes mark missing inputs or undefined ratios. ROE uses average owners’ equity. Cash after capex excludes business acquisitions. See project methodology for the full calculation basis.",
    )

    y = page("Cash flow valuation")
    result = dcf(r, a)
    y = heading(
        y, f"Illustrative model value   /   INR {result['price']:,.2f} per share"
    )
    y = prose(
        y,
        f"Revenue growth {a.growth:g}%  |  EBIT margin {a.margin:g}%  |  Tax {a.tax:g}%  |  Reinvestment {a.reinvest:g}% of NOPAT",
    )
    y = prose(
        y,
        f"WACC {a.wacc:g}%  |  Terminal growth {a.terminal:g}%  |  Terminal ROIC {a.roic:g}%  |  Excess investments {a.investments:g}%",
    )
    df = result["table"]
    y = grid(
        y,
        ["FY", *df.columns],
        [[str(i)] + [fmt(v) for v in row] for i, row in df.iterrows()],
        62,
    )
    y = heading(y, "Equity bridge")
    y = grid(
        y,
        ["Component", "INR cr"],
        [
            [k, fmt(v)]
            for k, v in [
                ("PV of explicit cash flows", result["explicit"]),
                ("PV of terminal cash flows", result["terminal"]),
                ("Enterprise value", result["ev"]),
                (
                    "Cash plus excess investments",
                    r.cash + r.investments * a.investments / 100,
                ),
                ("Debt and minority interests", -r.debt - r.nci),
                ("Other adjustments", a.adjustment),
                ("Owners’ equity value", result["equity"]),
                ("Closing shares (crore)", r.shares),
            ]
        ],
        260,
    )
    y = heading(y, "Sensitivity   /   INR per share")
    s = sensitivity(r, a)
    y = grid(
        y,
        ["WACC / growth", *s.columns],
        [[i] + [fmt(v) for v in row] for i, row in s.iterrows()],
        115,
    )
    prose(
        y,
        f"Terminal value accounts for {result['weight']:.1f}% of EV. Assumptions are illustrative. The model uses fiscal year-end discounting and terminal reinvestment equal to growth divided by ROIC.",
    )
    y = page("Research notebook")
    y = heading(y, "Review points")
    for title, detail in checks(x) or [
        ("No threshold triggered", "Checks are limited to the supplied data.")
    ]:
        text(40, y, title, 11, True)
        y = prose(y - 17, detail) - 6
    y = heading(y, "Analyst notes")
    for para in (notes or "No analyst notes saved.").splitlines():
        for line in simpleSplit(para.replace("₹", "INR "), "Helvetica", 10.5, 505):
            if y < 62:
                y = page("Analyst notes, continued")
            text(40, y, line, 10.5)
            y -= 15
        y -= 4
    c.save()
    return stream.getvalue()
