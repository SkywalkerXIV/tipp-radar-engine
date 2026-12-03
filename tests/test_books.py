import statistics

import pytest

from tippradar import books as B
from tippradar.odds import devig_power

PIN = {"h": 2.05, "d": 3.55, "a": 3.90}
BOOKS = {
    "Pinnacle": PIN,
    "Tipico": {"h": 2.00, "d": 3.40, "a": 3.70},
    "bet365": {"h": 2.10, "d": 3.40, "a": 3.60},
    "Unibet": {"h": 2.00, "d": 3.60, "a": 3.75},
}


def test_fair_chance_comes_from_pinnacle_when_listed():
    out = B.compare_books(BOOKS)
    exp = devig_power([PIN["h"], PIN["d"], PIN["a"]])
    assert [out["fair"][k] for k in ("h", "d", "a")] == pytest.approx(exp)
    assert out["fair_src"] == "Pinnacle"


def test_betfair_exchange_counts_as_sharp_reference():
    books = {k: v for k, v in BOOKS.items() if k != "Pinnacle"}
    books["Betfair Exchange"] = {"h": 2.08, "d": 3.50, "a": 3.85}
    assert B.compare_books(books)["fair_src"] == "Betfair Exchange"


def test_without_sharp_book_fair_chance_is_median_of_devigged_books():
    books = {k: v for k, v in BOOKS.items() if k != "Pinnacle"}
    out = B.compare_books(books)
    dv = [devig_power([o["h"], o["d"], o["a"]]) for o in books.values()]
    med = [statistics.median(col) for col in zip(*dv)]
    s = sum(med)
    assert [out["fair"][k] for k in ("h", "d", "a")] == pytest.approx([m / s for m in med])
    assert out["fair_src"].startswith("Median aus 3")


def test_best_price_and_its_bookmaker_per_outcome():
    out = B.compare_books(BOOKS)
    assert out["best"]["h"] == {"odd": 2.10, "book": "bet365"}
    assert out["best"]["a"] == {"odd": 3.90, "book": "Pinnacle"}


def test_user_bookmaker_price_and_edge_case_insensitive():
    out = B.compare_books(BOOKS, user_book="tipico")
    assert out["user"]["book"] == "Tipico"
    assert out["user"]["h"]["odd"] == 2.00
    assert out["user"]["h"]["edge"] == pytest.approx(out["fair"]["h"] * 2.00 - 1)


def test_user_is_none_when_bookmaker_not_listed():
    assert B.compare_books({k: v for k, v in BOOKS.items() if k != "Tipico"})["user"] is None


def test_value_lists_only_outcomes_with_enough_edge_sorted():
    out = B.compare_books(BOOKS, min_edge=0.0)
    edges = [v["edge"] for v in out["value"]]
    assert edges == sorted(edges, reverse=True)
    assert all(e >= 0.0 for e in edges)
    assert out["value"][0]["outcome"] == "h" and out["value"][0]["book"] == "bet365"
    assert out["value"][0]["user_odd"] == 2.00
    assert B.compare_books(BOOKS, min_edge=0.5)["value"] == []


def test_enough_needs_four_bookmakers():
    assert B.compare_books(BOOKS)["enough"] is True
    three = dict(list(BOOKS.items())[:3])
    assert B.compare_books(three)["enough"] is False


def test_accepts_comma_decimals_and_skips_broken_prices():
    books = {"Pinnacle": {"over": "1,95", "under": "1,95"}, "Tipico": {"over": "2,00", "under": None}}
    out = B.compare_books(books)
    assert out["fair"]["over"] == pytest.approx(0.5)
    assert out["best"]["over"] == {"odd": 2.0, "book": "Tipico"}
    assert out["user"]["under"] is None
    assert out["n_books"] == 2


def test_margin_per_complete_bookmaker():
    out = B.compare_books(BOOKS)
    assert out["margins"]["Pinnacle"] == pytest.approx(1 / 2.05 + 1 / 3.55 + 1 / 3.90 - 1)
