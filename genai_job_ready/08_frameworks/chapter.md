# Chapter 8: Agent frameworks

Checked on 26 December 2026. Code: [code/](code/). Project: [project_P8.md](project_P8.md). Voice version: [spoken.md](spoken.md).

## 0. Chapter plan

You will be able to:
- Say what a framework gives you, and what it costs you.
- Build the same agent in plain Python and in LangGraph.
- Explain state, reducers, checkpoints, interrupts, streaming and subgraphs.
- Recognise every framework name that job posts use, and choose between them.
- Say when to use no framework.

Order: the problem, theory, steps, every tool, production, code, failures, interview, exercises, sources.

**How to read it.** Read sections 1 to 3 and LangGraph (4.2) carefully. In section 4, read the others only as far as you need; come back before an interview.

## 1. The business problem

A customer writes: *"My order A-1001 arrived damaged. Please refund it."*

The agent must:
1. Look up the order.
2. Propose a refund.
3. **Wait** until a person says yes. This may take hours.
4. Refund **once**, even if the server restarts or someone clicks twice.

Chapter 7 ([agents](../07_agents/chapter.md)) built such a loop by hand. Now your team lead asks: "Should we use LangGraph?"

Why the question matters:
- If the pending refund lives only in memory, a restart loses it.
- If the refund runs twice, you pay twice.
- A framework can solve the first problem for you. It cannot solve the second alone.

In the 47 job posts collected for this book ([SKILLS.md](../SKILLS.md)): LangChain or LangGraph appear in 45%, provider agent SDKs in 13%, LlamaIndex in 9%. One interview write-up in [INTERVIEWS.md](../INTERVIEWS.md) reports a rejection for not knowing LangChain or LangGraph.

## 2. Theory

### 2.1 What a framework does

An agent is a loop: the model asks for a tool, your code runs it, the result goes back. Around that loop there is routine work.

| Job | Without a framework |
|---|---|
| Talk to different model providers | One client per provider |
| Turn a Python function into a tool description | Write JSON schemas by hand |
| Run the loop, stop it at a limit | A `for` loop |
| Keep state and save it | A database table |
| Pause for a person and resume later | Save, exit, load, continue |
| Stream tokens and progress | Parse the stream yourself |
| Retries, tracing, multi-agent | More code |

A framework does part of this list for you. The price: more layers between you and the model, more dependencies, and changes between versions.

Anthropic's advice (December 2024, still a good default): start with the model API directly, and if you use a framework, understand what happens under it.

### 2.2 Framework, runtime, harness, platform

LangChain's documentation splits these, and the words are useful everywhere.

| Layer | What it gives | Examples |
|---|---|---|
| **Runtime** | Durable execution: save state, pause, resume, stream | LangGraph, Temporal, Inngest |
| **Framework** | Building blocks: agent, tools, model adapters | LangChain, LlamaIndex, OpenAI Agents SDK, Google ADK, CrewAI |
| **Harness** | A ready agent with tools, prompts and sub-agents built in | Claude Agent SDK, Deep Agents, AgentCore harness, Agent Framework's Harness Agent |
| **Hosting platform** | Runs your agent: scaling, sessions, identity | Amazon Bedrock AgentCore, Microsoft Foundry Agent Service, Google's Agent Runtime, LangSmith deployment |

### 2.3 LangGraph's model: a graph over shared state

The agent from this chapter:

```mermaid
flowchart TD
  S([START]) --> A[agent: call the model]
  A --> C{tool calls? steps left?}
  C -- no --> E([END])
  C -- yes --> P[approval: may pause]
  P --> T[tools: run what is allowed]
  T --> A
```

| Word | Meaning |
|---|---|
| State | One typed dictionary that all nodes read and write |
| Node | A function: state in, a partial update out |
| Edge | "After this node, run that one" |
| Conditional edge | A function that picks the next node |
| Reducer | How an update joins the old value. No reducer: overwrite. `add_messages`: append, and replace a message with the same id |
| Super-step | One round: all nodes that can run now, run together |
| Checkpoint | The saved state after a super-step |
| Thread | One conversation or run, named by `thread_id` |
| Interrupt | A node stops the graph and asks the outside world a question |

### 2.4 How pause and resume really work

```mermaid
sequenceDiagram
  participant P1 as Process 1
  participant DB as Checkpoint database
  participant H as Reviewer
  participant P2 as Process 2 (hours later)
  P1->>P1: agent node, then approval node
  P1->>DB: save state
  P1-->>H: interrupt: approve refund?
  Note over P1: the process can exit
  H->>P2: approve
  P2->>DB: load state for thread_id
  P2->>P2: run the approval node AGAIN from its first line
  P2->>P2: tools node: refund
```

The important line: on resume, **the whole node runs again**. `interrupt()` then returns the answer instead of stopping. So any side effect written before `interrupt()` in that node happens twice.

LangGraph rules for interrupts:
- Do not wrap `interrupt()` in a bare `try/except`. It works by raising a special exception.
- Do not change the order of several `interrupt()` calls in one node.
- Pass only JSON-friendly values.
- Make anything before the interrupt **idempotent** (safe to repeat).

**Durability mode** says when the checkpoint is written. The default is `async`.

| Mode | Written | Risk |
|---|---|---|
| `exit` | Only when the run ends, fails or pauses | A process crash in the middle loses the run's progress |
| `async` | While the next step runs | Small window of loss |
| `sync` | Before the next step starts | Slowest, safest |

## 3. How to build it, step by step

1. **Write the tools as plain functions**, with the rules inside them (`code/shop.py`). No framework yet.
2. **Make the write idempotent.** `order_id` is the primary key of the refunds table.
3. **Write the loop by hand** (`ex01_plain_agent.py`, about 80 lines). Now you know what a framework must replace.
4. **Define the state.** Messages (append) and a step counter (overwrite).
5. **One node per kind of work:** call the model, ask for approval, run tools.
6. **Connect them.** The edge from `tools` back to `agent` is the loop.
7. **Add a checkpointer** and a `thread_id`. Without it, `interrupt()` cannot work.
8. **Put the interrupt in its own node**, with no side effects.
9. **Test pause, approve, deny, and double approval** without a model (`test_agents.py`).
10. **Then** try a real model.

