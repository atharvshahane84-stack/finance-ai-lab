"""FinLens AI · single-user local research dashboard."""

import hashlib
import re
from dataclasses import replace
from html import escape

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from finlens import data, research
from finlens.engine import (
    GROUPS,
    LABEL,
    RATIOS,
    Assumptions,
    calculate,
    checks,
    dcf,
    fmt,
    multiples,
    sensitivity,
    wacc,
)
from finlens.report import make_pdf, summary
from finlens.view import (
    COLORS,
    ROOT,
    cards,
    chart,
    delta,
    financial_table,
    reviews,
    section,
    table,
    trend,
)

st.set_page_config(
    page_title="FinLens AI · Equity research",
    page_icon="◩",
    layout="wide",
    initial_sidebar_state="auto",
)
st.html("<style>" + (ROOT / "static/style.css").read_text() + "</style>")
state = st.session_state
state.setdefault("page", "Overview")
state.setdefault("models", {})
state.setdefault("prices", {})
state.setdefault("documents", {})
state.setdefault("answers", {})

raw = data.load()
names = list(data.BUILTIN) + sorted(set(raw.ticker) - data.BUILTIN.keys())
display = lambda t: data.BUILTIN.get(t, t)
if state.get("company") not in names:
    state.company = names[0]


def switch(page):
    state.page = page


def navigate(items):
    for name, icon in items:
        st.button(
            name,
            icon=f":material/{icon}:",
            key="nav" + name,
            width="stretch",
            type="primary" if state.page == name else "tertiary",
            on_click=switch,
            args=(name,),
        )


with st.sidebar:
    st.html(
        '<div class="brand"><div class="mark"><i></i><i></i><i></i></div><div>FinLens <b>AI</b></div></div>'
    )
    ticker = st.selectbox("Company", names, key="company", format_func=display)
    st.html('<div class="smallhead">ANALYSIS</div>')
    navigate(
        [
            ("Overview", "space_dashboard"),
            ("Financials", "table_chart"),
            ("Peer comparison", "compare_arrows"),
            ("Valuation", "calculate"),
        ]
    )
    st.html('<div class="smallhead">RESEARCH</div>')
    navigate(
        [
            ("Research desk", "manage_search"),
            ("Reports", "description"),
            ("Data manager", "database"),
        ]
    )
    st.html(
        '<div class="foot"><span>●</span> &nbsp; Local workspace<br>INR crore &nbsp; · &nbsp; Annual data</div>'
    )

x = calculate(raw[raw.ticker == ticker])
r = x.iloc[-1]
year = int(r.name)
company = display(ticker)
flags = checks(x)
page = state.page
default = Assumptions(margin=max(1.0, min(90.0, round(float(r.op_margin), 2))))
a = state.models.get(ticker, default)
title = company if page == "Overview" else page
sub = {
    "Overview": "Consolidated financial performance"
    if ticker in data.BUILTIN
    else "Imported financial performance",
    "Financials": "Annual statements, ratio analysis and DuPont decomposition",
    "Valuation": "Five-year discounted cash flow model · Illustrative scenarios",
    "Peer comparison": "Compare companies over the same financial year",
    "Research desk": "Search evidence, review disclosures and record your conclusions",
    "Reports": "Prepare a research brief with your assumptions and notes",
    "Data manager": "Manage local statements and review the sources",
}[page]
h1, h2 = st.columns([4, 1], vertical_alignment="center")
with h1:
    st.html(
        f'<div class="eyebrow">{escape(ticker)} &nbsp; / &nbsp; {escape(page if page == "Overview" else company)}</div>'
        f'<div class="headline">{escape(title)}</div><div class="sub">{sub} &nbsp; · &nbsp; FY{year} &nbsp; · &nbsp; ₹ crore</div>'
    )
with h2:
    if page != "Reports":
        st.button(
            "Report",
            icon=":material/file_download:",
            width="stretch",
            on_click=switch,
            args=("Reports",),
            type="primary",
        )
    else:
        st.button("Overview", on_click=switch, args=("Overview",), width="stretch")


