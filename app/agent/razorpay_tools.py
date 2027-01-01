"""Runs a Razorpay MCP tool and turns its result into text."""

from app.mcp_client.razorpay_client import call_razorpay_tool


class RazorpayToolError(RuntimeError):
    """Razorpay did not complete the operation."""


def execute_razorpay_tool(tool_name: str, arguments: dict | None = None) -> str:
    result = call_razorpay_tool(tool_name, arguments)
    text = extract_result(result)
    # MCP reports a refused operation as a normal result with an error flag,
    # so it has to be checked here or a failure looks like a success.
    if getattr(result, "is_error", False) or getattr(result, "isError", False):
        raise RazorpayToolError(text or f"Razorpay rejected {tool_name}.")
    return text


def extract_result(result) -> str:
    if result is None:
        return ""
    texts = [
        item.text
        for item in (getattr(result, "content", None) or [])
        if hasattr(item, "text")
    ]
    if texts:
        return "\n".join(texts)
    structured = getattr(result, "structured_content", None)
    if isinstance(structured, dict) and "result" in structured:
        return str(structured["result"])
    return str(structured or result)
