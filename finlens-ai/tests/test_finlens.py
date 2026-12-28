import io
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
from pypdf import PdfReader

from finlens import data, research
from finlens.engine import (
    Assumptions,
    calculate,
    checks,
    dcf,
    multiples,
    sensitivity,
    wacc,
)
from finlens.report import make_pdf


class FinanceTests(unittest.TestCase):
    def setUp(self):
        self.raw = data.parse(data.SAMPLE.read_bytes(), "input.csv")
        self.x = calculate(self.raw[self.raw.ticker == "SUNPHARMA"])
        self.r = self.x.iloc[-1]

    def test_source_bridge(self):
        self.assertAlmostEqual(self.r.debt, (312.6 + 40503.5 + 3616.3 + 1840.8) / 10)
        self.assertAlmostEqual(
            self.x.iloc[0].debt, (25.2 + 3557.4 + 18671.1 + 1368.2) / 10
        )
        self.assertAlmostEqual(self.r.ebit, (164263.6 + 3389.1 - 19717.2) / 10)
        self.assertAlmostEqual(self.r.fcf, 8809.81)
        self.assertAlmostEqual(self.r.growth, 11.190138, places=5)
        self.assertAlmostEqual(self.r.current, 63860.29 / 22622.04)
        self.assertAlmostEqual(self.r.dso, 365 * (15509.67 + 13046.11) / 2 / 58462.04)
        self.assertEqual(len(checks(self.x)), 3)

    def test_peer(self):
        c = calculate(self.raw[self.raw.ticker == "CIPLA"]).iloc[-1]
        self.assertAlmostEqual(c.fcf, 3940.02 - 1599.33 - 1479.98)
        self.assertAlmostEqual(c.ebit, 5499.54 + 54.39 - 882.01)
        self.assertAlmostEqual(c.debt, 117.47 + 140.50 + 264.48 + 91.32)

    def test_dupont(self):
        for _, g in self.raw.groupby("ticker"):
            r = calculate(g).iloc[-1]
            self.assertAlmostEqual(r.margin * r.turnover * r.multiplier, r.roe)

    def test_skipped_year_and_zero(self):
        frame = self.x.reset_index()
        frame.loc[0, "year"] = 2021
        frame.loc[1, ["interest", "current_liabilities"]] = 0
        row = calculate(frame).iloc[-1]
        self.assertTrue(
            row[["roe", "growth", "current", "coverage", "turnover"]].isna().all()
        )

    def test_dcf_perpetuity(self):
        a = Assumptions(growth=0, margin=20, tax=25, reinvest=0, terminal=0, wacc=10)
        ev = self.r.revenue * 0.2 * 0.75 / 0.1
        result = dcf(self.r, a)
        self.assertAlmostEqual(result["ev"], ev)
        self.assertAlmostEqual(
            result["price"], (ev + 9770.51 - 4627.32 - 309.65) / 239.93
        )
        self.assertAlmostEqual(
            dcf(self.r, replace(a, investments=100))["equity"] - result["equity"],
            20933.45,
        )

    def test_dcf_guard_and_grid(self):
        for a in [Assumptions(wacc=4), Assumptions(roic=3), Assumptions(terminal=-1)]:
            with self.assertRaises(ValueError):
                dcf(self.r, a)
        a = Assumptions()
        grid = sensitivity(self.r, a)
        self.assertAlmostEqual(grid.iloc[2, 2], dcf(self.r, a)["price"])
        self.assertTrue(grid.iloc[:, 2].is_monotonic_decreasing)
        self.assertTrue(np.isnan(sensitivity(self.r, replace(a, wacc=5)).iloc[0, 2]))

    def test_multiples_and_wacc(self):
        self.assertAlmostEqual(wacc(6, 1, 5, 8, 20, 25), 10)
        self.assertEqual(multiples(self.r, 0), {})
        self.assertAlmostEqual(multiples(self.r, 100)["P/E"], 100 * 239.93 / 11479.42)

    def test_pdf_and_search(self):
        pdf = make_pdf(
            "SUNPHARMA", self.x, Assumptions(), notes="Inspect working capital."
        )
        reader = PdfReader(io.BytesIO(pdf))
        self.assertEqual(len(reader.pages), 3)
        self.assertIn("Inspect working capital", reader.pages[2].extract_text())
        parts = research.extract(pdf, "research.pdf")
        result = research.search("Inspect working capital", parts)
        self.assertIn("p. 3", result[0][0])
        self.assertEqual(research.search("zzxy", parts), [])

    def test_model_tool_roundtrip(self):
        first = MagicMock()
        first.json.return_value = {
            "message": {
                "role": "assistant",
                "tool_calls": [
                    {
                        "function": {
                            "name": "search_evidence",
                            "arguments": {"query": "tax"},
                        }
                    }
                ],
            }
        }
        second = MagicMock()
        second.json.return_value = {"message": {"content": "See tax [2]."}}
        with patch("finlens.research.requests.Session") as session:
            post = session.return_value.__enter__.return_value.post
            post.side_effect = [first, second]
            reply, refs = research.model_answer(
                "sales", [("p1", "sales"), ("p2", "tax")], "local"
            )
            self.assertEqual(len(refs), 2)
            self.assertEqual(reply, "See tax [2].")
            self.assertEqual(post.call_count, 2)
            self.assertNotIn("tools", post.call_args.kwargs["json"])

    def test_parse_excel(self):
        datafile = io.BytesIO()
        self.raw.to_excel(datafile, index=False, engine="openpyxl")
        self.assertAlmostEqual(
            data.parse(datafile.getvalue(), "book.xlsx").profit.sum(),
            self.raw.profit.sum(),
        )

    def test_malformed_inputs(self):
        for frame in [
            self.raw.drop(columns="profit"),
            pd.concat([self.raw, self.raw]),
            self.raw.assign(shares=0),
            self.raw.assign(ticker="=DANGEROUS"),
            self.raw.assign(capex=-5),
            self.raw.assign(cash=1e8),
            self.raw.assign(year=2025.2),
        ]:
            with self.assertRaises(ValueError):
                data.parse(frame.to_csv(index=False).encode(), "input.csv")

    def test_local_import(self):
        with (
            tempfile.TemporaryDirectory() as d,
            patch.object(data, "DB", Path(d) / "trial.sqlite3"),
        ):
            with self.assertRaises(ValueError):
                data.save(self.raw)
            frame = self.raw[self.raw.ticker == "CIPLA"].assign(ticker="DEMO")
            data.save(frame)
            data.save(frame.assign(profit=100.50))
            stored = data.load().query("ticker=='DEMO'")
            self.assertEqual(len(stored), 2)
            self.assertTrue(stored.rd.isna().all())
            self.assertAlmostEqual(stored.profit.sum(), 201.0)
            data.note("DEMO", "Review")
            data.remove("DEMO")
            self.assertEqual(data.note("DEMO"), "")
            self.assertEqual(len(data.load()), 20)