def overview():
    prior = x.iloc[-2] if len(x) > 1 and x.index[-2] == year - 1 else None
    cards(
        [
            ("Revenue", "₹" + fmt(r.revenue, digits=0), delta(r.growth)),
            ("Net profit", "₹" + fmt(r.profit, digits=0), delta(r.profit_growth)),
            (
                "Net margin",
                fmt(r.margin, "margin", 2),
                delta(r.margin - prior.margin, " pp")
                if prior is not None
                else "Profit / revenue",
            ),
            (
                "Return on equity",
                fmt(r.roe, "roe", 2),
                delta(r.roe - prior.roe, " pp")
                if prior is not None
                else "Requires opening equity",
            ),
        ]
    )
    left, right = st.columns([1.6, 1])
    with left, st.container(border=True, key="panel_trend"):
        col, control = st.columns([1.2, 1])
        with col:
            section("Operating trends", "Annual figures · ₹ crore")
        with control:
            span = st.segmented_control(
                "Window",
                ["3Y", "5Y", "10Y"],
                default="5Y",
                required=True,
                label_visibility="collapsed",
            )
        window = x.loc[year - int(span[:-1]) + 1 :]
        trend(window, ["revenue", "profit"], 300)
        if len(window) > 1 and window.revenue.iloc[0] > 0:
            years = year - window.index[0]
            rate = 100 * ((r.revenue / window.revenue.iloc[0]) ** (1 / years) - 1)
            st.caption(
                f"FY{window.index[0]}–{year}  •  Revenue CAGR {rate:.2f}% over {years} years"
            )
        else:
            st.caption("Import earlier years to see growth.")
    with right, st.container(border=True, key="panel_margin"):
        section("Net profit margin", "Profit to owners as a share of revenue")
        trend(window, ["margin"], 300)
        st.caption(
            f"Period high {window.margin.max():.2f}%  •  Low {window.margin.min():.2f}%"
        )
    st.html(
        '<div class="insight"><div class="eyebrow">Analyst snapshot</div>'
        + escape(summary(x))
        + "</div>"
    )
    lft, rgt = st.columns([1.1, 1])
    with lft, st.container(border=True, key="panel_cash"):
        section(
            "Cash generation", "Reported operating cash less capital spending · ₹ crore"
        )
        trend(x.dropna(subset=["cfo"]).tail(5), ["cfo", "capex", "fcf"], 245)
    with rgt, st.container(border=True, key="panel_red"):
        section(
            "Items to investigate", "Rule-based checks on the latest financial year"
        )
        reviews(flags)
    st.caption(
        "Source details and definitions are in Data manager. A dash means the required data is unavailable."
    )


def financials():
    kind = st.segmented_control(
        "View",
        ["Statements", "Ratios", "DuPont"],
        default="Statements",
        required=True,
        label_visibility="collapsed",
    )
    if kind == "DuPont":
        section(
            "Three-step return on equity",
            f"FY{year} · Net margin × asset turnover × equity multiplier",
        )
        cards(
            [
                (LABEL[k], fmt(r[k], k, 3), d)
                for k, d in [
                    ("margin", "Profit / revenue"),
                    ("turnover", "Sales / average assets"),
                    ("multiplier", "Average assets / average equity"),
                    ("roe", "Profit / average equity"),
                ]
            ]
        )
        if pd.isna(r.multiplier) or pd.isna(r.turnover):
            st.info(
                "The full decomposition needs two adjacent years of positive assets and equity."
            )
        else:
            st.success(
                f"Reconciled ROE   {r.margin:.3f}% × {r.turnover:.3f} × {r.multiplier:.3f} = {r.roe:.2f}% using unrounded factors."
            )
        with st.container(border=True, key="panel_roe"):
            section("Return on equity")
            trend(x, ["roe"])
        return
    n = (
        st.select_slider(
            "Years shown", options=list(range(1, len(x) + 1)), value=min(len(x), 5)
        )
        if len(x) > 1
        else 1
    )
    shown = x.tail(n).iloc[::-1]
    for name in RATIOS if kind == "Ratios" else list(GROUPS)[:3]:
        section(name)
        financial_table(shown, GROUPS[name])
    st.caption(
        "Blank inputs stay unavailable (—). Returns and activity metrics that need average balances require consecutive years. Capex is a positive spend."
    )
    st.download_button(
        "Download financials · CSV",
        x.to_csv().encode("utf-8-sig"),
        f"{ticker}-metrics.csv",
        "text/csv",
    )


