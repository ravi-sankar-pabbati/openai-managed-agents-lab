# Sales analysis agent

**Status** — Implemented proof of concept. Local and simulated tests pass. Registration and ID reuse verified. Paid session verification remains open.

[Setup and run guide](sales-analysis-agent/README.md) · [Implementation](sales-analysis-agent/agent.py) · [Tests](sales-analysis-agent/test_agent.py)

## Goal

Run one terminal command on a Mac and receive a monthly sales report. In live mode, an OpenAI managed agent writes and executes Python in a hosted sandbox. A local demo makes the report format and calculations testable before API billing is set up.

## User experience

| Command from `sales-analysis-agent/` with the virtual environment active | Behavior |
| --- | --- |
| `python3 agent.py` | Calculate the sample report locally. Label it “Offline demo”. No network calls or credentials. |
| `python3 agent.py --register` | Find or create the saved agent and print its ID without inference. |
| `python3 agent.py --live` | Start one paid Agents API session, show progress, print the session ID when received, then display the validated report. |

Offline and live reports use the same bundled synthetic data. Display sales in unspecified units. Keep the first version limited to one ordered series of months. File uploads, charts, a web interface, and follow-up conversations are out of scope.

## Sample data and expected report

| Month | Sales | Change from previous month |
| --- | ---: | ---: |
| January | 10,000 | N/A |
| February | 15,000 | +50.00% |
| March | 12,000 | −20.00% |
| April | 20,000 | +66.67% |

**Total** 57,000 · **Monthly average** 14,250 · **Best month** April (20,000)

End with one or two sentences grounded in the data. For example, sales fell 20% in March, then rose 66.67% in April to reach the highest level in the period. Avoid unsupported claims about causes.

## Calculation rules

- Require at least one row, unique month labels, and finite, nonnegative sales. Reject invalid input before starting a paid session.
- Sum all sales and divide by the row count for the average. List all months tied for the maximum in input order.
- Calculate growth as `100 × (current − previous) / previous`. Use N/A for the first row and whenever previous sales are zero.
- Use decimal arithmetic. Round for comparison and display, half up to two decimal places. Omit trailing .00 for whole sales amounts.

## Live execution

1. Read `OPENAI_API_KEY` from the shell first, then from the Git-ignored `.env` beside `agent.py` if the shell value is empty. Require an API project with billing or credits and the permissions listed in the [Agents API quickstart](https://developers.openai.com/api/docs/guides/agents-api/quickstart). Keep the key out of prompts, logs, tracked files, and the sandbox.
2. Resolve `sales-analysis-agent` in the selected project. If absent, save the instructions and model with metadata `display_name=Sales Analysis Agent` and `version=1.0.0`. Reject duplicates or conflicting versions. Pass the saved ID as `agent_id`. Use the OpenAI Python SDK and `client.beta.agents.sessions.create` with streaming enabled and `environment={"type": "openai_hosted"}`. Default to `gpt-6-astra` and allow an override at creation through the shell variable `OPENAI_MODEL`. No manual sandbox setup is required.
3. Send the ordered sample rows and calculation rules. Instruct the agent to write and run Python and return JSON with exactly `rows` (ordered objects with `month`, `sales`, `growth`), `total`, `average`, `best_months` and `summary`. Represent undefined growth with JSON null.
4. Show concise progress on standard error. Require a completed `command_execution` item whose command contains the word `python` or `python3` and whose exit code is zero. This is evidence of a command, not proof of how the model derived its answer. Parse the final result and compare every numeric field and month label against the local calculation using the display precision above.
5. After validation, render local values and the nonempty model summary. Review its accuracy manually. Include the session ID when available for troubleshooting. Never silently substitute the offline report for a failed live run.

## Errors and spending

Exit with a nonzero status and a short actionable message for missing credentials, denied access, insufficient credits, timeout, failed execution, malformed output, or a calculation mismatch. Use a 120-second SDK timeout and disable automatic retries. Explain that a failed live run may still incur costs.

## Resource lifecycle and billing

- Offline mode and automated tests must make no OpenAI requests. Keep paid tests opt-in.
- Registration may list or create saved agents. It must never start inference, provision a sandbox or schedule work.
- The saved agent persists across runs. The CLI creates no recurring jobs. Under [published Agents API pricing](https://developers.openai.com/api/docs/guides/agents-api/overview#pricing), retaining the configuration alone has no listed recurring fee. A week with no execution is expected to add $0 for this agent.
- Each live invocation requests a new session using the saved ID. Model tokens, applicable tools and hosted containers follow [usage rates](https://developers.openai.com/api/docs/pricing). A session ID identifies one run for troubleshooting. The agent ID identifies the reusable configuration.
- To investigate charges, compare [project usage](https://platform.openai.com/usage) and [session logs](https://platform.openai.com/logs?api=agents) for the same dates. Project totals may include unrelated workloads.

Visual references for verification · [Saved configuration](docs/screenshots/saved-agent.png) · [Session list](docs/screenshots/session-logs.png)

## Acceptance tests

- [x] Without requiring credentials or an API call, the default command reproduces the expected report.
- [x] A single month produces N/A growth. Sales of 0, 10, 10 produce N/A, N/A, 0.00% and two best months.
- [x] Empty data, duplicate months, negative sales, and nonfinite values fail before any API request.
- [x] Mocked sessions cover success, access errors, timeout, missing execution evidence, malformed JSON, and incorrect totals. No test prints a secret or starts a paid session.
- [x] A temporary key file works and a shell key takes precedence.
- [x] Two registration calls return the same saved agent ID without creating a session.
- [ ] Following the [console checklist](sales-analysis-agent/README.md#verify-the-run-in-the-web-console), one explicitly requested live run confirms sandbox execution, the expected figures, a factual summary, and a session ID.
