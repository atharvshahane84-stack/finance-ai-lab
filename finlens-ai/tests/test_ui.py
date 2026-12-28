import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from finlens import data

APP = str(Path(__file__).resolve().parents[1] / "app.py")


class Workflow(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        patcher = patch.object(data, "DB", Path(home.name) / "workspace.sqlite3")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.app = AppTest.from_file(APP, default_timeout=15).run()
        self.assertFalse(self.app.exception)

    def page(self, name):
        self.app.button(key="nav" + name).click().run()
        self.assertFalse(self.app.exception)

    def test_pages(self):
        for name in (
            "Financials",
            "Peer comparison",
            "Valuation",
            "Reports",
            "Research desk",
            "Data manager",
            "Overview",
        ):
            self.page(name)
        self.app.selectbox(key="company").select("CIPLA").run()
        self.assertFalse(self.app.exception)
        self.page("Valuation")
        self.app.number_input(key="m_waccCIPLA").set_value(3.0).run()
        self.assertTrue(self.app.error)
        self.app.number_input(key="m_waccCIPLA").set_value(10.0).run()
        self.assertFalse(self.app.error)
        self.page("Reports")
        self.assertFalse(self.app.error)

    def test_notes_and_search(self):
        self.page("Research desk")
        next(w for w in self.app.button if w.label == "Search sources").click().run()
        self.assertTrue(self.app.session_state["answers"]["SUNPHARMA"][2])
        self.app.text_area[0].set_value("Follow cash conversion").run()
        next(w for w in self.app.button if w.label == "Save notes").click().run()
        self.assertEqual(data.note("SUNPHARMA"), "Follow cash conversion")