def peers():
    options = [i for i in names if i != ticker]
    peerlist = st.multiselect(
        "Comparison companies",
        options,
        default=options[:1],
        format_func=display,
        max_selections=5,
        key="peers" + ticker,
    )
    frames = {i: calculate(raw[raw.ticker == i]) for i in [ticker] + peerlist}
    shared = sorted(
        set.intersection(*(set(f.index) for f in frames.values())), reverse=True
    )
    if not shared or not peerlist:
        st.info("Select at least one peer with an overlapping financial year.")
        return
    c1, c2 = st.columns([1, 2])
    fy = c1.selectbox("Common year", shared, format_func=lambda y: f"FY{y}")
    keys = [
        "margin",
        "growth",
        "roe",
        "revenue",
        "profit",
        "current",
        "de",
        "turnover",
        "conversion",
        "dso",
        "op_margin",
    ]
    key = c2.selectbox("Compare metric", keys, format_func=LABEL.get)
    df = pd.DataFrame({display(t): f.loc[fy] for t, f in frames.items()}).T
    with st.container(border=True, key="panel_peers"):
        section(LABEL[key], f"FY{fy} · Companies with available data")
        available = df[key].dropna()
        if not available.empty:
            fig = go.Figure(
                go.Bar(
                    y=available.index,
                    x=available,
                    orientation="h",
                    text=[fmt(v, key) for v in available],
                    textposition="auto",
                    marker_color=COLORS[: len(available)],
                    marker_cornerradius=5,
                )
            )
            chart(fig, max(172, len(available) * 60), horizontal=True)
        else:
            st.caption("No data for this metric in the selected year.")
        table(
            pd.DataFrame(
                {name: [fmt(row[k], k) for k in keys] for name, row in df.iterrows()},
                index=[LABEL[k] for k in keys],
            )
        )
    section(
        "Trading multiples",
        f"Enter comparable FY{fy} prices in ₹ per share. Zero leaves the price unavailable.",
    )
    prices = {}
    for t, col in zip(frames, st.columns(len(frames))):
        prices[t] = col.number_input(
            display(t),
            min_value=0.0,
            value=state.prices.get((t, fy), 0.0),
            key=f"price{t}:{fy}",
            step=1.0,
        )
        state.prices[t, fy] = prices[t]
    out = {
        display(t): multiples(f.loc[fy], prices[t])
        for t, f in frames.items()
        if prices[t]
    }
    if out:
        table(pd.DataFrame(out).map(lambda v: fmt(v, "current")), "Multiple")
        st.caption(
            "Uses closing shares and cash only in the EV bridge. Non-positive denominators and missing inputs show —."
        )


