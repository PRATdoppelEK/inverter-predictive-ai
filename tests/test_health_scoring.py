"""Tests for the health-scoring logic and the Streamlit demo.

They check that the scoring behaves as the README describes. They do not
show that the scores predict real failures: that needs field data.
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import streamlit_app as app

APP_FILE = str(Path(__file__).resolve().parent.parent / "streamlit_app.py")

# function, healthy inputs, badly worn inputs (same argument order as the function)
COMPONENTS = [
    (app.capacitor_health, (5, 1000, 8, 45), (25, 750, 20, 75)),
    (app.igbt_health, (95, 120, 0.15, 1.8), (150, 280, 0.32, 2.5)),
    (app.fan_health, (2800, 1.5, 1.2, 35), (2200, 7.0, 1.9, 80)),
    (app.insulation_health, (100, 2, 4.0), (10, 50, 1.0)),
]
IDS = ["capacitor", "igbt", "fan", "insulation"]


@pytest.mark.parametrize("score, healthy, worn", COMPONENTS, ids=IDS)
def test_healthy_part_scores_100_and_worn_part_is_critical(score, healthy, worn):
    assert score(*healthy) == 100
    assert 0 <= score(*worn) < 30


@pytest.mark.parametrize("score, healthy, worn", COMPONENTS, ids=IDS)
def test_each_signal_getting_worse_lowers_the_score(score, healthy, worn):
    for i, bad_value in enumerate(worn):
        inputs = list(healthy)
        inputs[i] = bad_value
        assert score(*inputs) < score(*healthy), f"signal {i} has no effect"


@pytest.mark.parametrize("score, healthy, worn", COMPONENTS, ids=IDS)
def test_score_stays_in_range_for_extreme_wear(score, healthy, worn):
    extreme = [w + 10 * (w - h) for h, w in zip(healthy, worn)]
    assert 0 <= score(*extreme) <= 100


def test_one_failing_part_pulls_down_overall_health():
    # 0.7 * weighted average + 0.3 * weakest part
    assert app.overall_health(100, 100, 100, 100) == 100
    assert app.overall_health(100, 0, 100, 100) == pytest.approx(45.5)


@pytest.mark.parametrize(
    "health, priority",
    [(0, "P0"), (29.9, "P0"), (30, "P1"), (49.9, "P1"), (50, "P2"),
     (69.9, "P2"), (70, "P3"), (84.9, "P3"), (85, "P4"), (100, "P4")],
)
def test_priority_limits_match_readme(health, priority):
    assert app.get_priority(health)[0] == priority


def test_history_is_complete_and_repeatable():
    history = app.generate_history()
    assert history.groupby("unit_id").size().tolist() == [app.DAYS] * 20
    assert history["health"].between(0, 100).all()
    app.generate_history.clear()
    assert history.equals(app.generate_history())


def test_parts_do_not_all_wear_at_the_same_rate():
    fleet = app.fleet_today()
    assert len(fleet) == 20
    assert set(fleet["weakest"]) == set(app.PARTS)
    assert fleet["weakest"].value_counts().max() <= 10


def test_forecast_follows_a_straight_trend():
    falling = [80 - 0.1 * d for d in range(100)]
    assert app.forecast(falling, 50) == pytest.approx(80 - 0.1 * 149)


def test_days_to_limit():
    assert app.days_to_limit([40.0] * 100) == 0
    assert app.days_to_limit([90.0] * 100) is None
    # last value 70.1, falling 0.1 a day: passes 50 after 202 days
    assert app.days_to_limit([80 - 0.1 * d for d in range(100)]) == 202


def test_forecast_beats_assuming_nothing_changes_on_the_demo_data():
    result = app.check_forecast()
    assert result["trend"] < result["no_change"]


@pytest.mark.parametrize("page", [0, 1, 2, 3], ids=["fleet", "history", "readings", "how"])
def test_every_page_opens_without_an_error(page):
    at = AppTest.from_file(APP_FILE, default_timeout=60).run()
    nav = at.sidebar.radio[0]
    nav.set_value(nav.options[page]).run()
    assert not at.exception


def test_site_filter_and_every_unit_page_work():
    at = AppTest.from_file(APP_FILE, default_timeout=60).run()
    for site in app.SITES:
        at.multiselect[0].set_value([site]).run()
        assert not at.exception
        assert at.metric[0].value == "4"
    at.sidebar.radio[0].set_value("Unit history").run()
    for unit in at.selectbox[0].options:
        at.selectbox[0].set_value(unit).run()
        assert not at.exception
