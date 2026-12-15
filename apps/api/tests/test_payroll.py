from datetime import date
from fractions import Fraction

from homechef.money import format_money, round_half_up
from homechef.services.payroll import compute, deduction_minor


def _pay(records, adjustments=None, note=None, salary=60000, year=2026, month=12):
    return compute(staff_id=1, staff_name="Rosa", salary_minor=salary, currency="USD", year=year, month=month,
                   records=records, adjustments_minor=adjustments, adjustment_note=note)


def test_worked_example_two_absent_days():
    p = _pay({date(2026, 12, 3): "absent", date(2026, 12, 8): "absent"})
    assert p["days_in_month"] == 31
    assert p["deduction_minor"] == 3871  # round(60000 * 2 / 31) = round(3870.97)
    assert p["net_minor"] == 56129
    assert format_money(p["net_minor"], "USD") == "USD 561.29"


def test_worked_example_absent_and_half_day():
    p = _pay({date(2026, 12, 3): "absent", date(2026, 12, 4): "half_day"})
    assert p["unpaid_days"] == 1.5
    assert p["deduction_minor"] == 2903  # round(60000 * 1.5 / 31) = round(2903.23)
    assert p["net_minor"] == 60000 - 2903


def test_round_half_up_not_bankers():
    assert round_half_up(Fraction(5, 2)) == 3
    assert round_half_up(Fraction(1, 2)) == 1
    assert round_half_up(Fraction(-5, 2)) == -3
    assert round_half_up(Fraction(2499, 1000)) == 2
    assert deduction_minor(31, Fraction(1, 2), 31) == 1  # exactly 0.5 rounds up


def test_unrecorded_paid_days_and_counts():
    p = _pay({date(2026, 12, 6): "day_off", date(2026, 12, 7): "paid_leave"})
    assert p["deduction_minor"] == 0 and p["net_minor"] == 60000
    assert p["attendance_counts"]["present"] == 29
    assert p["attendance_counts"]["day_off"] == 1
    assert p["attendance_counts"]["paid_leave"] == 1
    assert sum(p["attendance_counts"].values()) == 31


def test_unpaid_leave_adjustments_and_floor():
    p = _pay({date(2026, 12, 1): "unpaid_leave"}, adjustments=-5000, note="Advance")
    assert p["deduction_minor"] == round_half_up(Fraction(60000, 31))
    assert p["net_minor"] == 60000 - 1935 - 5000
    assert {"label": "Adjustment: Advance", "amount_minor": -5000} in p["lines"]
    assert p["lines"][-1] == {"label": "Net pay", "amount_minor": p["net_minor"]}
    assert _pay({}, adjustments=-999999)["net_minor"] == 0
    assert _pay({}, adjustments=2500, note="Bonus")["net_minor"] == 62500


def test_february_days():
    p = _pay({date(2027, 2, 1): "absent"}, year=2027, month=2)
    assert p["days_in_month"] == 28
    assert p["deduction_minor"] == round_half_up(Fraction(60000, 28))