def valuation():
    global a
    with st.expander("WACC calculator · optional"):
        c = st.columns(3)
        rf = c[0].number_input("Risk-free rate (%)", 0.0, 30.0, 6.5)
        beta = c[1].number_input("Equity beta", 0.0, 5.0, 0.9)
        premium = c[2].number_input("Market risk premium (%)", 0.0, 30.0, 5.0)
        debt = c[0].number_input("Cost of debt (%)", 0.0, 40.0, 8.0)
        mix = c[1].number_input("Debt weight (%)", 0.0, 100.0, 10.0)
        tax = c[2].number_input("Marginal tax (%)", 0.0, 90.0, 25.0)
        rate = wacc(rf, beta, premium, debt, mix, tax)
        st.write(
            f"Indicative WACC **{rate:.2f}%** · CAPM cost of equity **{rf + beta * premium:.2f}%**"
        )
        if st.button("Use calculated WACC", disabled=not 0.1 <= rate <= 100):
            state["m_wacc" + ticker] = round(rate, 2)
    section(
        "Operating assumptions",
        "Percentages are editable examples. The starting EBIT margin uses the latest inputs, bounded to 1–90%.",
    )
    columns = st.columns(3)
    values = {}
    for i, (k, label, low, high) in enumerate(
        [
            ("growth", "Annual revenue growth (%)", -90, 100),
            ("margin", "EBIT margin (%)", 0.1, 100),
            ("tax", "Cash tax rate (%)", 0, 95),
            ("reinvest", "NOPAT reinvested (%)", 0, 100),
            ("wacc", "WACC (%)", 0.1, 100),
            ("terminal", "Terminal growth (%)", 0, 30),
            ("roic", "Terminal ROIC (%)", 0.1, 100),
            ("investments", "Excess current investments (%)", 0, 100),
            ("adjustment", "Other net adjustments (₹ cr)", -1e9, 1e9),
        ]
    ):
        field = "m_" + k + ticker
        if field not in state:
            state[field] = float(getattr(a, k))
        values[k] = columns[i % 3].number_input(
            label,
            float(low),
            float(high),
            step=0.5 if k != "adjustment" else 100.0,
            key=field,
        )
    a = Assumptions(**values)
    state.models[ticker] = a

    def reset():
        state.models[ticker] = default
        for field, v in vars(default).items():
            state["m_" + field + ticker] = float(v)

    st.button("Reset assumptions", on_click=reset)
    try:
        result = dcf(r, a)
    except ValueError as exc:
        st.error(str(exc))
        return
    cards(
        [
            (
                "Model value / share",
                "₹" + fmt(result["price"]),
                "Illustrative, at fiscal year end",
            ),
            ("Enterprise value", fmt(result["ev"], digits=0), "₹ crore"),
            ("Equity value", fmt(result["equity"], digits=0), "₹ crore"),
            (
                "Terminal value share",
                fmt(result["weight"], "margin"),
                "Of enterprise value",
            ),
        ]
    )
    if result["weight"] > 75:
        st.warning(
            "More than 75% of EV comes from the terminal period. Stress-test growth and the discount rate."
        )
    if result["equity"] <= 0:
        st.warning(
            "This bridge implies no positive residual for shareholders. Review leverage and assumptions."
        )
    with st.container(border=True, key="panel_scenarios"):
        section(
            "Scenario analysis",
            "Downside and upside shift sales growth by ±3 pp and EBIT margin by ±2 pp.",
        )
        cases = {}
        for name, d in [("Downside", -1), ("Base", 0), ("Upside", 1)]:
            stage = replace(
                a, growth=a.growth + 3 * d, margin=min(100, max(0.1, a.margin + 2 * d))
            )
            value = dcf(r, stage)
            cases[name] = [
                fmt(stage.growth, "growth"),
                fmt(stage.margin, "margin"),
                fmt(value["ev"]),
                fmt(value["price"]),
            ]
        table(
            pd.DataFrame(
                cases, index=["Growth", "EBIT margin", "EV (₹ cr)", "₹ / share"]
            ),
            "Assumption",
        )
        section(
            "Sensitivity · ₹ per share",
            "Rows vary WACC and columns vary terminal growth. Invalid combinations show —.",
        )
        table(sensitivity(r, a).map(fmt), "WACC / g", (2, 2))
    section("Five-year cash flows", "Year-end discounting · ₹ crore")
    table(result["table"].map(fmt), "FY")
    section("From operations to equity")
    bridge = [
        ("PV of forecast FCFF", result["explicit"]),
        ("PV of terminal value", result["terminal"]),
        ("Enterprise value", result["ev"]),
        ("Cash", r.cash),
        ("Excess investments", r.investments * a.investments / 100),
        ("Less debt", -r.debt),
        ("Less minority interest", -r.nci),
        ("Other adjustments", a.adjustment),
        ("Equity value", result["equity"]),
        ("Shares (crore)", r.shares),
        ("Value / share (₹)", result["price"]),
    ]
    table(
        pd.DataFrame(
            {"Amount": [fmt(v) for _, v in bridge]}, index=[k for k, _ in bridge]
        ),
        "Bridge",
    )
    st.caption(
        "Cash is treated as excess. Adjust for operating cash, investments and other claims explicitly. Terminal reinvestment = growth / ROIC. This simplified model is for educational use."
    )