The same checks pass for both versions: 7 tests, run with `pytest`.

## 4. Every tool

All examples do the same job. "Run" means run here with the fake model in `fake_llm.py`, which follows fixed rules. It proves the wiring, not model quality.

### 4.1 No framework

- **What:** your loop, your table (`ex01`).
- **Use:** one agent, few tools, one provider, you want to see everything.
- **Do not use:** many pause points, parallel branches, several teams building agents.
- **Trade-off:** full control; you maintain persistence, streaming and limits yourself.

The pause is four lines:

```python
            if name in shop.NEEDS_APPROVAL:
                if decision is None:                       # pause: save and stop
                    save(thread, messages)
                    return f"PAUSED: approve {name}({args})?"
```

A **checkpoint** here is just the message list in a SQLite row. A second process loads it, finds the tool call that has no result, and continues.

### 4.2 LangGraph

- **What:** a runtime. State graph, checkpoints, interrupts, streaming.
- **Use:** branches and loops that must pause, resume and be inspected.
- **Do not use:** a single call or a fixed chain.
- **Trade-off:** `ex02` is *longer* than `ex01` (102 lines against 84). In return you get a history of every step, resume by `thread_id`, streaming and parallel nodes.

**State and the approval node** (`ex02`):

```python
class State(TypedDict):
    messages: Annotated[list, add_messages]   # reducer: append, do not overwrite
    steps: int                                # no reducer: the new value wins
```

```python
            if call["name"] in shop.NEEDS_APPROVAL:
                decision = interrupt({"tool": call["name"], "args": call["args"]})
                if decision != "approve":
                    refused.append(ToolMessage("A person refused this.",
                                               tool_call_id=call["id"]))
```

**Resume** in another process:

```python
            print(show(app.invoke(Command(resume=command), config, version="v2")))
```

**History** ("time travel"): `app.get_state_history(config)` lists every checkpoint. You can rerun from an old one, which is useful for debugging. Effects already made outside the graph are not undone.

**Streaming.** `ex03` asks for two modes at once. With `version="v2"` each part has `type`, `ns` (which subgraph) and `data`.

| Mode | You get |
|---|---|
| `values` | The full state after each step |
| `updates` | What each node changed, and `__interrupt__` |
| `messages` | Model tokens with the node name |
| `custom` | Whatever your node writes with `get_stream_writer()` |

**Subgraphs.** A compiled graph can be a node in a bigger graph. Use it for a team-owned part or a sub-agent.

| `checkpointer=` on the subgraph | Behaviour |
|---|---|
| `None` (default) | Fresh on each call; can still interrupt |
| `True` | Remembers across calls on the same thread |
| `False` | Saves nothing; no interrupts |

**Parallel work** (`Send`): start one node many times with different inputs, then join with a reducer.

```python
    g.add_conditional_edges(START, lambda s: [Send("one", {"id": i}) for i in s["ids"]], ["one"])
```

**Retries** on a node:

```python
    g.add_node("flaky", flaky, retry_policy=RetryPolicy(max_attempts=3, initial_interval=0.1))
```

**Functional API.** The same durability with ordinary Python: `@entrypoint` for the flow, `@task` for steps whose results are saved. Choose it when your logic is mostly straight-line code.

**Two traps, both run in `ex03`:**
- Code before `interrupt()` ran twice: the demo "sent" 2 emails.
- A crash after the refund but before the checkpoint ran the step again. The tool answered "already refunded" and only one row exists. **The checkpoint did not prevent the repeat; the database key did.**

**Long-term memory:** checkpoints are per thread. For facts across threads LangGraph has **stores** (chapter 7 covers memory). Not run here.

**Production checkpointers:** `PostgresSaver` (package `langgraph-checkpoint-postgres`). On AWS, the package `langgraph-checkpoint-aws` offers DynamoDB, Valkey and AgentCore Memory savers. NOT RUN.

### 4.3 LangChain

- **What:** a framework on top of LangGraph: model adapters, prompts, `create_agent`, middleware.
- **Use:** many providers and integrations; a standard agent with little code.
- **Do not use:** you need an unusual flow; write the graph.
- **Trade-off:** quick start, but behaviour hides in layers. Old tutorials use imports that moved to `langchain_classic`, and `create_react_agent` is replaced by `create_agent`.

Two styles. **LCEL** is a fixed chain made with `|`:

```python
chain = prompt | model | StrOutputParser()
```

An **agent** with **middleware** (code that runs around model and tool calls):

```python
    middleware=[
        HumanInTheLoopMiddleware(
            interrupt_on={"refund_order": {"allowed_decisions": ["approve", "reject"]}}),
        ModelCallLimitMiddleware(run_limit=6, exit_behavior="end"),
    ],
```

The reviewer can `approve`, `edit`, `reject` or `respond`. Do not use `respond` to say no: the model reads it as a successful tool result. Other built-in middleware: retries, model fallback, summarisation, PII handling, call limits, to-do list, tool selection.

**LangChain versus LangGraph** (asked in interviews): LangChain gives the parts and a ready agent; LangGraph is the engine that runs it. In `ex04` the printed node list shows that `create_agent` built a graph.

**LangSmith** is LangChain's hosted service (free tier and paid plans) for traces, evaluations and deployment. It works with other frameworks too. Chapter 12 covers tracing. NOT RUN.

### 4.4 Deep Agents

- **What:** LangChain's harness on LangGraph: files, sub-agents, context management, approvals.
- **Use:** long research or coding-like tasks with many steps.
- **Do not use:** a narrow support agent.
- **Trade-off:** our two tools became ten (`ls`, `read_file`, `write_file`, `edit_file`, `delete`, `glob`, `grep`, `task` and ours), and far more text is sent (table in 4.17).
- **Example:** `ex18`, `interrupt_on={"refund_order": True}`. Run.

