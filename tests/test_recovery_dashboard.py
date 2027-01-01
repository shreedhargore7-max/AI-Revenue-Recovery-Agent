from app.revenue_recovery.agent_node import (
    analyze_revenue_recovery,
    load_sample_payments,
)
from app.revenue_recovery.recovery_dashboard import (
    build_recovery_dashboard_metrics,
)


def test_dashboard_matches_the_risk_engine_and_the_policy():
    analysis = analyze_revenue_recovery(load_sample_payments())
    metrics = build_recovery_dashboard_metrics(analysis)

    assert metrics["total_transactions"] == 10
    assert metrics["revenue_at_risk"] == (
        analysis["risk_summary"]["total_revenue_at_risk"]
    )
    # Only pay_DEMO003 and pay_DEMO008 are within the recovery policy.
    assert metrics["eligible_transactions"] == 2
    assert metrics["eligible_amount"] == 11500
    assert metrics["approval_required"] == 2
