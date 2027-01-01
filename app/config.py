"""Central settings. Values come from `.env` in the project root.

Nothing here raises at import time: the app opens and analyses the demo
payments without any API key. Keys are only required by the call that
really needs them.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]

load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(PROJECT_ROOT / "app" / ".env")  # older location, still supported


class ConfigurationError(RuntimeError):
    """A setting needed for the requested operation is missing."""


def get_env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def require_env(name: str) -> str:
    value = get_env(name)
    if not value:
        raise ConfigurationError(
            f"{name} is not set. Add it to the .env file (see .env.example)."
        )
    return value


def is_dry_run() -> bool:
    """Whether recovery actions are simulated instead of sent to Razorpay.

    RAZORPAY_DRY_RUN decides when it is set. Otherwise the app simulates
    until both Razorpay keys are configured.
    """
    flag = get_env("RAZORPAY_DRY_RUN").lower()
    if flag:
        return flag not in {"0", "false", "no", "off"}
    return not (get_env("RAZORPAY_KEY_ID") and get_env("RAZORPAY_KEY_SECRET"))


def recovery_data_source() -> str:
    """`demo` (bundled sample payments) or `razorpay` (live payments)."""
    source = get_env("RECOVERY_DATA_SOURCE", "demo").lower()
    return "razorpay" if source == "razorpay" else "demo"
