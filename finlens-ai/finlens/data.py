"""Bundled data is read-only. Local imports and notes live outside the repository."""

import io
import os
import re
import sqlite3
import zipfile
from contextlib import closing
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parents[1] / "data"
SAMPLE = DATA / "statements.csv"
BUILTIN = {"SUNPHARMA": "Sun Pharma", "CIPLA": "Cipla"}
COLUMNS = SAMPLE.read_text().splitlines()[0].split(",")
SIGNED = {"profit", "equity", "ebit", "cfo", "cfi", "cff", "nci"}
DB = Path(os.getenv("FINLENS_HOME", Path.home() / ".finlens")) / "workspace.sqlite3"


def parse(blob, name):
    if len(blob) > 2_000_000:
        raise ValueError("Maximum statement file size is 2 MB.")
    try:
        if name.lower().endswith(".xlsx"):
            with zipfile.ZipFile(io.BytesIO(blob)) as archive:
                if sum(x.file_size for x in archive.infolist()) > 12_000_000:
                    raise ValueError("Workbook expands past 12 MB.")
            frame = pd.read_excel(
                io.BytesIO(blob), engine="openpyxl", dtype=str, nrows=501
            )
        elif name.lower().endswith(".csv"):
            frame = pd.read_csv(io.BytesIO(blob), dtype=str, nrows=501)
        else:
            raise ValueError("Choose CSV or XLSX.")
    except Exception as exc:
        raise ValueError(
            "Use a readable CSV or XLSX within the size limit. Put statements on the first sheet."
        ) from exc
    frame.columns = frame.columns.str.strip().str.lower()
    if frame.empty or len(frame) > 500:
        raise ValueError("Provide 1–500 annual rows.")
    if "rd" not in frame:
        frame["rd"] = np.nan
    missing = set(COLUMNS) - set(frame)
    extra = set(frame) - set(COLUMNS)
    if missing or extra or frame.columns.duplicated().any():
        raise ValueError(
            f"Match the template. Missing {sorted(missing)}. Unexpected {sorted(extra)}. No duplicate headings."
        )
    frame = frame[COLUMNS].copy()
    frame.ticker = frame.ticker.fillna("").str.strip().str.upper()
    if not frame.ticker.map(
        lambda x: bool(re.fullmatch("[A-Z][A-Z0-9._-]{0,19}", x))
    ).all():
        raise ValueError(
            "Start tickers with a letter. Use up to 20 letters, digits, dots, dashes or underscores."
        )
    for key in COLUMNS[1:]:
        column = pd.to_numeric(frame[key], errors="coerce")
        invalid = ~np.isfinite(column) | (column.abs() > 1e12)
        if key == "rd":
            invalid &= frame[key].notna()
        if key not in SIGNED:
            invalid |= column < 0
        if key in ["assets", "revenue", "shares"]:
            invalid |= column <= 0
        if invalid.any():
            raise ValueError(
                f"Check {key} on row {int(invalid.idxmax()) + 2}. Use plain numbers in crores, with capex as positive spend."
            )
        frame[key] = column
    if not (frame.year.between(1900, 2200) & frame.year.mod(1).eq(0)).all():
        raise ValueError("Provide four-digit financial year ends.")
    frame.year = frame.year.astype(int)
    if frame.duplicated(["ticker", "year"]).any():
        raise ValueError("Only one row per company and year is allowed.")
    if (
        (frame.current_assets > frame.assets + 0.05)
        | (
            frame.inventory + frame.receivables + frame.cash + frame.investments
            > frame.current_assets + 0.05
        )
        | (frame.equity + frame.nci + frame.current_liabilities > frame.assets + 0.05)
        | (frame.debt + frame.equity + frame.nci > frame.assets + 0.05)
    ).any():
        raise ValueError(
            "Balance sheet totals disagree. Check asset components, debt, equity and units."
        )
    return frame.sort_values(["ticker", "year"])


def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB, timeout=5)
    con.execute(
        "CREATE TABLE IF NOT EXISTS imports (ticker TEXT, year INTEGER, data TEXT, PRIMARY KEY(ticker,year))"
    )
    con.execute("CREATE TABLE IF NOT EXISTS notes (ticker TEXT PRIMARY KEY, body TEXT)")
    return con


def save(frame):
    if set(frame.ticker) & BUILTIN.keys():
        raise ValueError(
            "Built-in symbols are protected. Rename your copies, e.g. SUN_TEST."
        )
    with closing(connect()) as con, con:
        con.executemany(
            "INSERT OR REPLACE INTO imports VALUES (?,?,?)",
            [
                (
                    str(r.ticker),
                    int(r.year),
                    frame.loc[[i]].to_csv(index=False, header=False).strip(),
                )
                for i, r in frame.iterrows()
            ],
        )


def load():
    with closing(connect()) as con:
        rows = [row[0] for row in con.execute("SELECT data FROM imports")]
    parts = [
        pd.read_csv(DATA / "history.csv"),
        parse(SAMPLE.read_bytes(), "statements.csv"),
    ]
    if rows:
        parts.append(pd.read_csv(io.StringIO("\n".join(rows)), names=COLUMNS))
    return pd.concat(parts, ignore_index=True).sort_values(["ticker", "year"])


def note(ticker, body=None):
    with closing(connect()) as con, con:
        if body is not None:
            con.execute("INSERT OR REPLACE INTO notes VALUES (?,?)", (ticker, body))
        row = con.execute("SELECT body FROM notes WHERE ticker=?", (ticker,)).fetchone()
        return row[0] if row else ""


def remove(ticker):
    if ticker in BUILTIN:
        raise ValueError("Cannot remove built-in companies.")
    with closing(connect()) as con, con:
        con.execute("DELETE FROM imports WHERE ticker=?", (ticker,))
        con.execute("DELETE FROM notes WHERE ticker=?", (ticker,))
