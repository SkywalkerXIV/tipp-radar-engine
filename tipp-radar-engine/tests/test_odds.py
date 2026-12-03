import math
import pytest
from tippradar import odds as O


def test_implied_is_inverse_of_odds():
    assert O.implied([2.0, 4.0]) == pytest.approx([0.5, 0.25])


def test_overround_of_fair_book_is_zero():
    assert O.overround([2.0, 2.0]) == pytest.approx(0.0)


def test_overround_of_typical_book():
    # 1/1.9 + 1/1.9 = 1.0526 -> 5,26 % Marge
    assert O.overround([1.9, 1.9]) == pytest.approx(0.05263, abs=1e-4)


@pytest.mark.parametrize("fn", [O.devig_multiplicative, O.devig_power, O.devig_shin])
def test_devig_sums_to_one(fn):
    p = fn([1.55, 4.2, 6.0])
    assert sum(p) == pytest.approx(1.0, abs=1e-9)
    assert all(0 < x < 1 for x in p)


@pytest.mark.parametrize("fn", [O.devig_multiplicative, O.devig_power, O.devig_shin])
def test_devig_symmetric_book_gives_equal_chances(fn):
    assert fn([1.9, 1.9]) == pytest.approx([0.5, 0.5], abs=1e-9)


def test_power_method_takes_more_margin_from_longshot_than_multiplicative():
    o = [1.30, 5.0, 11.0]
    mult = O.devig_multiplicative(o)
    powr = O.devig_power(o)
    assert powr[2] < mult[2]          # Außenseiter wird kleiner
    assert powr[0] > mult[0]          # Favorit wird größer


def test_power_method_solves_its_equation():
    o = [1.30, 5.0, 11.0]
    p = O.devig_power(o)
    # p_i = (1/o_i)^k für ein gemeinsames k
    k = math.log(p[0]) / math.log(1 / o[0])
    for pi, oi in zip(p, o):
        assert pi == pytest.approx((1 / oi) ** k, rel=1e-6)


def test_shin_on_fair_book_returns_implied():
    assert O.devig_shin([2.0, 4.0, 4.0]) == pytest.approx([0.5, 0.25, 0.25], abs=1e-9)


def test_price_edge():
    assert O.price_edge(0.5, 2.1) == pytest.approx(0.05)
    assert O.price_edge(0.25, 3.6) == pytest.approx(-0.10)
