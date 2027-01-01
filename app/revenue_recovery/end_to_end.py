"""The one path from analysed payments to an executed recovery.

    analysis -> policy -> strategy -> human approval -> guardrails -> execution

The Streamlit app and the tests both use this module, so what is tested is
what runs.
"""

import json
from typing import Any, Callable

from app.revenue_recovery import audit
from app.revenue_recovery.guardrails import (
    evaluate_execution_guardrails,
    register_executed_operation,
)
from app.revenue_recovery.mcp_executor import recovery_executor
from app.revenue_recovery.recovery_workflow import (
    ALLOWED_RECOVERY_ACTIONS,
    STATUS_EXECUTED,
    analyze_recovery_opportunity,
    check_recovery_policy,
    execute_recovery,
    request_recovery_approval,
    select_workflow_strategy,
)

EVENT_EXECUTED = "RECOVERY_EXECUTED"
MODE_LIVE = "live"


def load_executed_operations() -> set[str]:
    """Recoveries already sent to Razorpay, read back from the audit log.

    Reading the log (instead of keeping a set in memory) means a restart
    cannot cause the same payment to be recovered twice.
    """
    executed: set[str] = set()
    if not audit.AUDIT_FILE.exists():
        return executed
    for line in audit.AUDIT_FILE.read_text(encoding="utf-8").splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("event_type") == EVENT_EXECUTED and event.get("status") == MODE_LIVE:
            register_executed_operation(
                event.get("payment_id"), event.get("action"), executed
            )
    return executed


def plan_recovery(
    analysis: dict,
    policy: dict | None = None,
    executed_operations: set[str] | None = None,
) -> dict:
    """Pick the highest-priority payment that policy allows us to recover.

    Returns {"opportunity": ... or None, "skipped": [...]}, where `skipped`
    explains every higher-priority payment that was passed over.
    """
    if executed_operations is None:
        executed_operations = load_executed_operations()

    payments = {
        payment.get("payment_id"): payment
        for payment in analysis.get("payments", [])
    }
    skipped = []

    for decision in analysis.get("prioritized_decisions", []):
        payment_id = decision.get("payment_id")
        action = decision.get("action")
        payment = payments.get(payment_id)
        if payment is None or action not in ALLOWED_RECOVERY_ACTIONS:
            continue

        opportunity = select_workflow_strategy(
            check_recovery_policy(analyze_recovery_opportunity(payment), policy)
        )
        if f"{payment_id}:{action}" in executed_operations:
            reason = "A recovery payment link was already created."
        elif not opportunity.get("strategy_allowed"):
            reason = opportunity.get("policy_reason", "Not allowed by policy.")
        else:
            return {"opportunity": opportunity, "skipped": skipped}

        skipped.append(
            {
                "payment_id": payment_id,
                "amount": payment.get("amount", 0),
                "reason": reason,
            }
        )

    return {"opportunity": None, "skipped": skipped}


def execute_recovery_plan(
    plan: dict,
    *,
    approved: bool,
    dry_run: bool = True,
    executor: Callable[..., Any] | None = None,
    executed_operations: set[str] | None = None,
) -> dict:
    """Carry out a plan after the human answered. Every outcome is audited."""
    opportunity = plan.get("opportunity")
    if not opportunity:
        return _outcome("NO_OPPORTUNITY", "No payment is eligible for recovery.")

    payment = opportunity["payment"]
    action = opportunity["decision"]["action"]

    def finish(event_type: str, status: str, reason: str, **extra) -> dict:
        audit.record_recovery_event(
            event_type=event_type,
            payment_id=payment.get("payment_id"),
            action=action,
            status=extra.get("mode", status),
            amount=payment.get("amount"),
            details=reason,
        )
        return _outcome(status, reason, **extra)

    if approved is not True:
        return finish("RECOVERY_REJECTED", "REJECTED", "The merchant did not approve.")

    if executed_operations is None:
        executed_operations = load_executed_operations()
    guard = evaluate_execution_guardrails(
        payment, action, approved, executed_operations=executed_operations
    )
    if not guard["allowed"]:
        return finish("RECOVERY_EXECUTION_BLOCKED", "BLOCKED", guard["reason"])

    def run_live(payment: dict, action: str) -> dict:
        return recovery_executor(payment=payment, action=action, dry_run=False)

    result = execute_recovery(
        request_recovery_approval(opportunity, approved=True),
        executor=executor or run_live,
        dry_run=dry_run,
    )
    reason = result.get("execution_reason", "")
    if result.get("status") != STATUS_EXECUTED:
        return finish("RECOVERY_EXECUTION_FAILED", "FAILED", reason)
    if dry_run:
        return finish("RECOVERY_DRY_RUN", "DRY_RUN", reason, mode="dry_run")

    register_executed_operation(
        payment.get("payment_id"), action, executed_operations
    )
    return finish(
        EVENT_EXECUTED,
        "EXECUTED",
        reason,
        executed=True,
        mode=MODE_LIVE,
        result=result["execution"]["result"],
    )


def _outcome(status: str, reason: str, *, executed: bool = False, **extra) -> dict:
    return {"status": status, "executed": executed, "reason": reason, **extra}
