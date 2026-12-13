# Sales analysis agent

[Lab home](../README.md) · [Specification](../SPEC.md) · [Source](agent.py)

Start in the lab root and run `cd sales-analysis-agent` once. All commands below assume that directory.

## Free local check

Python 3.9 or later is enough. The demo and tests work without the SDK, credentials or network access.

```sh
python3 agent.py
python3 -m unittest -v
```

Expected demo output

```text
Offline demo
Month               Sales     Growth
January            10,000        N/A
February           15,000    +50.00%
March              12,000    -20.00%
April              20,000    +66.67%
Total: 57,000   Average: 14,250
Best month(s): April
Sales peaked in April at 20,000 units.
```

## One-time setup on macOS

Use [uv](https://docs.astral.sh/uv/) to install the pinned SDK in a local Python 3.12 environment. Skip this block if the environment and dependencies are already installed.

```sh
uv venv --python 3.12
uv pip install -r requirements.txt
```

Alternatively, with Python 3.12 installed, run

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Choose a project with [API billing or credits](https://platform.openai.com/settings/organization/billing/overview). Create an [application API key](https://platform.openai.com/api-keys) with `api.agents.read`, `api.agents.write` and `api.responses.write`. See the [Agents API quickstart](https://developers.openai.com/api/docs/guides/agents-api/quickstart).

If you already saved your key in `.env`, skip the copy step. Otherwise run

```sh
cp -n .env.example .env
chmod 600 .env
```

Edit `.env` beside `agent.py` and replace the placeholder locally.

```dotenv
OPENAI_API_KEY=your-key-here
```

Keep the value on one line without trailing comments. Git ignores `.env`. Keep real keys out of `.env.example`, screenshots and logs. A nonempty shell key takes priority. Run `unset OPENAI_API_KEY` to use the file instead.

## Run a paid session

In each new terminal, activate the local environment. Check the SDK and key presence without printing the key or calling OpenAI.

```sh
source .venv/bin/activate
python -c 'import agent, openai; print("SDK", openai.__version__, "Key present", bool(agent.api_key()))'
```

Expect `SDK 3.68.0 Key present True`. This checks local configuration only. ### Register or check the agent

```sh
python agent.py --register
```

This contacts OpenAI without starting a model session. It looks up `sales-analysis-agent` in the current project, creates it if missing and prints the agent ID and model. The display name `Sales Analysis Agent` and version `1.0.0` are metadata. Duplicate names or a version conflict stop the command. Avoid concurrent first registrations.

In the OpenAI console, select the same project and open **Agents → Agents**. Look for the `sales-analysis-agent` card. It confirms that the configuration was saved. To check a specific run, use the session logs below.

![OpenAI Agents page showing the saved sales-analysis-agent card beside Create agent](../docs/screenshots/saved-agent.png)

The default model is `gpt-6-astra`. To choose another supported model, set `OPENAI_MODEL` in the shell before initial registration. Existing agents keep their saved settings. Local prompt edits also require a [saved agent update](https://developers.openai.com/api/docs/guides/agents-api/configuration). The file reader only handles `OPENAI_API_KEY`.

### Start a session

Live mode also performs the lookup and registration automatically. **Each invocation below requests a new session.** Model and sandbox [charges](https://developers.openai.com/api/docs/pricing) may apply even if verification fails.

```sh
python agent.py --live
```

Look for `Python command completed.`, then `Session ID: <id>` on standard error. Save the ID. A successful run prints `Hosted sales report` on standard output with the same figures as the demo. The wording of the summary can vary.

## Verify the run in the web console

1. Sign in to [OpenAI Platform](https://platform.openai.com/) and select the organization and project that issued the key.
2. Open [Logs → Agents](https://platform.openai.com/logs?api=agents). Search for the session ID from the terminal and open the matching session.
3. Inspect the turn and tool calls. Look for the Python command and compare its output with the final response. Confirm the total of 57,000 and April growth of 66.67%. Review the narrative for unsupported claims.
4. Check [Usage](https://platform.openai.com/usage) for the project and date range. See [Observability and usage](https://developers.openai.com/api/docs/guides/agents-api/observability) for session history and traces.

![Logs under Agents showing an idle session with a connected environment, model gpt-6-astra and 28,035 tokens](../docs/screenshots/session-logs.png)

The example shows **Idle** for the session and **Connected** for the environment. The agent name is blank, so this screenshot alone cannot confirm which agent ran. Match the session ID to your terminal output. The token count belongs to this example only.

### What appears in the console?

| Component | Where to inspect it |
| --- | --- |
| Local Python environment | Your Mac uses `.venv` to run the CLI and SDK. |
| Agent | Run `--register` to check the reusable agent ID. Each live run passes this ID as `agent_id` and prints a separate session ID for Logs. |
| Hosted environment | OpenAI provisions the [sandbox for the session](https://developers.openai.com/api/docs/guides/agents-api/overview). Inspect command activity in the session. The CLI provides no remote desktop or shell login. |
| Validation | The CLI checks execution events and compares the returned numbers with local calculations. It prints the local figures after they agree. It checks that the model summary is nonempty, leaving factual review to you. |

## Costs and idle time

**You can leave the agent registered.** If you run `--register` today and leave the agent unused for a week, the expected additional cost for keeping it saved is **$0**. The lab creates no schedules or background workers. You do not need to stop or delete the saved agent between runs.

| Command | What happens | Expected API cost |
| --- | --- | --- |
| `python agent.py` or `python -m unittest` | Runs locally with sample data or mocks | $0 |
| `python agent.py --register` | Looks up or saves the configuration and prints its ID | No listed registration fee, model inference or sandbox usage |
| `python agent.py --live` | Reuses the agent ID and requests a fresh hosted session | Model tokens, sandbox sessions and any applicable tool charges |

OpenAI lists [Agents API charges](https://developers.openai.com/api/docs/guides/agents-api/overview#pricing) by usage. For example, [container pricing](https://developers.openai.com/api/docs/pricing) lists $0.03 per 20-minute session for a 1 GB container. This is an example for one container size. The CLI does not select a size, and model charges are separate.

To check an idle week, open [Usage](https://platform.openai.com/usage), select the project that issued your key and set the date range to that week. If you see activity, compare it with [Agents logs](https://platform.openai.com/logs?api=agents). Other applications or teammates using the same project can generate charges. A previous live run can also incur charges even if the local report failed validation.

## Troubleshooting

| Symptom | Next step |
| --- | --- |
| SDK import fails | Activate `.venv` and install [requirements.txt](requirements.txt) in that environment. |
| Key missing or rejected | Check the file location, shell override and issuing project. Never print the key to debug. |
| Access denied or quota error | Check key permissions, model access, [billing](https://platform.openai.com/settings/organization/billing/overview) and rate limits. |
| No session in Logs | Confirm you used `--live`, selected the correct project and searched for the session ID. A local setup error can occur before session creation. |
| Timeout or missing Python event | Inspect recent sessions before retrying. A request can reach OpenAI even if the CLI never receives an ID. |
| Invalid JSON or report mismatch | Compare the final response with the [expected schema and calculations](../SPEC.md#live-execution). The CLI withholds the report on failure. |

The SDK has automatic retries disabled. A manual rerun can incur another charge.
