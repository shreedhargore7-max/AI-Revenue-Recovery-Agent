"""Keep the test suite offline: no API keys, no network, no shared files."""

import socket

import pytest

from app.agent import unified_agent
from app.chat import llm_client
from app.chat_history import chat_history_tool
from app.memory import memory_tool
from app.revenue_recovery import audit


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    for name in (
        "OPENROUTER_API_KEY",
        "RAZORPAY_KEY_ID",
        "RAZORPAY_KEY_SECRET",
        "RAZORPAY_DRY_RUN",
        "RAZORPAY_MCP_URL",
        "RECOVERY_DATA_SOURCE",
    ):
        monkeypatch.delenv(name, raising=False)

    monkeypatch.setattr(llm_client, "_client", None)
    monkeypatch.setattr(audit, "AUDIT_DIR", tmp_path)
    monkeypatch.setattr(audit, "AUDIT_FILE", tmp_path / "audit.jsonl")
    monkeypatch.setattr(memory_tool, "MEMORY_FILE", tmp_path / "memory.json")
    monkeypatch.setattr(chat_history_tool, "HISTORY_FILE", tmp_path / "history.json")

    real_connect = socket.socket.connect

    def local_only(self, address):
        if isinstance(address, tuple) and address[0] not in {"127.0.0.1", "::1"}:
            raise AssertionError(f"Test tried to reach the network: {address}")
        return real_connect(self, address)

    monkeypatch.setattr(socket.socket, "connect", local_only)


@pytest.fixture
def fake_llm(monkeypatch):
    """Replace the language model; returns the prompts it received."""
    prompts = []

    def answer(prompt, max_tokens=2048):
        prompts.append(prompt)
        return "A test answer."

    monkeypatch.setattr(unified_agent, "generate_answer", answer)
    return prompts
