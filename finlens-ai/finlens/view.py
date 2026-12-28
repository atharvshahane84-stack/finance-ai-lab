from html import escape
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from finlens.engine import LABEL, PERCENT, fmt

ROOT = Path(__file__).resolve().parents[1]
TEAL = "#0c8876"
BLUE = "#4566af"
INK = "#153c49"
COLORS = [TEAL, BLUE, "#d58033", "#895a9c", "#596a79", "#aa4c65"]


def section(title, caption=""):
    st.html(
        f'<div class="section">{escape(title)}</div>'
        + (f'<div class="sub">{escape(caption)}</div>' if caption else "")
    )


def cards(items):
    boxes = []
    for title, val, desc in items:
        boxes.append(
            f'<div class="kpi"><div class="kt">{escape(title)}</div><div class="kv">{escape(val)}</div><div class="ks">{desc}</div></div>'
        )
    st.html('<div class="kpis">' + "".join(boxes) + "</div>")


def delta(value, unit="%", label="YoY"):
    if pd.isna(value):
        return "No prior comparison"
    color = "pos" if value > 0 else "neg" if value < 0 else "flat"
    return f'<span class="{color}">{value:+.2f}{unit}</span> {label}'


def table(frame, first="Metric", focus=None):
    header = "".join(f"<th>{escape(str(v))}</th>" for v in [first, *frame.columns])
    body = ""
    for i, (index, values) in enumerate(frame.iterrows()):
        body += f"<tr><td>{escape(str(index))}</td>"
        for j, value in enumerate(values):
            css = ' class="focus"' if (i, j) == focus else ""
            body += f"<td{css}>{escape(str(value))}</td>"
        body += "</tr>"
    st.html(
        f'<div class="scroll"><table><thead><tr>{header}</tr></thead><tbody>{body}</tbody></table></div>'
    )


def financial_table(x, keys, first="Metric"):
    data = {LABEL[k]: [fmt(v, k) for v in x[k]] for k in keys}
    table(pd.DataFrame(data, index=[f"FY{y}" for y in x.index]).T, first)


def chart(fig, height=285, suffix="", horizontal=False):
    fig.update_layout(
        height=height,
        margin=dict(l=5, r=10, t=16, b=4),
        font=dict(family="Arial, sans-serif", size=12, color="#5b737e"),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        hovermode="y unified" if horizontal else "x unified",
        hoverlabel=dict(bgcolor="white", font_size=13),
        legend=dict(orientation="h", y=-0.16, x=0, traceorder="normal"),
        showlegend=len(fig.data) > 1,
        bargap=0.37,
    )
    fig.update_yaxes(
        gridcolor="#e6edef",
        zerolinecolor="#d1dddf",
        gridwidth=1,
        ticksuffix=suffix,
        automargin=True,
        tickformat=None if horizontal else ",.3~s",
    )
    fig.update_xaxes(showgrid=False, automargin=True, zerolinecolor="#d1dddf")
    st.plotly_chart(
        fig, theme=None, config={"displayModeBar": False, "scrollZoom": False}
    )


def trend(frame, keys, height=285):
    fig = go.Figure()
    for i, key in enumerate(keys):
        points = frame[key]
        years = ["FY" + str(y)[-2:] for y in frame.index]
        color = COLORS[i]
        props = dict(
            x=years,
            y=points,
            name=LABEL[key],
            hovertemplate="%{y:,.2f}"
            + ("%" if key in PERCENT else "")
            + "<extra></extra>",
        )
        if key in PERCENT or key in ("rd", "equity"):
            fig.add_trace(
                go.Scatter(
                    **props,
                    mode="lines+markers",
                    line=dict(width=3, color=color),
                    marker=dict(
                        size=8, color=color, line=dict(color="white", width=1.5)
                    ),
                    fill="tozeroy" if len(keys) == 1 else None,
                    fillcolor="rgba(12,136,118,0.08)",
                )
            )
        else:
            fig.add_trace(go.Bar(**props, marker_color=color, marker_cornerradius=5))
    chart(fig, height, "%" if keys[0] in PERCENT else "")


def reviews(items):
    if not items:
        st.caption(
            "No thresholds triggered on available data. Unavailable metrics are skipped."
        )
        return
    st.html(
        "".join(
            f'<div class="review"><i></i><div><strong>{escape(t)}</strong><div>{escape(d)}</div></div></div>'
            for t, d in items
        )
    )
