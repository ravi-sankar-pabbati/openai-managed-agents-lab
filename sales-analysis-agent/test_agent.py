import io
import json
import unittest
import tempfile
from pathlib import Path
from contextlib import redirect_stdout, redirect_stderr
from decimal import Decimal
from types import SimpleNamespace as Obj
from unittest.mock import MagicMock, patch

import agent


class APIError(Exception):
    def __init__(self, code):
        self.status_code = code
        super().__init__("secret-key")


class TestSales(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.env = Path(directory.name) / ".env"
        config = patch.object(agent, "ENV_FILE", self.env)
        config.start()
        self.addCleanup(config.stop)
        self.sdk = MagicMock(APITimeoutError=TimeoutError, APIStatusError=APIError)
        client = self.sdk.OpenAI.return_value.__enter__.return_value
        self.agents = client.beta.agents
        self.saved = Obj(name=agent.AGENT_NAME, id="agent-test", metadata=agent.METADATA, model="test")
        self.agents.list.return_value = [self.saved]
        self.agents.create.return_value = self.saved
        self.create = self.agents.sessions.create
        self.stream = self.create.return_value.with_result_collection.return_value.__enter__.return_value
        self.item = Obj(type="command_execution", command="python3 sales.py",
                        status="completed", exit_code=0)
        self.stream.__iter__.return_value = [Obj(type="agent.session.turn.item.done", item=self.item)]
        self.result = self.stream.get_final_result.return_value
        self.result.session_id = "test-session"
        self.payload = dict(total=57000, average=14250, best_months=["April"],
                            summary="April leads.", rows=[
            dict(month=m, sales=s, growth=g)
            for (m, s), g in zip(agent.SAMPLE, [None, 50, -20, 66.67])])
        self.result.output_text = json.dumps(self.payload)

    def invoke(self, args=("--live",), key="secret-key", status=1):
        out, err = io.StringIO(), io.StringIO()
        with patch.dict("sys.modules", openai=self.sdk), patch.dict(
                agent.os.environ, {"OPENAI_API_KEY": key}, clear=True), redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(agent.main(args), status)
        self.assertNotIn("secret-key", out.getvalue() + err.getvalue())
        if status:
            self.assertEqual(out.getvalue(), "")
        return out.getvalue(), err.getvalue()

    def test_offline(self):
        out, _ = self.invoke([], "", 0)
        for text in ["Offline demo", "57,000", "14,250", "April", "+66.67%", "-20.00%"]:
            self.assertIn(text, out)
        self.sdk.OpenAI.assert_not_called()

    def test_env_file(self):
        self.env.write_text('# Local key\nOPENAI_API_KEY="secret-key"\n')
        self.invoke(key="", status=0)
        self.assertEqual(self.sdk.OpenAI.call_args.kwargs["api_key"], "secret-key")

    def test_shell_precedence(self):
        self.env.write_text("OPENAI_API_KEY=file-key\n")
        self.invoke(status=0)
        self.assertEqual(self.sdk.OpenAI.call_args.kwargs["api_key"], "secret-key")

    def test_missing_key(self):
        self.assertIn("OPENAI_API_KEY", self.invoke(key="")[1])
        self.create.assert_not_called()

    def test_invalid(self):
        for data in [[], [("A", 1), ("A", 2)], [("A", -1)], [("A", "NaN")], [("A", "Infinity")]]:
            with patch.object(agent, "SAMPLE", data):
                self.invoke()
        self.create.assert_not_called()

    def test_edges(self):
        self.assertIsNone(agent.calculate([("A", 1)])["rows"][0]["growth"])
        report = agent.calculate([("A", 0), ("B", 10), ("C", 10)])
        self.assertEqual(report["best_months"], ["B", "C"])
        self.assertEqual([r["growth"] for r in report["rows"]], [None, None, 0])
        self.assertEqual(agent.amount(Decimal("1.005")), "1.01")

    def test_register_and_reuse(self):
        self.agents.list.side_effect = [[], [self.saved]]
        for _ in range(2):
            self.assertIn("agent-test", self.invoke(["--register"], status=0)[1])
        self.agents.create.assert_called_once_with(name="sales-analysis-agent",
            metadata={"display_name": "Sales Analysis Agent", "version": "1.0.0"},
            instructions=agent.PROMPT, model="gpt-6-astra")
        self.create.assert_not_called()

    def test_conflict(self):
        self.agents.list.return_value = [self.saved, self.saved]
        self.assertIn("Conflicting", self.invoke()[1])
        self.create.assert_not_called()

    def test_hosted(self):
        out, err = self.invoke(status=0)
        self.assertIn("April leads.", out)
        self.assertIn("test-session", err)
        self.create.assert_called_once()
        self.agents.create.assert_not_called()
        self.assertEqual(self.create.call_args.kwargs["agent_id"], "agent-test")
        self.assertNotIn("agent", self.create.call_args.kwargs)
        self.assertEqual(self.create.call_args.kwargs["environment"], {"type": "openai_hosted"})
        self.assertNotIn("secret-key", str(self.create.call_args))

    def test_errors(self):
        for exc, hint in [(APIError(403), "permissions"), (APIError(429), "credits"),
                          (TimeoutError(), "timed out")]:
            self.create.side_effect = exc
            self.assertIn(hint, self.invoke()[1])

    def test_no_execution(self):
        self.stream.__iter__.return_value = []
        self.assertIn("No successful", self.invoke()[1])

    def test_failed_command(self):
        self.item.exit_code = 1
        self.assertIn("No successful", self.invoke()[1])

    def test_invalid_response(self):
        self.result.output_text = "bad"
        self.assertIn("Invalid report", self.invoke()[1])
        self.result.output_text = json.dumps(dict(self.payload, total=1))
        self.assertIn("mismatch", self.invoke()[1])


if __name__ == "__main__":
    unittest.main()
