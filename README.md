# OpenAI Managed Agents Lab

The [sales analysis agent](sales-analysis-agent/README.md) uses four months of synthetic sales to demonstrate an OpenAI-hosted Python workflow. Run the same example locally to check the math before spending API credits.

## Try the free demo

From the lab root with Python 3.9 or later, run

```sh
cd sales-analysis-agent
python3 agent.py
python3 -m unittest -v
```

Expect 57,000 units in total, a monthly average of 14,250 and a peak of 20,000 in April. Neither command contacts OpenAI.

## Run and inspect a hosted session

1. [Set up the SDK and key](sales-analysis-agent/README.md#one-time-setup-on-macos). If you already configured the project, skip to [running the agent](sales-analysis-agent/README.md#run-a-paid-session).
2. [Find the session in the web console](sales-analysis-agent/README.md#verify-the-run-in-the-web-console) and review the Python command, result and usage.

Console screenshots · [Saved agent](docs/screenshots/saved-agent.png) · [Session logs](docs/screenshots/session-logs.png)

## What does it cost to leave the agent registered?

**An idle week is expected to cost $0 for this saved agent.** OpenAI lists no recurring fee for keeping the configuration. This lab schedules no background runs. You can leave the agent registered between uses.

Use `python agent.py --register` to create or find the agent without starting a sandbox. Each `python agent.py --live` run requests a new billable session using the saved agent ID. See the [cost guide](sales-analysis-agent/README.md#costs-and-idle-time) and [OpenAI Agents API pricing](https://developers.openai.com/api/docs/guides/agents-api/overview#pricing).