def desk():
    st.caption(
        "Built-in source notes are short analyst paraphrases. Add a full filing or call transcript for a deeper search."
    )
    docs = state.documents.setdefault(ticker, {})
    with st.expander(f"Documents · {len(docs)} added this session", expanded=not docs):
        doc = st.file_uploader(
            "Add a text-based PDF or UTF-8 transcript",
            type=["pdf", "txt", "md"],
            max_upload_size=25,
            key="doc" + ticker,
        )
        if doc and st.button("Index document", type="primary"):
            try:
                with st.spinner("Extracting text locally…"):
                    key = hashlib.sha256(doc.getvalue()).hexdigest()
                    docs[key] = (doc.name, research.extract(doc.getvalue(), doc.name))
                    state.answers.pop(ticker, None)
                st.rerun()
            except Exception:
                st.error(
                    "Could not extract text. Use an unlocked, searchable PDF up to 600 pages or a UTF-8 text file."
                )
        for key, (name, parts) in list(docs.items()):
            st.text(f"{name} · {len(parts)} passages")
            if st.button("Remove document", key="remove" + key):
                del docs[key]
                state.answers.pop(ticker, None)
                st.rerun()
    chunks = research.evidence(
        ticker, x, [part for name, items in docs.values() for part in items]
    )
    mode = st.radio("Research mode", ["Evidence search", "Ask Ollama"], horizontal=True)
    if mode == "Ask Ollama":
        st.caption(
            "Requires Ollama running on this computer with a tool-capable model. The local endpoint receives your query and retrieved passages. Use an installed local model for private material."
        )
        model = st.text_input("Installed Ollama model", value="qwen3:4b", max_chars=80)
    question = st.text_input(
        "Research question",
        value="Why did cash flow change? What happened to receivables and capex?",
        max_chars=700,
        key="q" + ticker,
    )
    if st.button(
        "Search sources" if mode == "Evidence search" else "Generate answer",
        type="primary",
        disabled=not question.strip(),
    ):
        results = research.search(question, chunks)
        answer = ""
        if mode == "Ask Ollama":
            try:
                if (
                    not re.fullmatch(r"[A-Za-z0-9._/-]+(:[A-Za-z0-9._-]+)?", model)
                    or "cloud" in model.lower()
                ):
                    raise ValueError()
                with st.spinner("Reviewing evidence with Ollama…"):
                    answer, results = research.model_answer(question, chunks, model)
            except Exception:
                st.warning(
                    "No AI answer received. Check Ollama, model name and tool support. Showing local evidence."
                )
        state.answers[ticker] = (question, answer, results)
    if ticker in state.answers:
        prompt, answer, results = state.answers[ticker]
        st.text(prompt)
        if answer:
            section(
                "AI draft", "Verify every reference. Model output can contain errors."
            )
            st.text(answer)
        if not results:
            st.info(
                "No matching text. Try a shorter keyword or index another document."
            )
        for i, (label, body) in enumerate(results, 1):
            with st.expander(f"[{i}] {label}", expanded=i == 1):
                st.text(body)
    else:
        section("Source notes")
        for label, body in research.BRIEFS.get(ticker, []):
            with st.expander(label):
                st.text(body)
    section(
        "Analyst notebook",
        "Saved notes are local and included in the PDF. Document uploads stay in this session.",
    )
    notes = st.text_area(
        "Thesis, evidence and open questions",
        value=data.note(ticker),
        height=160,
        max_chars=3000,
        key="notes" + ticker,
    )
    if st.button("Save notes"):
        data.note(ticker, notes)
        st.success("Saved to this workspace.")