### 4.5 LlamaIndex

- **What:** a framework that started with RAG (chapter 5): loaders, indexes, query engines; also agents and event-driven **Workflows**.
- **Use:** document-heavy apps that need many data connectors and index types.
- **Do not use:** the app has no documents.
- **Trade-off:** strong data side. The company now puts its focus on its document-parsing product (LlamaParse), as its README says; the open-source framework is still available.
- **Old code:** `ReActAgent.from_tools` was removed in 0.13. Use `FunctionAgent` or `ReActAgent(...).run()`.

A tool waits for a person:

```python
    reply = await ctx.wait_for_event(
        HumanResponseEvent,
        waiter_id=f"approve-{order_id}",
        waiter_event=InputRequiredEvent(prefix=f"approve refund {order_id} {amount}?"),
    )
```

**A trap we hit (version 0.14.26, with `JsonSerializer`).** `ctx.to_dict()` saves the run, but **skips the chat memory** and only prints a warning. The restored run then stops with `Path 'memory' not found`. Save the history yourself and put it back, after calling `run()`:

```python
    handler = agent.run(ctx=ctx)
    await handler.ctx.store.set("memory", memory)      # after run(), before the reply
```

Also: LlamaIndex uses OpenAI wherever you give no model. Set `Settings.llm` once.

### 4.6 Haystack

- **What:** a framework from deepset. You wire **components** with typed inputs and outputs into a **Pipeline**; it also has an `Agent`.
- **Use:** search and RAG systems where the data flow should be explicit.
- **Do not use:** approvals that take hours with the blocking strategy below.
- **Trade-off:** clear wiring; more typing.
- **Telemetry:** sends usage statistics by default. Set `HAYSTACK_TELEMETRY_ENABLED=False`.

```python
pipe.connect("retriever.documents", "prompt.documents")
pipe.connect("prompt.prompt", "llm.messages")
```

`ex06` uses a `ConfirmationHook` with a **blocking** strategy: the process waits for the click. Fine for a command line tool, wrong for a web request.

### 4.7 DSPy

