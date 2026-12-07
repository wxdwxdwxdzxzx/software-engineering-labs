"""U-01..U-37: one minimum module, domain.cents, with independent expected values."""

from decimal import localcontext

import pytest
from marketplace.domain import BusinessError


@pytest.mark.parametrize(
    "value,allow_zero,expected",
    [
        pytest.param("1", False, 100, id="U-01-integer"),
        pytest.param("12.3", False, 1230, id="U-02-one-decimal"),
        pytest.param("12.34", False, 1234, id="U-03-two-decimals"),
        pytest.param("0.01", False, 1, id="U-04-minimum"),
        pytest.param("999999.99", False, 99999999, id="U-05-maximum"),
        pytest.param(" 12.34 ", False, 1234, id="U-06-spaces"),
        pytest.param("1e2", False, 10000, id="U-07-scientific"),
        pytest.param("0", True, 0, id="U-08-zero-allowed"),
        pytest.param("1.230", False, 123, id="U-09-trailing-zero"),
        pytest.param("0" * 127 + "1", False, 100, id="U-10-length128"),
        pytest.param(12, False, 1200, id="U-11-integer-type"),
        pytest.param("0.000", True, 0, id="U-12-zero-trailing"),
        pytest.param("1.00000000000000000000000000000", False, 100, id="U-13-exact-long"),
        pytest.param("-0", True, 0, id="U-14-negative-zero"),
    ],
)
def test_accepted_amount(value, allow_zero, expected, amount_observer):
    assert amount_observer(value, allow_zero=allow_zero) == expected


@pytest.mark.parametrize(
    "value,allow_zero",
    [
        pytest.param("0", False, id="U-15-zero-rejected"),
        pytest.param("-1", False, id="U-16-negative"),
        pytest.param("1000000", False, id="U-17-over-limit"),
        pytest.param("1.231", False, id="U-18-third-decimal"),
        pytest.param("", False, id="U-19-empty"),
        pytest.param("abc", False, id="U-20-text"),
        pytest.param("NaN", False, id="U-21-nan"),
        pytest.param("Infinity", False, id="U-22-infinity"),
        pytest.param("1e999999999999999999999", False, id="U-23-exponent-overflow"),
        pytest.param("1" * 129, False, id="U-24-length129"),
        pytest.param(None, False, id="U-25-none"),
        pytest.param(True, False, id="U-26-bool"),
        pytest.param("0.001", False, id="U-27-below-minimum"),
        pytest.param("0.001", True, id="U-28-fraction-cent"),
        pytest.param("1e-999999", False, id="U-29-tiny"),
        pytest.param("sNaN", True, id="U-30-snan"),
        pytest.param([], False, id="U-31-list"),
        pytest.param("1.00000000000000000000000000001", False, id="U-32-BASE01-context-rounding"),
        pytest.param("1.23000000000000000000000000001", False, id="U-33-BASE01-long-fraction"),
        pytest.param("0" * 128 + "1", False, id="U-34-overlong-leading-zero"),
        pytest.param("-0.01", True, id="U-35-negative-allowed-zero"),
    ],
)
def test_rejected_amount(value, allow_zero, amount_observer):
    with pytest.raises(BusinessError):
        amount_observer(value, allow_zero=allow_zero)


def test_U36_does_not_inherit_low_ambient_precision(amount_observer):
    with localcontext() as context:
        context.prec = 6
        assert amount_observer("999999.99") == 99999999
        assert context.prec == 6


def test_U37_long_fraction_rejected_with_low_ambient_precision(amount_observer):
    with localcontext() as context:
        context.prec = 6
        with pytest.raises(BusinessError):
            amount_observer("1.00000000000000000000000000001")
