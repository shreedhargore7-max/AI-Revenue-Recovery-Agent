# AI Revenue Recovery Agent

[![tests](https://github.com/shreedhargore7-max/AI-Revenue-Recovery-Agent/actions/workflows/tests.yml/badge.svg)](https://github.com/shreedhargore7-max/AI-Revenue-Recovery-Agent/actions/workflows/tests.yml)

A LangGraph agent for Razorpay merchants. It finds payments that are putting
revenue at risk, explains why, and creates a recovery payment link **only after
a safety policy allows it and a human approves it**.

![The agent proposes a recovery and waits for approval](docs/screenshot.png)

## Try it in two minutes (no API keys needed)

Needs Python 3.11 or newer.

```bash
git clone https://github.com/shreedhargore7-max/AI-Revenue-Recovery-Agent.git
cd AI-Revenue-Recovery-Agent
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app/streamlit/streamlit_app.py
```

Without keys the app uses 10 demo payments and runs in practice mode, so
nothing is sent to Razorpay. Ask it:

1. `Which payments are at risk?`
2. `Why is pay_DEMO007 risky?`
3. `Recover the highest-priority payment`, then answer `YES` or `NO`

In the demo, step 3 picks `pay_DEMO003` and not the larger `pay_DEMO007`. The
larger one already failed five times, and the policy stops automatic recovery
after three failures, so the agent says it needs a manual follow-up.

## How it works

```mermaid
flowchart TD
    Q[User question] --> R{Router}
    R -->|general, PDF, memory, history| L[LLM answer]
    R -->|Razorpay lookup| M[Razorpay MCP] --> L
    R -->|revenue recovery| A[Normalize and enrich payments]
    A --> B[Score risk and find root cause]
    B --> C[Policy: amount limits, attempt limits, risk level]
    C --> D[Choose strategy]
    D --> H{Human approves?}
    H -->|No| X[Cancelled and logged]
    H -->|Yes| G[Guardrails: amount, duplicates, allowed action]
    G --> P[Create payment link through Razorpay MCP]
    P --> T[Audit log]
```

Design decisions:

- **The LLM never touches the money.** Risk scores, amounts and the choice of
  payment come from plain Python. Recovery answers skip the LLM completely, so
  it cannot change an amount or invent a payment.
- **One path to execution.** The app and the tests use the same function
  (`app/revenue_recovery/end_to_end.py`): policy, approval, guardrails, action.
- **No double recovery.** Completed recoveries are read back from the audit
  log, so restarting the app cannot send a second link for the same payment.
  Razorpay also receives the payment ID as a unique reference.
- **Rupees inside, paise at the border.** Razorpay works in paise. Conversion
  happens in one module (`app/money.py`) and every write tool is tested for it.
- **Failures look like failures.** MCP returns a refused operation as a normal
  result with an error flag. The client checks it, so the app never reports a
  link that was not created.

## Connect your own Razorpay account

```bash
cp .env.example .env             # Windows: copy .env.example .env
```

Fill in **test** keys from the Razorpay dashboard. Then choose:

| Setting | Values |
| --- | --- |
| `RECOVERY_DATA_SOURCE` | `demo` (default) or `razorpay` for your latest 100 payments |
| `RAZORPAY_DRY_RUN` | `true` only simulates, `false` creates real payment links |
| `OPENROUTER_API_KEY` | Needed only for general questions and PDF answers |

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

The tests need no keys and no internet. They cover each engine (risk, root
cause, policy, strategy, guardrails), click through the real Streamlit app, and
run the real MCP client against a local MCP server that stands in for Razorpay.

`data/revenue_recovery/evaluation_payments.json` is a small, hand-labelled set
kept apart from the demo data. It checks that the rules behave as intended. It
does not measure how well they would predict recovery for a real merchant.

## Project layout

```text
app/
  agent/             LangGraph router, nodes and Razorpay tools
  revenue_recovery/  risk, root cause, policy, strategy, approval, audit
  mcp_client/        clients for Razorpay MCP and the local MCP server
  mcp_server/        local MCP server for memory and chat history
  rag/               PDF loading, embeddings and ChromaDB search
  streamlit/         the app
tests/
data/revenue_recovery/   demo and evaluation payments
docs/product_spec.md     original product specification
```

## Limits

- The risk score is rule-based, not a trained model.
- It creates a payment link but does not yet watch whether the customer pays.
- Amounts are in Indian rupees only.
