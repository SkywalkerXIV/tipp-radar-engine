import math
import pytest
from tippradar import goals as G


def test_poisson_pmf_basics():
    assert G.poisson_pmf(0, 1.3) == pytest.approx(math.exp(-1.3))
    assert sum(G.poisson_pmf(k, 2.7) for k in range(40)) == pytest.approx(1.0)


def test_dc_matrix_sums_to_one():
    M = G.dc_matrix(1.6, 1.1)
    assert sum(sum(r) for r in M) == pytest.approx(1.0, abs=1e-9)


def test_dc_matrix_without_rho_is_independent_poisson():
    M = G.dc_matrix(1.4, 0.9, rho=0.0, max_goals=15)
    assert M[2][1] == pytest.approx(G.poisson_pmf(2, 1.4) * G.poisson_pmf(1, 0.9), rel=1e-6)


def test_negative_rho_lifts_draws_00_and_11():
    a = G.dc_matrix(1.4, 1.0, rho=0.0)
    b = G.dc_matrix(1.4, 1.0, rho=-0.06)
    assert b[0][0] > a[0][0] and b[1][1] > a[1][1]
    assert b[1][0] < a[1][0] and b[0][1] < a[0][1]


def test_markets_are_consistent():
    m = G.markets(G.dc_matrix(1.6, 1.1))
    assert m["h"] + m["d"] + m["a"] == pytest.approx(1.0, abs=1e-9)
    assert m["over"][2.5] + m["under"][2.5] == pytest.approx(1.0, abs=1e-9)
    assert m["dc_1x"] == pytest.approx(m["h"] + m["d"])
    assert m["h"] > m["a"]
    assert 0 < m["btts"] < 1


def test_markets_btts_matches_definition():
    M = G.dc_matrix(1.3, 1.2)
    m = G.markets(M)
    p_h0 = sum(M[0][a] for a in range(len(M)))
    p_a0 = sum(M[h][0] for h in range(len(M)))
    assert m["btts"] == pytest.approx(1 - p_h0 - p_a0 + M[0][0], abs=1e-12)


def test_most_likely_score_is_reported():
    m = G.markets(G.dc_matrix(2.2, 0.6))
    assert m["score"] in ("2:0", "1:0")


def test_fit_lambdas_recovers_known_values():
    m = G.markets(G.dc_matrix(1.6, 1.1))
    lh, la = G.fit_lambdas(m["h"], m["d"], m["a"], m["over"][2.5])
    assert lh == pytest.approx(1.6, abs=0.02)
    assert la == pytest.approx(1.1, abs=0.02)


def test_fit_lambdas_from_1x2_only_matches_1x2():
    m = G.markets(G.dc_matrix(1.8, 0.9))
    lh, la = G.fit_lambdas(m["h"], m["d"], m["a"])
    m2 = G.markets(G.dc_matrix(lh, la))
    for k in ("h", "d", "a"):
        assert m2[k] == pytest.approx(m[k], abs=0.01)
