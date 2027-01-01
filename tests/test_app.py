"""Clicks through the real Streamlit app, without any API key."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app.agent import mcp_tools

APP = Path(__file__).resolve().parents[1] / "app" / "streamlit" / "streamlit_app.py"


@pytest.fixture
def app():
    app = AppTest.from_file(str(APP), default_timeout=60).run()
    assert not app.exception
    return app


@pytest.fixture
def sent(monkeypatch):
    calls = []

    def razorpay(name, args):
        calls.append((name, args))
        return '{"id": "plink_1"}'

    monkeypatch.setattr(mcp_tools, "execute_razorpay_tool", razorpay)
    return calls


def go_live(monkeypatch):
    monkeypatch.setenv("RAZORPAY_KEY_ID", "id")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "secret")


def say(app, text):
    app.chat_input[0].set_value(text).run()
    assert not app.exception
    return app.session_state.messages[-1]["content"]


def test_risky_payments_question_works_without_keys(app):
    reply = say(app, "Which payments are at risk?")
    assert "Transactions analyzed: 10" in reply
    assert "pay_DEMO007" in reply


def test_recovery_without_keys_is_practice_only(app, sent):
    assert "pay_DEMO003" in say(app, "Recover the highest-priority payment")
    assert "Practice mode" in say(app, "YES")
    assert sent == []


def test_approved_recovery_reaches_razorpay_once(app, sent, monkeypatch):
    go_live(monkeypatch)
    say(app, "Recover the highest-priority payment")
    assert sent == []
    assert "Created a ₹8,500.00 payment link" in say(app, "YES")
    assert len(sent) == 1
    name, args = sent[0]
    assert name == "create_payment_link"
    assert args["amount"] == 850000
    assert args["reference_id"] == "pay_DEMO003"

    # Asking again moves to the next payment instead of repeating this one.
    assert "pay_DEMO008" in say(app, "Recover the highest-priority payment")


def test_no_cancels(app, sent, monkeypatch):
    go_live(monkeypatch)
    say(app, "Recover the highest-priority payment")
    assert "cancelled" in say(app, "NO")
    assert sent == []


def test_razorpay_failure_is_shown_as_failure(app, monkeypatch):
    go_live(monkeypatch)

    def refuse(name, args):
        raise RuntimeError("401 Unauthorized")

    monkeypatch.setattr(mcp_tools, "execute_razorpay_tool", refuse)
    say(app, "Recover the highest-priority payment")
    reply = say(app, "YES")
    assert "not completed" in reply
    assert "401" in reply


def test_amount_with_commas(app, sent, monkeypatch):
    go_live(monkeypatch)
    say(app, "Create a payment link for ₹25,000")
    say(app, "YES")
    assert sent[0][1]["amount"] == 2500000


def test_explains_one_risky_payment(app):
    reply = say(app, "Why is pay_DEMO007 risky?")
    assert "5 failed payment attempts" in reply


def test_follow_up_after_a_recovery_request(app):
    say(app, "Recover the highest-priority payment")
    say(app, "NO")
    assert "4 failed payment attempts" in say(app, "Why was pay_DEMO001 skipped?")
