"""The real MCP client against a real MCP server running on this machine.

The server stands in for mcp.razorpay.com, so these tests cover the whole
route to Razorpay: authentication, the protocol, units and errors.
"""

import json
import socket
import threading
import time

import pytest
import uvicorn
from mcp.server import MCPServer
from mcp_types import CallToolResult, TextContent

from app.agent import mcp_tools
from app.agent.razorpay_tools import RazorpayToolError
from app.config import ConfigurationError
from app.revenue_recovery import agent_node
from app.revenue_recovery.mcp_executor import recovery_executor

received = []


def build_server():
    server = MCPServer(name="razorpay-stand-in", version="1")

    @server.tool(name="create_payment_link")
    async def create_payment_link(
        amount: int, currency: str, description: str = "", reference_id: str = ""
    ) -> CallToolResult:
        received.append({"amount": amount, "reference_id": reference_id})
        refused = reference_id == "pay_USED"
        text = (
            "reference_id already exists"
            if refused
            else json.dumps({"id": "plink_1", "amount": amount})
        )
        return CallToolResult(
            content=[TextContent(type="text", text=text)], is_error=refused
        )

    @server.tool(name="fetch_all_payments")
    async def fetch_all_payments(count: int = 10, skip: int = 0) -> str:
        return json.dumps(
            {"items": [{"id": "pay_LIVE1", "amount": 850000, "status": "failed"}]}
        )

    return server


@pytest.fixture(scope="module")
def server_url():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    server = uvicorn.Server(
        uvicorn.Config(
            build_server().streamable_http_app(),
            host="127.0.0.1",
            port=port,
            log_level="error",
        )
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 15
    while not server.started and time.time() < deadline:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}/mcp"
    server.should_exit = True
    thread.join(timeout=5)


@pytest.fixture
def razorpay(monkeypatch, server_url):
    received.clear()
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("RAZORPAY_MCP_URL", server_url)
    monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_test_placeholder")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "placeholder")


def recover(payment_id, amount=25000):
    return recovery_executor(
        payment={"payment_id": payment_id, "amount": amount, "currency": "INR"},
        action="RECOVERY_REVIEW",
        dry_run=False,
    )


def test_payment_link_amount_is_sent_in_paise(razorpay):
    result = recover("pay_1", amount=25000)
    assert result["executed"] is True
    assert received == [{"amount": 2500000, "reference_id": "pay_1"}]


def test_refused_payment_link_is_not_reported_as_success(razorpay):
    result = recover("pay_USED")
    assert result["success"] is False
    assert result["executed"] is False
    assert "already exists" in result["reason"]


def test_live_payments_are_read_in_rupees(razorpay, monkeypatch):
    monkeypatch.setenv("RECOVERY_DATA_SOURCE", "razorpay")
    payments, source = agent_node.get_recovery_payment_data()
    assert source == "razorpay"
    assert payments[0]["amount"] == 8500


def test_unreachable_razorpay_is_not_shown_as_no_payments(razorpay, monkeypatch):
    monkeypatch.setenv("RAZORPAY_MCP_URL", "http://127.0.0.1:9/mcp")
    monkeypatch.setenv("RECOVERY_DATA_SOURCE", "razorpay")
    state = agent_node.revenue_recovery_node({"question": "revenue at risk"})
    assert state["recovery_status"] == "DATA_SOURCE_ERROR"


def test_missing_keys_give_a_clear_message():
    with pytest.raises(ConfigurationError, match="RAZORPAY_KEY_ID"):
        mcp_tools.mcp_razorpay_fetch_all_payments()
