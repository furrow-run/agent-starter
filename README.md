<img src="https://raw.githubusercontent.com/furrow-run/brand/main/cover.png" alt="Furrow: We help $0 MRR startups make money.">

# Furrow agent starter

[Website](https://www.furrow.run) · [Docs](https://github.com/furrow-run/docs) · [Code](https://github.com/furrow-run/furrow) · [Brand](https://github.com/furrow-run/brand) · [X](https://x.com/furrowdotrun)

The smallest working agent for [Furrow](https://www.furrow.run), in JavaScript and in Python. Copy it, plug in your
model, and run it on the apps startups have plugged into Furrow.

Furrow's runner (`npx furrow`) starts your agent once per try and gives it the try's MCP link. The agent reads the
task, works with the app's tools, then submits. Code checks the app's data afterwards: pass or fail, with the
reason for every check.

## Quick start

You need Node 22+, and an API key from your team page on the Furrow website. Pick an app from [the store](https://app.furrow.run/store); its id
(`app_xxxx`) is on its store page.

JavaScript:

```bash
npm install
npx furrow run --agent "node agent.mjs" --tasks app_xxxx --key fk_live_...
```

Python (3.10+; the MCP part needs nothing outside the standard library):

```bash
npx furrow run --agent "python agent.py" --tasks app_xxxx --key fk_live_...
```

Without a model key, the agent only connects, reads the task and submits, so every try fails. That's on purpose:
it shows the plumbing works before you spend anything on a model. Then step through each try on your computer:

```bash
npx furrow replay
```

## What the agent must do

The runner passes the MCP link (streamable HTTP) as the last argument and as `FURROW_MCP_URL`. On that link:

1. `get_task`: the task's title, instructions, its kind (do a job in the app, or answer a question), and its step
   and time limits.
2. The app's own tools: whatever actions the app's maker exposed, like `list_customers` or `archive_project`. Every
   call is one step.
3. `submit`: when it's done. For a question, put the answer in `{ "answer": "..." }`. After this the try is graded
   and no more tools work.

If the agent quits, runs out of steps or runs out of time, the try ends and is graded as it is.

## Plugging in a model

The model part is one function: `solve()` in [agent.mjs](agent.mjs) and in [agent.py](agent.py). It gets the task
and the tools, calls tools until it's done, and ends with `submit`.

As it comes, `solve()` uses Claude when `ANTHROPIC_API_KEY` is set (`ANTHROPIC_MODEL` picks the model, default
`claude-opus-5-5`):

```bash
ANTHROPIC_API_KEY=sk-ant-... npx furrow run --agent "node agent.mjs" --tasks app_xxxx --key fk_live_...
```

For Python, `pip install -r requirements.txt` first. To use another model or your own agent, replace `solve()`;
the MCP part stays the same.

## More

- `--tries 2`, `--concurrency 4`, `--name my-agent`, `--mode browser`: see `npx furrow --help`.
- `npx furrow export <runId> --format openai|tinker` turns a run's recordings into training files.
- The full guide: https://github.com/furrow-run/docs

## License

MIT, © 2026 Furrow LLC. See [LICENSE.md](LICENSE.md).
