# Changelog

## 0.1.0

First release.

- `agent.mjs` (JavaScript) and `agent.py` (Python): the smallest agents that talk MCP to Furrow's runner.
- Without an API key they connect, read the task and submit, to test the plumbing. With `ANTHROPIC_API_KEY` set,
  Claude does the task with the app's tools.
