"""The path the app uses: plan -> approval -> guardrails -> execution."""

import json

import pytest

from app.revenue_recovery import audit
from app.revenue_recovery.agent_node import (
    analyze_revenue_recovery,
    load_sample_payments,
)
from app.revenue_recovery.end_to_end import (
    execute_recovery_plan,
    load_executed_operations,
    plan_recovery,
)


def payment(payment_id, amount, failed_attempts):
    return {
        "payment_id": payment_id,
        "amount": amount,
        "currency": "INR",
        "status": "failed",
        "failed_attempts": failed_attempts,
        "attempts": failed_attempts + 1,
        "previous_successes": 4,
    }


OVER_LIMIT = payment("pay_OVERLIMIT", 20000, failed_attempts=4)
RECOVERABLE = payment("pay_RECOVERABLE", 8500, failed_attempts=2)


@pytest.fixture
def plan():
    return plan_recovery(analyze_revenue_recovery([OVER_LIMIT, RECOVERABLE]))


class Executor:
    def __init__(self, result=None):
        self.calls = []
        self.result = result or {"success": True, "link": "plink_1"}

    def __call__(self, payment, action):
        self.calls.append(payment["payment_id"])
        return self.result


def audit_events():
    return [
        json.loads(line)["event_type"]
        for line in audit.AUDIT_FILE.read_text(encoding="utf-8").splitlines()
    ]


def test_plan_skips_payment_over_the_attempt_limit(plan):
    assert plan["opportunity"]["payment"]["payment_id"] == "pay_RECOVERABLE"
    assert [item["payment_id"] for item in plan["skipped"]] == ["pay_OVERLIMIT"]
    assert "maximum allowed failed" in plan["skipped"][0]["reason"]


def test_demo_data_has_a_recoverable_payment():
    plan = plan_recovery(analyze_revenue_recovery(load_sample_payments()))
    assert plan["opportunity"]["payment"]["payment_id"] == "pay_DEMO003"
    assert len(plan["skipped"]) == 4


def test_nothing_runs_without_approval(plan):
    executor = Executor()
    outcome = execute_recovery_plan(
        plan, approved=False, dry_run=False, executor=executor
    )
    assert outcome["status"] == "REJECTED"
    assert executor.calls == []
    assert audit_events() == ["RECOVERY_REJECTED"]


def test_dry_run_sends_nothing(plan):
    executor = Executor()
    outcome = execute_recovery_plan(
        plan, approved=True, dry_run=True, executor=executor
    )
    assert outcome["status"] == "DRY_RUN"
    assert outcome["executed"] is False
    assert executor.calls == []
    assert load_executed_operations() == set()


def test_same_payment_is_never_recovered_twice(plan):
    executor = Executor()
    first = execute_recovery_plan(
        plan, approved=True, dry_run=False, executor=executor
    )
    second = execute_recovery_plan(
        plan, approved=True, dry_run=False, executor=executor
    )
    assert first["status"] == "EXECUTED"
    assert second["status"] == "BLOCKED"
    assert executor.calls == ["pay_RECOVERABLE"]

    # The next plan moves on and says why.
    next_plan = plan_recovery(analyze_revenue_recovery([RECOVERABLE]))
    assert next_plan["opportunity"] is None
    assert "already created" in next_plan["skipped"][0]["reason"]


def test_failure_is_reported_as_failure_and_can_be_retried(plan):
    failing = Executor({"success": False, "reason": "401 Unauthorized"})
    outcome = execute_recovery_plan(
        plan, approved=True, dry_run=False, executor=failing
    )
    assert outcome["status"] == "FAILED"
    assert outcome["executed"] is False
    assert "401" in outcome["reason"]
    assert load_executed_operations() == set()
    assert audit_events() == ["RECOVERY_EXECUTION_FAILED"]


def test_nothing_to_recover():
    plan = plan_recovery(analyze_revenue_recovery([OVER_LIMIT]))
    outcome = execute_recovery_plan(plan, approved=True, dry_run=False)
    assert outcome["status"] == "NO_OPPORTUNITY"
