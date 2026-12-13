"""Sales report demo. Use --register to save the agent or --live to run it."""
import argparse
import json
import os
import re
import sys
from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

SAMPLE = [("January", 10000), ("February", 15000), ("March", 12000), ("April", 20000)]
PROMPT = """Analyze these ordered [month, sales] pairs. Write and run Python using
python3 in the hosted shell. Return only a JSON object with these keys:
rows (ordered list of objects with month, sales, growth), total, average,
best_months (all maximum labels in input order), summary (one or two factual
sentences without speculation). Use JSON numbers. Growth is percentage change
from previous sales, null for first row or zero denominator. Use Decimal,
round half up to two decimal places only at the end."""


class ReportError(Exception):
    pass


def rounded(value):
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate(data):
    rows = []
    seen = set()
    previous = None
    for month, raw in data:
        if not isinstance(month, str) or not month.strip() or month in seen:
            raise ReportError("Provide unique, nonempty month labels.")
        seen.add(month)
        try:
            sales = Decimal(str(raw))
        except InvalidOperation:
            raise ReportError("Provide numeric sales.") from None
        if not sales.is_finite() or sales < 0:
            raise ReportError("Sales must be finite and nonnegative.")
        growth = (sales - previous) * 100 / previous if previous else None
        rows.append(dict(month=month, sales=sales, growth=growth))
        previous = sales
    if not rows:
        raise ReportError("Provide at least one month.")
    total = sum(row["sales"] for row in rows)
    peak = max(row["sales"] for row in rows)
    winners = [row["month"] for row in rows if row["sales"] == peak]
    return dict(rows=rows, total=total, average=total / len(rows), best_months=winners)


def matches(actual, expected):
    if isinstance(expected, Decimal):
        return isinstance(actual, Decimal) and actual.is_finite() and rounded(actual) == rounded(expected)
    if isinstance(expected, list):
        return (isinstance(actual, list) and len(actual) == len(expected)
                and all(matches(a, b) for a, b in zip(actual, expected)))
    if isinstance(expected, dict):
        return (isinstance(actual, dict) and actual.keys() == expected.keys()
                and all(matches(actual[k], v) for k, v in expected.items()))
    return actual == expected


def verify(text, expected):
    try:
        report = json.loads(text, parse_float=Decimal, parse_int=Decimal)
        summary = report.pop("summary", None) if isinstance(report, dict) else None
        if not isinstance(summary, str) or not summary.strip():
            raise ValueError
        if not matches(report, expected):
            raise ReportError("Report mismatch. Check the session calculations.")
        return " ".join(summary.split())
    except (ValueError, TypeError, InvalidOperation):
        raise ReportError("Invalid report. Check the session JSON and summary.") from None


AGENT_NAME = "sales-analysis-agent"
METADATA = {"display_name": "Sales Analysis Agent", "version": "1.0.0"}


def saved_agent(agents):
    """Resolve the project-specific ID, avoiding ambiguous names."""
    matches = [a for a in agents.list() if a.name == AGENT_NAME]
    if not matches:
        return agents.create(name=AGENT_NAME, metadata=METADATA, instructions=PROMPT,
                             model=os.getenv("OPENAI_MODEL") or "gpt-6-astra")
    if len(matches) != 1 or matches[0].metadata.get("version") != METADATA["version"]:
        raise ReportError("Conflicting sales-analysis-agent name or version. Check saved agents.")
    return matches[0]


def run_session(client, agent_id, data, expected):
    executed = False
    with client.beta.agents.sessions.create(
        agent_id=agent_id,
        environment={"type": "openai_hosted"},
        input=json.dumps(data), stream=True,
    ).with_result_collection() as stream:
        for event in stream:
            if event.type != "agent.session.turn.item.done":
                continue
            item = event.item
            if (item.type == "command_execution" and item.status == "completed"
                    and item.exit_code == 0 and re.search(r"\bpython3?\b", item.command)):
                executed = True
                print("Python command completed.", file=sys.stderr)
        result = stream.get_final_result()
    print("Session ID:", result.session_id, file=sys.stderr)
    if not executed:
        raise ReportError("No successful Python command found. Inspect the session trace.")
    return verify(result.output_text, expected)


ENV_FILE = Path(__file__).resolve().with_name(".env")


def api_key():
    """Read a single literal key without modifying the process environment."""
    key = os.getenv("OPENAI_API_KEY", "").strip()
    if key:
        return key
    try:
        lines = ENV_FILE.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return ""
    except (OSError, UnicodeError):
        raise ReportError("Check .env permissions and UTF-8 encoding.") from None
    for line in lines:
        name, sep, value = line.partition("=")
        if sep and name.strip() == "OPENAI_API_KEY":
            return value.strip().strip("\"'").strip()
    return ""


def live(data, expected, register_only=False):
    key = api_key()
    if not key:
        raise ReportError("Set OPENAI_API_KEY in .env or your shell before contacting OpenAI.")
    try:
        import openai
    except ImportError:
        raise ReportError("Install dependencies with python -m pip install -r requirements.txt.") from None
    try:
        with openai.OpenAI(api_key=key, max_retries=0, timeout=120) as client:
            saved = saved_agent(client.beta.agents)
            print(f"Agent: {saved.name} | Agent ID: {saved.id} | Model: {saved.model}", file=sys.stderr)
            if register_only:
                return
            print("Starting paid session. Failed runs may also incur charges.", file=sys.stderr)
            return run_session(client, saved.id, data, expected)
    except ReportError:
        raise
    except (openai.APITimeoutError, TimeoutError):
        raise ReportError("API request timed out. Check platform logs before retrying.") from None
    except openai.APIStatusError as exc:
        hint = {401: "Check API credentials.", 403: "Check project permissions and model access.",
                402: "Check API billing.", 429: "Check credits and rate limits."}
        raise ReportError(hint.get(exc.status_code, "Check model, SDK and API logs.")) from None
    except Exception:
        # Raw SDK exceptions can contain request details or partially masked keys.
        raise ReportError("API request failed. Check connectivity, SDK version and platform logs.") from None


def amount(value):
    return format(rounded(value), ",.2f").removesuffix(".00")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--register", action="store_true", help="Create or find the saved agent without running it")
    mode.add_argument("--live", action="store_true", help="Start one billable hosted session")
    args = parser.parse_args(argv)
    try:
        report = calculate(SAMPLE)
        if args.register:
            live(SAMPLE, report, register_only=True)
            return 0
        rows = report["rows"]
        peak = max(row["sales"] for row in rows)
        summary = live(SAMPLE, report) if args.live else (
            f"Sales peaked in {', '.join(report['best_months'])} at {amount(peak)} units.")
    except ReportError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print("Hosted sales report" if args.live else "Offline demo")
    print(f"{'Month':12} {'Sales':>12} {'Growth':>10}")
    for row in rows:
        growth = row["growth"]
        change = "N/A" if growth is None else f"{rounded(growth):.2f}%"
        if growth is not None and rounded(growth) > 0:
            change = "+" + change
        print(f"{row['month']:12} {amount(row['sales']):>12} {change:>10}")
    print(f"Total: {amount(report['total'])}   Average: {amount(report['average'])}")
    print("Best month(s):", ", ".join(report["best_months"]))
    print(summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