def reports():
    notes = data.note(ticker)
    section(
        "Equity research brief",
        "Includes historical figures, peer context, model inputs, sensitivity, risk checks and saved notes.",
    )
    st.html(
        '<div class="insight"><div class="eyebrow">Executive summary</div>'
        + escape(summary(x))
        + "</div>"
    )
    try:
        result = dcf(r, a)
    except ValueError as exc:
        st.error(str(exc))
        st.button("Review assumptions", on_click=switch, args=("Valuation",))
        return
    candidates = [
        t for t in names if t != ticker and year in set(raw[raw.ticker == t].year)
    ]
    peer = st.selectbox(
        "Peer in report",
        [None] + candidates,
        index=int(bool(candidates)),
        format_func=lambda t: display(t) if t else "None",
        key="reportpeer" + ticker,
    )
    peer_row = calculate(raw[raw.ticker == peer]).loc[year] if peer else None
    st.caption(
        f"Model assumptions · Growth {a.growth:g}% · EBIT margin {a.margin:g}% · WACC {a.wacc:g}% · Terminal growth {a.terminal:g}%"
    )
    if notes:
        st.text(notes)
    else:
        st.caption(
            "No saved notes. Write and save a thesis in Research desk to include it."
        )
    st.caption(
        "PDF notes use Latin characters. Download the UTF-8 text file to preserve any additional scripts."
    )
    pdf = make_pdf(ticker, x, a, peer_row, notes)
    b1, b2, b3 = st.columns(3)
    b1.download_button(
        "Download PDF",
        pdf,
        f"{ticker}-FY{year}-brief.pdf",
        "application/pdf",
        type="primary",
        width="stretch",
    )
    b2.download_button(
        "Financials CSV",
        x.to_csv().encode("utf-8-sig"),
        f"{ticker}-financials.csv",
        "text/csv",
        width="stretch",
    )
    b3.download_button(
        "Forecast CSV",
        result["table"].to_csv(index_label="Year").encode("utf-8-sig"),
        f"{ticker}-forecast.csv",
        "text/csv",
        width="stretch",
    )
    if notes:
        st.download_button(
            "Notes · UTF-8", notes.encode(), f"{ticker}-notes.txt", "text/plain"
        )


def manager():
    section(
        "Import statements",
        "Use one row per symbol and fiscal year. Currency and share counts are in crores.",
    )
    example = (
        data.SAMPLE.read_text()
        .replace("SUNPHARMA", "EXAMPLE_A")
        .replace("CIPLA", "EXAMPLE_B")
    )
    st.download_button(
        "Download example template · CSV", example, "finlens-template.csv", "text/csv"
    )
    with st.expander("Column guide"):
        table(
            pd.DataFrame(
                {"Meaning": [LABEL.get(k, k.title()) for k in data.COLUMNS]},
                index=data.COLUMNS,
            ),
            "Field",
        )
        st.caption(
            "All columns except rd are required. Use positive capex and finance cost, signed net flows, owners’ equity and attributable profit. Investments are current only. Debt includes leases."
        )
    uploaded = st.file_uploader(
        "Annual statements · first worksheet or CSV",
        type=["csv", "xlsx"],
        max_upload_size=2,
    )
    if uploaded:
        try:
            incoming = data.parse(uploaded.getvalue(), uploaded.name)
            st.dataframe(incoming, hide_index=True)
            overlap = len(incoming.merge(raw, on=["ticker", "year"]))
            st.caption(
                f"{len(incoming)} rows · {overlap} existing rows with these symbols and years will be replaced."
            )
            if st.button("Save to local database", type="primary"):
                data.save(incoming)
                for symbol in incoming.ticker.unique():
                    state.answers.pop(symbol, None)
                    state.models.pop(symbol, None)
                state["success"] = "Import saved. Select your company in the sidebar."
                st.rerun()
        except ValueError as exc:
            st.error(str(exc))
    if "success" in state:
        st.success(state.pop("success"))
    section("Workspace coverage")
    coverage = []
    for t, g in raw.groupby("ticker"):
        coverage.append(
            [
                f"FY{g.year.min()}–{g.year.max()}",
                len(g),
                g.assets.count(),
                "Bundled" if t in data.BUILTIN else "Local",
            ]
        )
    table(
        pd.DataFrame(
            coverage,
            index=sorted(names),
            columns=["Period", "Annual rows", "Detailed rows", "Origin"],
        ),
        "Ticker",
    )
    if ticker not in data.BUILTIN:
        with st.expander("Remove selected import"):
            confirm = st.checkbox(f"Delete all imported years and notes for {ticker}")
            if st.button("Delete company", disabled=not confirm):
                data.remove(ticker)
                state.prices = {
                    key: v for key, v in state.prices.items() if key[0] != ticker
                }
                for k in ["answers", "models", "documents"]:
                    state[k].pop(ticker, None)
                st.rerun()
    section("Sources & methodology")
    st.markdown((ROOT / "docs/methodology.md").read_text(encoding="utf-8"))


{
    "Overview": overview,
    "Financials": financials,
    "Peer comparison": peers,
    "Valuation": valuation,
    "Research desk": desk,
    "Reports": reports,
    "Data manager": manager,
}[page]()
