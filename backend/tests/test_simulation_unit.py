from datetime import date

import pytest

from app.services import simulation as sim


class _Ev:
    def __init__(self, start, end, coef):
        self.date_start, self.date_end = start, end
        self.event = type("E", (), {"influence_coefficient": coef})()


def test_day_kpi_formulas():
    k = sim.day_kpi(bookings=8, capacity=10, price=100, fixed_cost=10, variable_cost=5)
    assert k.occupancy == 0.8 and k.revenue == 800 and k.adr == 100
    assert k.revpar == 80  # RevPAR = ADR × OCC
    assert k.profit == 800 - (10 * 10 + 5 * 8)


def test_adr_is_zero_without_bookings():
    k = sim.day_kpi(0, 10, 100, 0, 0)
    assert k.adr == 0 and k.revenue == 0 and k.occupancy == 0


def test_bookings_never_exceed_free_rooms_or_go_negative():
    assert sim.compute_bookings(demand=50, k=1.0, eps=0, free_rooms=10) == 10
    assert sim.compute_bookings(demand=2, k=1.0, eps=-30, free_rooms=10) == 0
    assert sim.compute_bookings(demand=5.4, k=1.0, eps=0, free_rooms=10) == 5


def test_stay_share_decreases_with_min_los():
    assert sim.stay_share(1) == pytest.approx(1.0)
    assert sim.stay_share(2) < sim.stay_share(1)
    assert sim.stay_share(3) < sim.stay_share(2)
    assert sim.stay_share(30) == 0


def test_event_coefficient_applies_only_inside_dates():
    events = [_Ev(date(2026, 7, 2), date(2026, 7, 3), 0.5), _Ev(date(2026, 7, 3), date(2026, 7, 4), -0.2)]
    assert sim.event_coefficient(events, date(2026, 7, 1)) == 1.0
    assert sim.event_coefficient(events, date(2026, 7, 2)) == pytest.approx(1.5)
    assert sim.event_coefficient(events, date(2026, 7, 3)) == pytest.approx(1.5 * 0.8)


def test_competitor_factor_penalizes_higher_price_and_is_clamped():
    cheap = sim.competitor_factor({"price_index": 1.0, "sensitivity": 0.5}, 100, 80)
    dear = sim.competitor_factor({"price_index": 1.0, "sensitivity": 0.5}, 100, 150)
    assert cheap > 1 > dear
    assert sim.competitor_factor({"sensitivity": 3}, 100, 1000) == sim.COMPETITOR_FACTOR_RANGE[0]
    assert sim.competitor_factor(None, 100, 100) == pytest.approx(1.0)


def test_noise_is_reproducible_per_seed():
    a = sim.noise(42, date(2026, 7, 1), 1, 2.0)
    assert a == sim.noise(42, date(2026, 7, 1), 1, 2.0)
    assert a != sim.noise(43, date(2026, 7, 1), 1, 2.0)
    assert a != sim.noise(42, date(2026, 7, 2), 1, 2.0)