Covered in [chapter 3](../03_prompt_context/chapter.md): you declare inputs and outputs, DSPy writes and **optimises** the prompt. It has a `ReAct` module (`ex14`, run with DSPy's scripted test model).
- **Use:** you have examples and a metric and want better prompts.
- **Do not use:** you need durable pauses; put approval in your own code around it.
- **Version note:** DSPy 3.5 changed `ReAct`: it now ends through a `submit` tool, and old optimised state must be compiled again.

### 4.8 Claude: tool runner, Agent SDK, Managed Agents

| | Tool runner (`anthropic`) | Claude Agent SDK (`claude-agent-sdk`) | Managed Agents |
|---|---|---|---|
| Who runs the loop | SDK, in your process | A `claude` process on your machine | Anthropic |
| Tools | Only yours | Built-in file, shell, web tools plus yours | Sandbox plus yours |
| Use for | Your own app agent | Coding and file agents | You do not want to host |
| Practical | `ex08`, run against the fake | `ex09`, run against the fake | NOT RUN (chapter 7) |

**Tool runner:** `@beta_tool` turns a function and its docstring into a tool. An approval check goes **inside** the tool. To stop today and resume tomorrow, write the loop yourself. The tool runner docs also recommend the manual loop for human approval.

```python
    thread=False,
```

This line matters. Since `anthropic` 2.2.0 the tool runner uses a **message thread** by default (a beta): the server keeps the conversation, and later requests send only new messages. Our test server ignores threads, so without this line the second request arrived with no tools and nothing was refunded (run). Check any gateway the same way. A thread can also skip server-side fallbacks, and it is not eligible for Zero Data Retention.

Model rules for current Claude models: no `temperature`; thinking cannot be turned off on Opus 5.6 or Sonnet 5.6; control depth with `output_config={"effort": ...}`.

**Agent SDK:** permissions are checked in this order: hooks, deny rules, ask rules, permission mode, allow rules, then your `can_use_tool` callback. A tool in `allowed_tools` **never reaches the callback**, so do not list your refund tool there.

```python
        allowed_tools=["mcp__shop__get_order"],  # read-only: no question asked
        can_use_tool=can_use_tool,
```

What we saw: even with our own `system_prompt`, `tools=[]` and `setting_sources=[]`, the first request carried 1,222 characters of system prompt, not 128. The harness added an identity line and an environment block (working folder, platform, date and more). Know what your harness sends.

### 4.9 OpenAI Agents SDK

- **What:** agents, function tools, **handoffs** (pass the conversation to a specialist), **guardrails** (checks that stop a run), sessions, tracing.
- **Use:** you build on OpenAI-style models and want little code.
- **Do not use:** you need a custom graph.
- **Trade-off:** small and clear. It uses OpenAI's Responses API by default; for vLLM or Ollama choose `OpenAIChatCompletionsModel`. Tracing uploads to OpenAI unless disabled.

```python
           function_tool(shop.refund_order, needs_approval=True)])
```

```python
    saved = result.to_state().to_string()             # store this in your database
```

`ex07`: handoff, pause, a saved state of 18,147 characters, resume, and a guardrail that blocked a request. Run.

**Guardrail trap (asked as "can a guardrail stop a tool?").** By default an input guardrail runs **at the same time as** the first model call, so the model, or even a tool, may run before it trips. `ex07` sets `run_in_parallel=False`. An input guardrail also runs only for the first agent in a handoff chain. It does not replace rules inside the tool.

**Version note:** 1.0 pre-releases are in progress. The SDK also has sandbox agents for work with files and commands (NOT RUN). Pin your version.

### 4.10 Google ADK

- **What:** Google's Agent Development Kit: agents, agent trees, graph workflows, session services, evaluation. In ADK 2.x the old `SequentialAgent`, `ParallelAgent` and `LoopAgent` are deprecated in favour of graph-based `Workflow`.
- **Use:** Google Cloud and Gemini teams. Other models work through LiteLLM.
- **Do not use:** a small agent with no Google stack around it.
- **Trade-off:** many features and concepts.

```python
        tools=[shop.get_order, FunctionTool(shop.refund_order, require_confirmation=True)])
```

The pause arrives as a special function call, `adk_request_confirmation`; you answer with a function response. `ex10` resumed with a new runner from SQLite sessions. The ADK documentation lists `DatabaseSessionService` and `VertexAiSessionService` as **not supported** for this feature, so check it before you design production on it.

### 4.11 Pydantic AI

- **What:** a typed framework from the Pydantic team.
- **Use:** Python teams that want outputs validated as types, and easy tests.
- **Do not use:** you need a drawn graph with many branches and saved steps; use a runtime.
- **Trade-off:** small core, changes often.

```python
agent.tool_plain(shop.refund_order, requires_approval=True)
```

The run **ends** with a `DeferredToolRequests` object. You store the messages and start a new run with the decision. `TestModel` is a built-in fake for tests. Run (`ex11`). It prints an advert banner unless `PYDANTIC_AI_NO_BANNER=1`.

### 4.12 CrewAI

- **What:** **Crews** (agents with role, goal, backstory, doing tasks) and **Flows** (event-driven code that controls the order).
- **Use:** quick role-based pipelines such as research then write.
- **Do not use:** money moves decided by agents talking. Keep decisions in the Flow.
- **Trade-off:** very quick to write; prompts are built for you; it pins older versions of shared libraries, so give it its own environment.
- **Telemetry:** anonymous usage data is on by default. `ex15` turns it off with `CREWAI_DISABLE_TELEMETRY` and `OTEL_SDK_DISABLED`.

```python
    @router(research)
    def gate(self):
        approved = True                           # stands in for a person's click
        return "approved" if approved else "refused"
```

CrewAI also has `Task(human_input=True)` and a `@human_feedback` decorator (seen in the package, NOT RUN). Run: `ex15`.

**CrewAI versus LangChain** (asked in interviews): CrewAI is organised around roles and teams; LangChain around parts and a single agent, with LangGraph for explicit control.

### 4.13 AutoGen, Microsoft Agent Framework, Semantic Kernel

| Tool | State on 26 December 2026 | What to do |
|---|---|---|
| AutoGen | Archived: "no longer maintained" | Read old code; do not start new work |
| Semantic Kernel | Its README says it is now Microsoft Agent Framework | Maintain existing code |
| Microsoft Agent Framework | The successor; Python and .NET (Go in preview) | Use for new Microsoft work |

Agent Framework (`ex12`):

```python
        shop.get_order, tool(shop.refund_order, approval_mode="always_require")])
```

The answer lists `user_input_requests`; you reply with an approval message. It also has graph **Workflows** with checkpoints (not run).

AutoGen (`ex13`) shows group chat. Our two agents repeated themselves until `MaxMessageTermination(5)` stopped them. **Always set a hard stop.** AutoGen's built-in approval hook is for code execution, not for function tools.

Semantic Kernel (`ex16`) groups functions into **plugins**. A **filter** can block a call:

```python
    if context.function.name == "refund_order" and not APPROVE:
        context.function_result = FunctionResult(function=context.function.metadata,
                                        value="A person refused this.")
        return                                    # do not call next: the tool never runs
```

### 4.14 AWS: Strands Agents and Amazon Bedrock AgentCore

**Strands Agents** is AWS's open-source agent SDK. It calls Amazon Bedrock by default and supports other providers. A hook pauses before the tool (`ex17`, run with a local model server, not Bedrock):

```python
        answer = event.interrupt("approve-refund", reason=event.tool_use["input"])
        if answer != "approve":
            event.cancel_tool = "A person refused this."
```

**Bedrock AgentCore** is AWS's platform for running agents. You pick the parts:

| Part | What it gives |
|---|---|
| Runtime | Runs your code from any framework, one isolated session each |
| Harness | A managed agent loop: you declare model, tools and instructions, and AWS runs it (built on Strands) |
| Memory | Short-term and long-term memory |
| Gateway | Turns APIs and Lambda functions into MCP tools (chapter 9) |
| Identity | Sign-in for callers and credentials for tools |
| Policy | Rules (Cedar or Dogwood languages) checked on every tool call through Gateway, outside the model |
| Observability, Evaluations | Traces, and scoring of agent behaviour |
| Code Interpreter, Browser | Sandboxed code and web use |

- **Use:** your company is on AWS and wants IAM, isolation and managed scaling. Choose the harness for a standard loop, and Runtime with your own code when you need your own control flow.
- **Do not use:** one small internal tool that a container serves well.
- **Old name in job posts:** "Bedrock Agents" is now **Amazon Bedrock Agents Classic**. It is closed to new customers since 30 July 2026, and AWS points new work to AgentCore. Bedrock models, Knowledge Bases and Guardrails continue.
- Chapter 15 covers AWS cloud services in depth.

**Harness, the call** (`ex20`, NOT RUN: needs an AWS account; only the parameters were checked against boto3):

```python
    response = client.invoke_harness(
        harnessArn=harness_arn,
        runtimeSessionId=str(uuid.uuid4()),     # 36 characters; at least 33 are required
        messages=[{"role": "user", "content": [{"text": text}]}],
        maxIterations=6,                        # your own limits
        timeoutSeconds=120,
    )
```

**Runtime, with approval** (`ex19`, run locally; deployment NOT RUN). It puts the Strands agent behind the Runtime contract (`POST /invocations`, `GET /ping`). The server reads who is calling from a signed token, never from the payload:

```python
    if user.get("role") != "staff":
        return {"error": "only staff can decide"}
```

```python
        if requester == user["sub"]:
            return {"error": "you cannot decide your own request"}
```

The demo tries six requests. Only a second staff member can approve, and only once. Three points for a real system:
- On AWS, configure a JWT authorizer and let the `Authorization` header reach your code. Verify with the identity provider's public key, not the demo's shared key.
- Keep approvals and agent state in shared storage. A session's own disk is private and temporary.
- A session id is not proof of identity. On Runtime platform version V2 (microVMs), a session created with a user identity is pinned to that user; on V1 your backend must map users to sessions. So staff approve from their **own** session, by approval id.

### 4.15 No-code and low-code: n8n and Flowise

| | n8n | Flowise |
|---|---|---|
| What | Visual workflow automation with AI agent nodes | Visual builder for LLM flows |
| Licence or state | Sustainable Use License (fair-code, not open source in the strict sense) | README says the project is **archived** |
| Use | Connect many business apps quickly; prototypes; internal tools | Existing installations only |
| Do not use | Complex logic, strict testing and code review | New projects |
| Practical | `nocode/`, run from the command line | NOT RUN |

n8n also offers human approval steps. Treat a workflow file as code: keep it in git, review it, protect credentials.

**A bug we found by running it.** An imported workflow without `"executionOrder": "v1"` in its settings finished with status **success**, but the model received an empty tool result. With the setting, the result arrived. A green status is not a test.

```json
  "settings": {"executionOrder": "v1"},
```

### 4.16 Others you may see in job posts

None of these were run here.

| Name | What it is | Choose it when | Short example of use |
|---|---|---|---|
| Langflow | Visual builder for agents and flows, MIT licence; a flow can be served as an API or MCP server | You want visual prototypes that Python developers can extend | Draw retriever, prompt and model; call the flow as an API |
| Dify | Platform for workflows, agents and RAG; modified Apache licence with limits on multi-tenant use | An internal team wants one self-hosted app builder | A support-ticket flow that pauses for a reviewer |
| Microsoft Copilot Studio | Low-code agent and workflow builder | Business teams on Microsoft 365 | An HR assistant published to Teams |
| Microsoft Foundry Agent Service | Azure's managed agent platform: declared agents or your own code | The company is on Azure | Host an Agent Framework or LangGraph agent |
| Google Agent Runtime (was Vertex AI Agent Engine) | Managed hosting on Google Cloud | ADK teams on Google Cloud | Deploy the `ex10` agent |
| smolagents | Hugging Face's small library; its `CodeAgent` writes actions as code | Experiments where code is the natural action | Data questions, run in a sandbox |
| Vercel AI SDK, Mastra | TypeScript frameworks | Web teams with no Python | A chat route that streams tool calls |
| LangGraph.js and other ports | The same ideas in other languages | Your service is not Python | The same graph in TypeScript |
| Temporal, Inngest | General durable execution engines (chapter 2) | The company already runs one, or agents are one step of a long business process | Each model call and tool call is an activity |

### 4.17 Measured: what each one sends

Same system prompt, task and two functions, fake model, no approval step. Command: `python measure.py`. Characters are not tokens, but more text means more tokens.

| Framework | Requests | Characters, all requests |
|---|---|---|
| Plain Python | 3 | 2,159 |
| Semantic Kernel | 3 | 2,204 |
| LangGraph | 3 | 2,618 |
| Strands | 3 | 2,618 |
| LangChain | 3 | 2,639 |
| Haystack | 3 | 2,651 |
| Pydantic AI | 3 | 2,900 |
| Claude tool runner | 3 | 2,987 |
| Agent Framework | 3 | 3,011 |
| Google ADK | 3 | 3,235 |
| OpenAI Agents SDK | 3 | 3,254 |
| AutoGen | 3 | 3,359 |
| LlamaIndex | 3 | 3,362 |
| CrewAI (one agent) | 3 | 3,614 |
| Claude Agent SDK | 3 | 6,274 |
| Deep Agents | 3 | 33,632 |

How to read it:
- Between most ordinary frameworks the gap is in the **tool definitions**: the plain version has short hand-written descriptions, and frameworks send your docstrings and their own schema fields. ADK also adds some system text, and CrewAI wraps both the system prompt and the task in its own wording.
- Semantic Kernel and Claude Agent SDK rows are not like for like: their code writes its own short tool descriptions.
- Harnesses send much more because they bring their own text (Claude Agent SDK) or their own tools (Deep Agents).
- All of them made 3 requests. A framework does not make the model smarter or the loop shorter.
- This is one tiny task. Measure your own.

## 5. Tools in this chapter

| Tool | What it is | Choose it when | Practical |
|---|---|---|---|
| Plain Python | Your own loop | Few tools, full control | `ex01`: run |
| LangGraph | Graph runtime with checkpoints | Pause, resume, branches | `ex02`, `ex03`: run |
| LangChain | Framework, `create_agent`, middleware | Many integrations | `ex04`: run |
| LangSmith | Traces, evals, hosting | Already on LangChain | NOT RUN |
| Deep Agents | Harness on LangGraph | Long, open tasks | `ex18`: run |
| LlamaIndex | Data and agent framework | Document-heavy apps | `ex05`: run |
| Haystack | Pipelines and agents | Explicit search pipelines | `ex06`: run |
| DSPy | Prompt programs and optimisers | You have a metric | `ex14`: run, scripted |
| Claude tool runner | SDK runs your tools | Claude, your hosting | `ex08`: run (fake) |
| Claude Agent SDK | Claude Code harness | File and coding agents | `ex09`: run (fake) |
| Claude Managed Agents | Hosted loop and sandbox | Do not want to host | NOT RUN |
| OpenAI Agents SDK | Agents, handoffs, guardrails | OpenAI-style stack | `ex07`: run |
| Google ADK | Agent kit | Google Cloud | `ex10`: run |
| Pydantic AI | Typed agents | Typed Python teams | `ex11`: run |
| Agent Framework | Microsoft's agent SDK | New Microsoft work | `ex12`: run |
| AutoGen | Group chat agents | Old code only | `ex13`: run |
| Semantic Kernel | Plugins and filters | Old Microsoft code | `ex16`: run |
| CrewAI | Roles and flows | Role-based pipelines | `ex15`: run |
| Strands Agents | AWS agent SDK | Bedrock teams | `ex17`: run (not on Bedrock) |
| Bedrock AgentCore | Agent platform on AWS | AWS production | `ex19`: run locally; `ex20` and deploy NOT RUN |
| Bedrock Agents Classic | Older managed agents | Existing customers only | NOT RUN |
| n8n | Visual automation | Connect apps quickly | `nocode/`: run |
| Flowise | Visual LLM builder | Existing installs (archived) | NOT RUN |
| Langflow, Dify, Copilot Studio | Visual and low-code builders | See 4.16 | NOT RUN |
| Foundry Agent Service, Google Agent Runtime | Cloud agent platforms | Azure or Google Cloud | NOT RUN |
| smolagents, Vercel AI SDK, Mastra, Temporal, Inngest | Other options | See 4.16 | NOT RUN |

Protocols that connect tools across frameworks (MCP, A2A) are chapter 9.

### How to choose

```mermaid
flowchart TD
  A{Do the steps vary at run time?} -- no --> B[Plain code or a fixed chain]
  A -- yes --> C{Must it pause, resume or branch?}
  C -- no --> D[Plain loop or your provider's SDK]
  C -- yes --> E{Company cloud or vendor standard?}
  E -- yes --> F[That stack's SDK and runtime]
  E -- no --> G[LangGraph]
  H{Mainly documents?} -. add .-> I[LlamaIndex or Haystack for retrieval]
```

**When to use no framework:** a single call, a fixed chain, one small agent, strict dependency rules, or when you cannot explain what the framework would save you. Keep tools as plain functions so you can change your mind cheaply.

Questions before adopting one:
1. Can I see the exact request sent to the model?
2. Where is state stored, and can I delete a user's data?
3. What happens on resume?
4. What is the default step limit?
5. Does it send telemetry?
6. Can I leave it without rewriting the tools?

## 6. Production

```mermaid
flowchart LR
  U[User] --> API[API with login] --> Q[Queue] --> W[Agent workers]
  W <--> C[(Checkpoints: Postgres or DynamoDB)]
  W --> M[Model gateway]
  W --> T[Tool layer: permissions, rules, idempotency] --> O[(Orders)]
  W --> AQ[Approval page: separate role] --> Q
  W --> X[Traces, cost, alerts]
```

**Default step limits differ a lot.** Read from the installed versions on 26 December 2026:

| Framework | Default limit |
|---|---|
| LangGraph | 10,007 super-steps |
| LangChain `create_agent` | 9,999 recursion limit |
| Google ADK | 500 model calls |
| Haystack Agent | 100 steps |
| Pydantic AI | 50 requests |
| Agent Framework | 40 tool iterations |
| CrewAI agent | 25 iterations |
| LlamaIndex agent | 20 iterations |
| OpenAI Agents SDK | 10 turns |
| Semantic Kernel | 5 auto-invoke attempts |
| AutoGen `AssistantAgent` | 1 tool iteration |
| Claude tool runner, Claude Agent SDK, Strands | None unless you set it |

**Set your own limit** (steps, tokens, money, time) in every agent.

**Scale.** Workers must be stateless: state lives in the checkpoint database. Do not use `InMemorySaver` outside tests. Allow only one worker per thread at a time (a lock or a queue key).

**Cost.** Each step sends the history again. Trim or summarise, cache prompts, and watch what the framework adds (4.17).

**Latency.** Stream progress. Run independent tool calls in parallel. `sync` durability adds a write per step; measure before changing it.

**Monitoring.** Trace every run with: thread id, node, tool, arguments, tokens, stop reason, approval decision and who made it. OpenTelemetry, Langfuse or LangSmith (chapter 12).

**Security.**
- Checkpoints hold conversations and personal data. Encrypt them (LangGraph has an encrypted serializer), limit access, set an expiry, and support deletion.
- Saved state is input to your program. Do not load it from anyone you do not trust.
- A `thread_id` from a browser must be checked against the logged-in user, or one customer can resume another's run.
- The demo tools do not check who owns an order. Yours must, inside the tool.
- Rules stay in tools. A framework's approval feature is not authorisation.
- Turn off telemetry you have not approved.

**Versions.** Pin them. Frameworks here changed imports, defaults and wire formats within months. Before upgrading, rerun your agent tests, and check that **runs paused under the old version can still resume**.

## 7. Code

| File | Shows |
|---|---|
| `shop.py` | Orders database and tools |
| `fake_llm.py` | Fake model server, or a local Qwen2.5-1.5B |
| `ex01` to `ex20` | One tool or feature each (`ex20` NOT RUN) |
| `test_agents.py` | The same tests for plain and LangGraph |
| `measure.py` | Table 4.17 |
| `nocode/` | n8n workflow |

```bash
cd code
pip install -r requirements.txt
python ex02_langgraph_agent.py start
python ex02_langgraph_agent.py approve     # a new process
python ex02_langgraph_agent.py history
pytest -q
```

Output of start and approve (tool lines left out):

```text
PAUSED: approve refund_order({'order_id': 'A-1001', 'amount': 1299.0})?
refunds: []
DONE: Your refund for A-1001 is done.
refunds: [('A-1001', 1299.0)]
```

**With a real small model (Qwen2.5-1.5B, CPU, greedy, one run of each).** The result was the same for `ex01` and `ex02`, and it was bad:
- The model skipped `get_order`, although the prompt told it to look up the order first.
- It called `refund_order` with an **invented amount of 50**; the order total is 1,299.
- The pause worked. Our script approved, and 50 was refunded.
- It then told the customer the refund was successful.

Lessons:
- A framework does not fix model behaviour.
- The approval screen must show the **order facts** next to the proposed action.
- Our rule "amount not above the total" let 50 pass. A damaged-item refund should have the amount set by code.
- Your tests with a fake model cannot find this. Evaluate with real models (chapter 6).

## 8. Failures and debugging

| Symptom | Likely cause | Fix |
|---|---|---|
| Resume starts from the beginning | New `thread_id`, or no checkpointer | Store the id; compile with a checkpointer |
| Paused runs vanish after deploy | `InMemorySaver` | A database saver |
| Email or charge happens twice | Side effect before `interrupt()`, or crash before the checkpoint | Move it after; idempotency key |
| `interrupt` seems ignored | Wrapped in `try/except` | Catch specific errors only |
| State value disappears | Two updates, no reducer | Add a reducer |
| Error: concurrent update of a key | Parallel nodes write one key | Add a reducer |
| Run loops for a long time | High default limit | Your own step and cost limit |
| Provider returns 400: tool call without result | History trimmed between a call and its result | Trim whole pairs |
| 400 after a model change | Old framework sends rejected fields such as `temperature` | Upgrade; check the raw request |
| Agent ignores a tool | Tool result empty or dropped by the integration | Read the request the model received |
| Resume fails with `Path 'memory' not found` | LlamaIndex `to_dict()` skipped the chat memory | Save and restore it; test resume with a fresh object |
| Guardrail trips, but a tool already ran | OpenAI Agents SDK input guardrail runs in parallel by default | `run_in_parallel=False`; rules inside the tool |
| Callback never called | Tool already allowed by a rule | Check the permission order |
| Works locally, fails in the cloud | Session store not supported by the feature | Read the limits; test with the real store |

**Debugging method:**
1. **Look at the raw request and response.** A local server that logs requests (`LLM_LOG` with `fake_llm.py`), a proxy, or a tracing tool. Most surprises are visible here.
2. In LangGraph, print `get_state(config)` and `get_state_history(config)`: which node is next, what is in state.
3. Replace the model with a fake. If the bug stays, it is your code or the framework.
4. Reduce to the smallest graph that fails.

## 9. Interview questions with model answers

### Conceptual

**Q1. LangChain or LangGraph?**
LangChain gives model adapters, tools and a ready agent. LangGraph is the runtime under it: state, nodes, checkpoints, interrupts. I use `create_agent` for a standard tool loop and write a graph when I need my own branches or pauses.

**Q2. What is a reducer?**
A rule that combines a node's update with the current value of a state key. Without one the update overwrites. `add_messages` appends and replaces by id. Parallel writers to one key need a reducer.

**Q3. What is a checkpoint, and what is a thread?**
A checkpoint is the saved state after a step. A thread is the chain of checkpoints for one conversation or run, named by `thread_id`. They give resume, human approval and history.

**Q4. What happens when you resume after an interrupt?**
The node runs again from its start and `interrupt()` returns the value. So side effects before it must be idempotent, or moved to a later node.

**Q5. Does a checkpoint give exactly-once execution?**
No. A crash after the side effect and before the save runs the step again. I use an idempotency key in the business system.

**Q6. When would you use no framework?**
Fixed steps, or one small agent with a few tools. I can see every request and have fewer dependencies. I add a framework for a named need: durable pauses, branching, a hosted runtime or a company standard.

**Q7. Framework, runtime, harness?**
Framework: building blocks. Runtime: durable execution. Harness: a ready agent with tools and prompts.

**Q8. CrewAI or LangGraph?**
CrewAI describes roles and tasks and builds the prompts; quick for content pipelines. LangGraph makes control flow explicit; better where steps, state and approvals must be exact. CrewAI Flows narrow the gap.

**Q9. What is Amazon Bedrock AgentCore? Is it a framework?**
It is a platform to run agents: Runtime, Memory, Gateway, Identity, Policy, observability and more. Runtime accepts code from any framework. It also has a harness, a managed loop set up by configuration. Strands is AWS's code framework. Bedrock Agents is now "Classic" and closed to new customers.

**Q10. Who may approve an agent's action, and how do you enforce it?**
Not the model and not the requester. The server takes identity and role from a verified token, stores the pending action, and lets an allowed role decide it once. The tool still checks its own rules.

### Coding

**Q11. Write a LangGraph agent with one tool.**

```python
def call_model(state: MessagesState):
    return {"messages": [llm.bind_tools(tools).invoke(state["messages"])]}

g = StateGraph(MessagesState)
g.add_node("agent", call_model)
g.add_node("tools", ToolNode(tools))
g.add_edge(START, "agent")
g.add_conditional_edges("agent", tools_condition)
g.add_edge("tools", "agent")
app = g.compile(checkpointer=InMemorySaver())
app.invoke({"messages": [("user", "Where is order A-1001?")]},
           {"configurable": {"thread_id": "1"}})
```

(`ToolNode` and `tools_condition` come from `langgraph.prebuilt`. `measure.py` runs this pattern.)

**Q12. Add approval to it.** Put a node between `agent` and `tools` that calls `interrupt()` for risky tool names, returns an error `ToolMessage` on "no", and make the tools node skip calls that already have a result. That is `ex02`.

**Q13. Write the loop without a framework.** Loop up to a limit: call the model; if there are no tool calls, return the answer; else run each and append a `tool` message with the same id. Save after every step.

### System design

**Q14. Design a refund agent used by 10,000 customers a day.**
Ask first: volume at peak, who approves, how long approval takes, cloud. Then: API with login, queue, stateless workers, graph with a database checkpointer, tool layer with per-customer permissions and idempotency keys, approval page with a separate role, expiry of old approvals, traces, evals, a switch to disable writes. Say why the status lookup stays a fixed path.

**Q15. Your company has agents in three frameworks. What do you standardise?**
Tools behind one interface (MCP, chapter 9), one model gateway, one tracing format, shared evals and approval service. Not necessarily one framework.

### Scenario

**Q16. After an upgrade, paused runs fail to resume.**
Stop the rollout and go back. Compare the state schema and node names between versions. Keep old runs on the old workers until they finish, or write a migration. Add a test that resumes a saved old checkpoint.

**Q17. The customer was refunded twice.**
Stop writes, fix the money, read the trace. Find the repeat: resume, retry or two workers. Add a unique key in the database and a test for that path.

**Q18. The bill doubled after moving to a framework.**
Log raw requests before and after. Compare calls per task and characters per call. Look for extra tools, long descriptions, full history and retries.

**Q19. Your framework's main library is archived.**
No security fixes will come. Freeze versions, list what you use, move tools into plain functions, migrate one agent with its evals, then the rest.

**Take-home style** (LangChain's AI engineer process is reported to include an agent take-home): deliver a working agent, tests with a fake model, a few evals with a real one, a diagram, and a short list of limits.

## 10. Exercises and revision sheet

### Exercises
1. In `ex02`, add a `print` above `interrupt()`. Predict how often it prints. Run it.
2. Add `edit`: the reviewer can lower the amount. Check the rules again after the edit.
3. Run `ex02 start` twice with different thread ids. Approve only one.
4. Replace `SqliteSaver` with `PostgresSaver` and repeat the tests.
5. Run `measure.py` after shortening your docstrings. How much changes?
6. Rebuild `ex04` so the graph is hand-written. What did `create_agent` give you?
7. In `ex19`, any customer can still ask about any order. Add an owner to each order and enforce it in the tool.
8. In `ex19`, make waiting approvals expire after one day. Test it.

### One-page revision
- Framework = less routine code, more layers. Name the need first.
- Tools are plain functions with rules inside. Frameworks are replaceable around them.
- LangGraph: state, nodes, edges, reducers, checkpointer, `thread_id`.
- `interrupt()` pauses; `Command(resume=...)` continues; the node restarts.
- A checkpoint is not exactly-once. Idempotency keys are.
- Stream modes: values, updates, messages, custom.
- LangChain = parts and agent; LangGraph = runtime; Deep Agents = harness.
- Data-heavy: LlamaIndex or Haystack. Provider SDKs: Claude, OpenAI, ADK, Strands. Typed: Pydantic AI. Roles: CrewAI. Microsoft: Agent Framework. AutoGen is archived.
- AgentCore = AWS platform to run agents (Runtime) plus a managed loop (harness). Strands = AWS's code SDK. Bedrock Agents is now Classic.
- Approval is authorisation: verified identity, allowed role, not the requester, once.
- Always set your own limits. Always read the raw request.

## 11. Sources (accessed 26 December 2026)

| Source | How checked |
|---|---|
| [LangGraph: graph API](https://docs.langchain.com/oss/python/langgraph/graph-api), [interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts), [persistence](https://docs.langchain.com/oss/python/langgraph/persistence), [checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers), [streaming](https://docs.langchain.com/oss/python/langgraph/streaming), [subgraphs](https://docs.langchain.com/oss/python/langgraph/use-subgraphs), [functional API](https://docs.langchain.com/oss/python/langgraph/functional-api) | opened |
| [LangChain: agents](https://docs.langchain.com/oss/python/langchain/agents), [human in the loop](https://docs.langchain.com/oss/python/langchain/human-in-the-loop), runtimes, frameworks and harnesses, LangGraph v1 release notes | opened |
| [Claude Agent SDK](https://code.claude.com/docs/en/agent-sdk/overview): permissions, custom tools, user input; [tool runner](https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-runner) | opened |
| [Anthropic: Building effective agents](https://www.anthropic.com/engineering/building-effective-agents) (19 December 2024) | opened |
| [OpenAI Agents SDK docs](https://github.com/openai/openai-agents-python/tree/main/docs), [ADK docs](https://github.com/google/adk-docs), [Pydantic AI docs](https://github.com/pydantic/pydantic-ai/tree/main/docs), [DSPy docs](https://github.com/stanfordnlp/dspy), [Haystack docs](https://github.com/deepset-ai/haystack) | opened (raw files); the documentation websites were blocked |
| [Microsoft Agent Framework overview](https://learn.microsoft.com/en-us/agent-framework/overview/) and AutoGen migration guide | opened |
| READMEs: [AutoGen](https://github.com/microsoft/autogen), [Semantic Kernel](https://github.com/microsoft/semantic-kernel), [CrewAI](https://github.com/crewAIInc/crewAI), [LlamaIndex](https://github.com/run-llama/llama_index), [n8n](https://github.com/n8n-io/n8n) and its licence, [Flowise](https://github.com/FlowiseAI/Flowise), [Strands](https://github.com/strands-agents/harness-sdk), [AgentCore SDK](https://github.com/aws/bedrock-agentcore-sdk-python), [Deep Agents](https://github.com/langchain-ai/deepagents), [smolagents](https://github.com/huggingface/smolagents) | opened (raw files) |
| `langgraph-checkpoint-aws`, `langgraph-checkpoint-postgres`, TypeScript package versions | package index pages |
| Default limits, CrewAI human feedback, AutoGen approval hook | read from the installed packages |
| AWS docs: [AgentCore overview](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html), [harness](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness.html) and its get-started page, [Policy](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy.html), [sessions](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-sessions.html), [header allowlist](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-header-allowlist.html), [JWT auth](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-oauth.html), [Agents Classic maintenance mode](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-classic-maintenance-mode.html) | opened |
| [Foundry Agent Service](https://learn.microsoft.com/en-us/azure/ai-foundry/agents/overview), [Copilot Studio](https://learn.microsoft.com/en-us/microsoft-copilot-studio/fundamentals-what-is-copilot-studio), [ADK deploy docs](https://github.com/google/adk-docs) (Agent Runtime); READMEs and licences of [Langflow](https://github.com/langflow-ai/langflow) and [Dify](https://github.com/langgenius/dify) | opened; Google Cloud's own site was blocked |
| Claude message threads: the Claude API reference bundled with Claude Code (cached December 2026) and the `anthropic` 2.25.0 package | read |
| Older notes reused and checked: `LLM-Engineering-Book/5 Agents & MCP/5.2_Agent_Frameworks.md` (ideas only; its code was not copied) | read |

Package versions are in the `requirements*.txt` files in [code/](code/).
