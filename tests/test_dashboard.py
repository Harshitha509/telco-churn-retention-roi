"""Runs the whole dashboard without a browser and moves the sliders."""

import re
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parent.parent / "app" / "streamlit_app.py"


@pytest.fixture
def dashboard(monkeypatch):
    monkeypatch.syspath_prepend(str(APP.parent))  # streamlit run does this by itself
    page = AppTest.from_file(str(APP), default_timeout=60).run()
    assert not page.exception
    return page


def slider(page, label_start):
    return next(s for s in page.slider if s.label.startswith(label_start))


def metric(page, label):
    return next(m for m in page.metric if m.label == label).value


def test_default_view_matches_the_pipeline_results(dashboard):
    assert metric(dashboard, "Best share to contact") == "19.0%"
    assert metric(dashboard, "Net profit, test set") == "$4,988"
    assert metric(dashboard, "Customers in total") == "734"


def test_sliders_update_the_numbers(dashboard):
    slider(dashboard, "Save rate").set_value(30).run()
    slider(dashboard, "Smallest drop").set_value(5).run()
    assert not dashboard.exception
    assert metric(dashboard, "Best share to contact") == "27.6%"
    assert metric(dashboard, "Customers in total") == "2,854"
    assert dashboard.warning  # 5 points is below break-even


def test_extreme_assumptions_do_not_break_the_page(dashboard):
    slider(dashboard, "Save rate").set_value(1).run()
    assert not dashboard.exception
    assert metric(dashboard, "Best share to contact") == "0.0%"
    slider(dashboard, "Save rate").set_value(60).run()
    slider(dashboard, "Offer cost").set_value(5).run()
    assert not dashboard.exception


def test_page_text_says_dashboard_and_us_dollars(dashboard):
    shown = " ".join(
        str(element.value) for group in (dashboard.title, dashboard.markdown, dashboard.caption)
        for element in group
    )
    assert "US dollars" in shown
    assert not re.search(r"\bapps?\b", shown, re.IGNORECASE)
