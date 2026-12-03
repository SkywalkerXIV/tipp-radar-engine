import pytest
from tippradar import live as L


def test_rem_share_start_and_end():
    assert L.rem_share(0) == pytest.approx(1.0)
    assert L.rem_share(90) == pytest.approx(0.03)
    assert L.rem_share(45) == pytest.approx(1 - (45 / 93) ** 1.15)


def test_value_from_is_fair_plus_5_percent_rounded_up():
    assert L.value_from(0.5) == pytest.approx(2.10)
    assert L.value_from(0.6) == pytest.approx(1.75)


def test_red_card_shifts_expected_goals():
    base = L.live_state(1.5, 1.2, 30, 0, 0)
    red = L.live_state(1.5, 1.2, 30, 0, 0, red_h=1)
    assert red["rh"] == pytest.approx(base["rh"] * 0.7)
    assert red["ra"] == pytest.approx(base["ra"] * 1.2)


def test_trailing_team_gets_ten_percent_more():
    s = L.live_state(1.5, 1.2, 60, 0, 1)
    plain = L.live_state(1.5, 1.2, 60, 1, 1)
    assert s["rh"] == pytest.approx(plain["rh"] * 1.1)


def test_late_lead_is_almost_certain_win():
    # 89. Minute: noch ~5 % der Torerwartung übrig, Gast drückt (+10 %) → ~7 % Ausgleichschance
    s = L.live_state(1.4, 1.4, 89, 1, 0)
    assert 0.90 < s["h"] < 0.96
    assert s["h"] + s["d"] + s["a"] == pytest.approx(1.0, abs=1e-6)


def test_next_goal_probabilities_add_up_with_no_goal():
    s = L.live_state(1.6, 1.0, 50, 0, 0)
    assert s["next_h"] + s["next_a"] + s["no_goal"] == pytest.approx(1.0)
    assert s["next_h"] > s["next_a"]


def test_press_share_uses_last_20_minutes():
    flow = [{"m0": 0, "m1": 40, "h": 10, "a": 10}, {"m0": 40, "m1": 60, "h": 2, "a": 6}]
    # Minuten 40–60: Druck 2 gegen 6 → Heim-Anteil 25 %
    assert L.press_share(flow, 60) == pytest.approx(0.25)


def test_press_share_none_when_data_old():
    flow = [{"m0": 0, "m1": 30, "h": 3, "a": 3}]
    assert L.press_share(flow, 60) is None
