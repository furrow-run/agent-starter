"""A starter Furrow agent in Python. Furrow's runner starts it once per try, with the try's MCP link as the last
argument (and in FURROW_MCP_URL). It reads the task, works with the app's tools, then submits.

    No ANTHROPIC_API_KEY: it only connects, reads the task and submits, to test the plumbing (the try fails).
    With ANTHROPIC_API_KEY (pip install anthropic): Claude does the task with the app's tools. ANTHROPIC_MODEL picks the model.

The MCP part needs nothing outside Python's standard library.
"""
import json
import os
import sys
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")  # task text can have characters Windows' default console encoding lacks

link = sys.argv[-1] if sys.argv[-1].startswith("http") else os.environ.get("FURROW_MCP_URL")
if not link:
    sys.exit('No MCP link. Start this agent with `npx furrow run --agent "python agent.py" ...`.')


class Mcp:
    """The smallest MCP client: JSON-RPC over HTTP POST (streamable HTTP), which is all Furrow's runner needs."""

    def __init__(self, url):
        self.url, self.next_id, self.headers = url, 0, {}
        init = self.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "furrow-agent-starter", "version": "0.1.0"}})
        self.headers["MCP-Protocol-Version"] = init["protocolVersion"]
        self.post({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def post(self, msg):
        req = urllib.request.Request(self.url, data=json.dumps(msg).encode(), method="POST", headers={
            "Content-Type": "application/json", "Accept": "application/json, text/event-stream", **self.headers})
        with urllib.request.urlopen(req, timeout=120) as res:
            if res.headers.get("Mcp-Session-Id"):
                self.headers["Mcp-Session-Id"] = res.headers["Mcp-Session-Id"]
            body = res.read().decode()
            if "text/event-stream" in (res.headers.get("Content-Type") or ""):
                body = [l[5:].strip() for l in body.splitlines() if l.startswith("data:")][-1]
            return json.loads(body) if body.strip() else None

    def rpc(self, method, params):
        self.next_id += 1
        out = self.post({"jsonrpc": "2.0", "id": self.next_id, "method": method, "params": params})
        if "error" in out:
            raise RuntimeError(out["error"]["message"])
        return out["result"]

    def call(self, name, args=None):
        """Every tool answers with text (JSON for the app's actions)."""
        res = self.rpc("tools/call", {"name": name, "arguments": args or {}})
        text = "\n".join(c["text"] for c in res["content"] if c["type"] == "text")
        return text, bool(res.get("isError"))


def solve(mcp, task, tools):
    """The model part. Swap this for your own model or agent: it gets the task and the tools, calls tools until
    it's done, and must end with `submit` ({"answer": ...} for a question)."""
    import anthropic

    claude = anthropic.Anthropic()
    model = os.environ.get("ANTHROPIC_MODEL", "claude-opus-5-5")
    app_tools = [{"name": t["name"], "description": t.get("description", ""), "input_schema": t["inputSchema"]} for t in tools if t["name"] != "get_task"]
    messages = [{"role": "user", "content": f"{task['instructions']}\n\nUse the tools to do it. How to finish: {task['kind']}."}]

    for _ in range(task["max_steps"]):
        res = claude.messages.create(model=model, max_tokens=16000, tools=app_tools, messages=messages)
        if res.stop_reason == "refusal":
            break
        messages.append({"role": "assistant", "content": res.content})
        uses = [b for b in res.content if b.type == "tool_use"]
        if not uses:
            # The model stopped without calling submit: submit its last words as the answer.
            words = "\n".join(b.text for b in res.content if b.type == "text")
            mcp.call("submit", {"answer": words} if words else {})
            return
        results = []
        for u in uses:
            text, is_error = mcp.call(u.name, u.input)
            print(f"  {u.name} {json.dumps(u.input)} -> {text[:200]}")
            if u.name == "submit":
                return
            results.append({"type": "tool_result", "tool_use_id": u.id, "content": text, "is_error": is_error})
        messages.append({"role": "user", "content": results})
    # Out of steps (or the model declined): submit what's there.
    mcp.call("submit")


mcp = Mcp(link)
tools = mcp.rpc("tools/list", {})["tools"]
task = json.loads(mcp.call("get_task")[0])
print(f"Task: {task['task']}\n{task['instructions']}\n({task['kind']}; up to {task['max_steps']} steps)")
print("Tools: " + ", ".join(t["name"] for t in tools))

if os.environ.get("ANTHROPIC_API_KEY"):
    solve(mcp, task, tools)
else:
    print("No ANTHROPIC_API_KEY: submitting without doing the task.")
    mcp.call("submit")
