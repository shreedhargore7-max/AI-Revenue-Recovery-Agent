import pytest

from app.agent import mcp_tools
from app.config import is_dry_run
from app.money import paise_to_rupees, rupees_to_paise


@pytest.mark.parametrize(
    "rupees, paise",
    [(1, 100), (25000, 2500000), (499.99, 49999), ("8500.50", 850050), (0.29, 29)],
)
def test_rupees_to_paise(rupees, paise):
    assert rupees_to_paise(rupees) == paise


@pytest.mark.parametrize("bad", [0, -5, "abc", float("nan"), None])
def test_bad_amounts_are_refused(bad):
    with pytest.raises(ValueError):
        rupees_to_paise(bad)


def test_paise_to_rupees():
    assert paise_to_rupees(850050) == 8500.50


@pytest.mark.parametrize(
    "call, field",
    [
        (lambda: mcp_tools.mcp_razorpay_create_order(200, receipt="R1"), "amount"),
        (lambda: mcp_tools.mcp_razorpay_create_payment_link(200, "x"), "amount"),
        (lambda: mcp_tools.mcp_razorpay_payment_link_upi_create(200, "x"), "amount"),
        (lambda: mcp_tools.mcp_razorpay_capture_payment("pay_1", 200), "amount"),
        (lambda: mcp_tools.mcp_razorpay_create_refund("pay_1", 200), "amount"),
        (lambda: mcp_tools.mcp_razorpay_initiate_payment(200), "amount"),
        (lambda: mcp_tools.mcp_razorpay_create_qr_code(200), "payment_amount"),
    ],
)
def test_every_write_tool_sends_paise(monkeypatch, call, field):
    sent = []
    monkeypatch.setattr(
        mcp_tools, "execute_razorpay_tool", lambda name, args: sent.append(args)
    )
    call()
    assert sent[0][field] == 20000


def test_practice_mode_is_on_until_keys_are_set(monkeypatch):
    assert is_dry_run() is True
    monkeypatch.setenv("RAZORPAY_KEY_ID", "id")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "secret")
    assert is_dry_run() is False
    monkeypatch.setenv("RAZORPAY_DRY_RUN", "true")
    assert is_dry_run() is True
