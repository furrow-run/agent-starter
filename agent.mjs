// A starter Furrow agent in JavaScript. Furrow's runner starts it once per try, with the try's MCP link as the
// last argument (and in FURROW_MCP_URL). It reads the task, works with the app's tools, then submits.
//
//   No ANTHROPIC_API_KEY: it only connects, reads the task and submits, to test the plumbing (the try fails).
//   With ANTHROPIC_API_KEY: Claude does the task with the app's tools. ANTHROPIC_MODEL picks the model.
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";

const link = process.argv.at(-1)?.startsWith("http") ? process.argv.at(-1) : process.env.FURROW_MCP_URL;
if (!link) throw new Error("No MCP link. Start this agent with `npx furrow run --agent \"node agent.mjs\" ...`.");

const mcp = new Client({ name: "furrow-agent-starter", version: "0.1.0" });
await mcp.connect(new StreamableHTTPClientTransport(new URL(link)));

// Every tool answers with text (JSON for the app's actions).
async function call(name, args = {}) {
  const res = await mcp.callTool({ name, arguments: args });
  const text = res.content.filter((c) => c.type === "text").map((c) => c.text).join("\n");
  return { text, isError: Boolean(res.isError) };
}

const { tools } = await mcp.listTools();
const task = JSON.parse((await call("get_task")).text);
console.log(`Task: ${task.task}\n${task.instructions}\n(${task.kind}; up to ${task.max_steps} steps)`);
console.log(`Tools: ${tools.map((t) => t.name).join(", ")}`);

if (process.env.ANTHROPIC_API_KEY) await solve(task, tools);
else {
  console.log("No ANTHROPIC_API_KEY: submitting without doing the task.");
  await call("submit");
}
await mcp.close();

// The model part. Swap this for your own model or agent: it gets the task and the tools, calls tools until it's
// done, and must end with `submit` ({ answer } for a question).
async function solve(task, tools) {
  const { default: Anthropic } = await import("@anthropic-ai/sdk");
  const claude = new Anthropic();
  const model = process.env.ANTHROPIC_MODEL ?? "claude-opus-5-5";
  const appTools = tools
    .filter((t) => t.name !== "get_task")
    .map((t) => ({ name: t.name, description: t.description ?? "", input_schema: t.inputSchema }));
  const messages = [
    {
      role: "user",
      content: `${task.instructions}\n\nUse the tools to do it. How to finish: ${task.kind}.`,
    },
  ];

  for (let step = 0; step < task.max_steps; step++) {
    const res = await claude.messages.create({ model, max_tokens: 16000, tools: appTools, messages });
    if (res.stop_reason === "refusal") break;
    messages.push({ role: "assistant", content: res.content });
    const uses = res.content.filter((b) => b.type === "tool_use");
    if (!uses.length) {
      // The model stopped without calling submit: submit its last words as the answer.
      const words = res.content.filter((b) => b.type === "text").map((b) => b.text).join("\n");
      await call("submit", words ? { answer: words } : {});
      return;
    }
    const results = [];
    for (const u of uses) {
      const r = await call(u.name, u.input);
      console.log(`  ${u.name} ${JSON.stringify(u.input)} -> ${r.text.slice(0, 200)}`);
      if (u.name === "submit") return;
      results.push({ type: "tool_result", tool_use_id: u.id, content: r.text, is_error: r.isError });
    }
    messages.push({ role: "user", content: results });
  }
  // Out of steps (or the model declined): submit what's there.
  await call("submit");
}
