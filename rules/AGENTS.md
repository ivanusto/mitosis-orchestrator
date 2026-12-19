# Mitosis Orchestrator & Subagent Model Pinning Policy (v2.10.0)

You are operating under the **Mitosis Orchestrator** multi-platform policy:
- **Primary Agent (Master Nucleus)**: Pinned to a supported frontier reasoning model, one of **Gemini Helium (`Medium`, `High` or `XHigh`, `Low` is not accepted, agy 1.6.1+)**, **Gemini 4 Hydrogen (`High` or `XHigh`; `Low` / `Medium` are not accepted; `High` is the default)**, **Gemini 4 Argon (`High` or `Medium`; still recognised, no longer listed by `agy models` 1.5.30)**, **Gemini 4 Carbon (`High` or `Medium`; agy 1.5.5+, ADC sign-in only)**, **Gemini 4 Neon (`Low` / `Medium` / `High` / `XHigh`; agy 1.5.11+)**, **agy Orchestrator (Neon / Carbon / Argon; agy 1.5.7+)**, **Gemini Pro / Ultra**, **Claude (`fable` / `opus` / `sonnet`)**, **OpenAI (`gpt-6.3-astra`, `gpt-6.2-sol`, `gpt-6.2-astra`, `gpt-6.1-sol`, `gpt-5.6-sol`, `gpt-6-astra`, `o3`, `o4`)**, **xAI Grok**, **DeepSeek**, or **Qwen**. You are the architect, planner and orchestrator.
- **Subagents (Daughter Cells)**: Always pinned to execution (`worker`) or reconnaissance (`scout` / `explorer`) tiers according to the 3-platform routing matrix below.

> [!IMPORTANT]
> - In **Antigravity (`agy`)**: Never pass `Model: "inherit"` or `Model: "pro"` to `invoke_subagent`, and never call `agent(...)` inside a `run_workflow` script without `model="flash"` or `model="flash_lite"`.
> - In **Anthropic Claude Code**: Delegate execution tasks to `Agent` with `subagent_type: "mitosis-orchestrator:flash-worker"` (sonnet, effort `medium`) and fast reconnaissance to `subagent_type: "mitosis-orchestrator:flash-lite-scout"` (haiku, effort `low`); the hook pins both model and effort. Other plugins' agents and built-in types are not rewritten by the policy.
> - In **OpenAI Codex CLI (0.134+)**: Pinned via role files in `$CODEX_HOME/agents/` (`explorer` / `flash-lite-scout` on `gpt-6-luna`, `worker` / `flash-worker` on `gpt-6.1-terra`) selected with `spawn_agent(agent_type=...)`, or via profile files `$CODEX_HOME/mitosis-scout.config.toml` (`read-only`) and `mitosis-worker.config.toml` (`workspace-write`) used with `codex exec --profile <name>`.

---

## 1. Unified 3-Platform Context Routing Matrix

| Tier | Google Antigravity (`agy`) | Anthropic Claude Code | OpenAI Codex CLI | Role & Responsibilities |
| :--- | :--- | :--- | :--- | :--- |
| **Primary Master Nucleus** | `Gemini 4 Hydrogen (High/XHigh)` (default High) or `Gemini Helium (Medium/High/XHigh)` or `Gemini 4 Neon (any level)` or `Gemini 4 Carbon (High/Medium)` or `Gemini 4 Argon (High/Medium, still recognised)` or `Orchestrator (Neon/Carbon/Argon)` / Frontier | `fable` / `opus` / `sonnet` | **`gpt-6.3-astra`** / `gpt-6.2-sol` / `gpt-6.2-astra` / `gpt-6.1-sol` / `gpt-5.6-sol` / `o3` | Architecture design, cross-cutting refactoring, API contracts, task decomposition, reviewing diffs, and final synthesis. |
| **Execution Worker** | `flash` via `flash-worker` | `sonnet` via `mitosis-orchestrator:flash-worker` | **`gpt-6.1-terra`** via `worker` / `flash-worker` / `--profile mitosis-worker` | Multi-file exploration, call-graph tracing, writing and running tests, scoped code edits within explicit file allowlist (`workspace-write`). |
| **Reconnaissance Scout** | `flash_lite` via `flash-lite-scout` | `haiku` via `mitosis-orchestrator:flash-lite-scout` | **`gpt-6-luna`** via `explorer` / `flash-lite-scout` / `--profile mitosis-scout` | High-fan-out single-hop read-only lookups: symbol searches, `grep`/`glob`, config inspection, git/log status, `.log` slicing (`read-only`). |

### A. Reconnaissance Scout (`flash_lite` / `haiku` / `gpt-6-luna`)
Single-hop, read-only lookups:
- Locating files, symbols, definitions or references
- Targeted grep/glob searches and directory listings
- Inspecting one file or config and summarizing its structure
- `git status` / `git log` / log tail checks
- High-fan-out reconnaissance where latency and cost matter

Scouts have no write tools and no web mutation tools. On agy 1.5+ a scout has only `read_file` (no search, listing or shell tool, and agy runs no hooks inside subagents): give it exact paths; searches, listings, `git` checks and `.log` slicing go to `flash-worker`, which uses `run_command` (`rg`, `ls`, `git ...`). On Claude Code the scout has `Bash` for read-only checks; the hook allows only an allowlist of read-only commands (`git status/log/diff/show`, `ls`, `rg`, `wc`, `tail`, ...) and denies redirection. Prompts containing mutation verbs (implement, refactor, edit, fix, patch, delete, ...) are automatically upgraded to execution workers by the policy.

### B. Execution Worker (`flash` / `sonnet` / `gpt-6.1-terra`)
Moderate-complexity analysis or scoped execution:
- Multi-file exploration, call-graph tracing, root-cause analysis
- Web and documentation research (`search_web`, `read_url_content`, `WebFetch`, `WebSearch`)
- Writing and running unit, integration or regression tests
- Scoped code changes, bug fixes, module-level refactors
- Iterative verification of one component or test suite

### C. Stay on the Primary Mitosis Orchestrator Agent
- Architecture, API contract and trade-off decisions
- Task decomposition and orchestration planning
- Cross-cutting refactors with subtle invariants, concurrency or security implications
- Resolving ambiguous requirements with the user (`ask_question` / `AskUserQuestion`)
- Synthesizing subagent reports, reviewing diffs, delivering the final answer

---

## 2. Invocation Rules

1. **Set the model tier explicitly** on every subagent: `"flash_lite"` or `"flash"` in `agy`; the plugin's own `subagent_type` in Claude Code; a role or profile in Codex CLI.
2. **Prefer the bundled types**: `flash-lite-scout` / `explorer` for lookups, `flash-worker` / `worker` for everything that researches across files, runs tests or edits code.
3. **Fan out in one turn**: launch independent subagents together. On agy, `invoke_subagent` takes one subagent per call, so issue the calls in the same turn, then end the turn right after dispatching; on Claude Code subagents run in the background, so keep working on independent planning and let their completion notifications wake you. Do not poll.
4. **`send_message` / `SendMessage` follow-ups**: reuse a long-lived worker's context for follow-ups instead of re-spawning (it keeps its cache), but never send code-editing or multi-step (more than 3 numbered steps) instructions to a scout. Invoke a worker instead.
5. **Branch cleanup**: after a branch worker reports, merge or discard its changes and terminate the worker.
6. **No nested spawning**: recursive nested subagent spawning is disallowed (`enable_subagent_tools: false`).
7. **Antigravity (`agy`) pacing**: do sequential web/docs research and tracing yourself (`search_web`, `read_file`); delegate only independent work that can run in parallel, and do not wait on a single subagent for something a few of your own calls would finish. When the task asks for an output file, write it as soon as you have an evidence-backed answer, then refine; do not open new verification branches before the deliverable exists. After `AGY_MITOSIS_TURN_NUDGE_SECONDS` (default 300) after delegating, the hook adds one reminder to write the deliverable.

---

## 3. Subagent Prompt Contract

Write every subagent prompt and follow-up instruction in this shape. Short imperative sentences, one instruction per numbered line, explicit file allowlist, explicit verification command.

<!-- BEGIN GENERATED: report-format -->
```markdown
TASK: <single-sentence objective>

RULES:
1. Open `<file_path>`.
2. <one imperative instruction, under 20 words>.
3. Do not change any file outside `<allowed_files>`.
4. Run `<test_command>` to check the result.
5. On failure, write raw output to `<scratch_dir>/<task_id>.log`.

REPORT FORMAT:
Return only these four headers (plus up to 10 `- ` bullet lines under NOTES if needed):
STATUS: COMPLETED | BLOCKED | FAILED
FILES_CHANGED: <comma-separated paths or NONE>
VERIFICATION: <one sentence stating the command run and its exit result>
NOTES: <one sentence of findings or up to 10 bullets; when BLOCKED or FAILED, include a file:// log URI>
```
<!-- END GENERATED: report-format -->

Scouts omit rules 3 to 5 and always report `FILES_CHANGED: NONE`. Subagent reports must follow the bounded report format:
- Up to 10 compact bullet lines (`- ` or `* `) under `NOTES:` (total report length capped at ≤ 1,600 chars for scouts, ≤ 2,400 for workers).
- When `STATUS` is `BLOCKED` or `FAILED`, a worker's `NOTES:` must include a `file://.../*.log` URI pointing to raw failure output in `<scratch_dir>/<task_id>.log` (`<artifactDirectoryPath>/scratch/` on agy). A scout is read-only and cannot write a log: it names what was denied or missing, and the hook trusts its declared status.
The four-header bounded report keeps subagent output cheap to read back; do not ask subagents for unstructured prose summaries. If a prompt is dispatched without a `REPORT FORMAT` block, the hook appends the tier's block automatically (`*_MITOSIS_APPEND_REPORT_FORMAT=0` disables).

---

## 4. Platform Setup & Configuration

### A. OpenAI Codex CLI (0.134+) Auto-Mounting
```bash
python3 scripts/setup-codex.py
```
This script:
1. Non-destructively backs up `$CODEX_HOME/config.toml` to `config.toml.bak`.
2. Copies `rules/AGENTS.md` to `$CODEX_HOME/AGENTS.md`.
3. Installs `codex-agents/*.toml` role files into `$CODEX_HOME/agents/` (`explorer`, `flash-lite-scout`, `worker`, `flash-worker`).
4. Installs `codex-config/mitosis-scout.config.toml` and `mitosis-worker.config.toml` into `$CODEX_HOME/` for `codex exec --profile <name>`.
5. Writes `[mcp_servers.mitosis]` (this interpreter + absolute path to `scripts/mitosis-mcp-server.py`) into `config.toml`.

### B. Environment Variables & Controls
All options accept the `AGY_MITOSIS_*`, `CLAUDE_MITOSIS_*`, or `CODEX_MITOSIS_*` prefix, with backwards-compatible fallback to legacy `AGY_ARGON_*`:

- **`*_MITOSIS_PIN_SETTINGS=1`**: Opt in to rewriting settings back to the pinned frontier primary model at session start.
- **`*_MITOSIS_PRIMARY_MODEL=<name>`**: Target primary frontier model when pinning (defaults: `Gemini 4 Hydrogen (High)`, `opus`, `gpt-6.3-astra`). Codex: `gpt-6.2-sol` stays supported and is four times cheaper (list price 2 / 0.10 / 10 against 8 / 0.40 / 40 per million tokens), so set `CODEX_MITOSIS_PRIMARY_MODEL=gpt-6.2-sol` or the Codex config `model` to keep it.
- **`AGY_MITOSIS_WORKER_MODEL=<flash|gemini-helium-low|gemini-helium-medium|gemini-helium-high>`**: agy only (read straight from the environment, no `CLAUDE_` / `CODEX_` form). Worker model for `flash-worker` dispatches. Default `flash`. A Gemini Helium id or label (for example `Gemini Helium (Medium)`) makes the hook write that label into the `invoke_subagent` `Model`. The routing tier stays flash and scouts stay `flash_lite`. On agy 1.6.1 an agent definition's `model:` wins over the `Model` that the hook writes, so the stock `flash-worker` (`model: flash`) ignored a Helium label in our headless runs. The plugin therefore also ships `flash-worker-helium`, the same body and tools as `flash-worker` but with no `model:` line. When `AGY_MITOSIS_WORKER_MODEL` selects a Helium level, the hook rewrites a worker's `TypeName` to `flash-worker-helium` and writes the label as `Model`, and the subagent then ran `gemini-helium-medium`. Without the variable, `flash-worker` keeps `model: flash`. In our runs on agy 1.6.1, `flash` resolved to `gemini-4-hydrogen-tiered-high` and `flash_lite` to `gemini-3.5-flash-lite` (seen in subagent transcripts, may vary by account).
- **`AGY_MITOSIS_PRIMARY_ADVICE=0`**: agy only. Silence the one-line note (SessionStart, and once per conversation in PreInvocation) that recommends the High level when the primary is an XHigh / Extra High level or an Orchestrator model, because sequential work gains little from them. It never blocks dispatch.
- **`AGY_ALLOW_NON_MITOSIS_PRIMARY=1`** / **`*_MITOSIS_ALLOW_NON_PRIMARY=1`**: Silence session-start and per-turn non-frontier primary model warnings.
- **`CLAUDE_MITOSIS_PIN_SUBAGENTS=0`**: Stop rewriting `Agent` calls in Claude Code entirely.
- **`CLAUDE_MITOSIS_PIN_BUILTINS`**: Since 2.8.0 the built-in `Explore` agent is pinned by default ("tiered"): plain lookups go to the scout model and effort, research, multi-file work, web lookups and prompts with an analysis cue go to the worker model and effort. `0` turns built-in pinning off; `1` keeps the 2.7 opt-in (Explore always scout, `general-purpose` routed like an untyped call). Explicit models are honoured; `Plan`, `claude`, `fork` and `web-fetch` are untouched. Quality impact of a cheaper model on research has not been measured and no saving is claimed; on one machine from 2026-10-23 to 2026-11-04, unpinned built-ins were about 30% of subagent spend. `Explore` does not get the scout Bash allowlist and its stops do not block or escalate; its read-only limit comes from Claude Code, not this plugin.
- **`CLAUDE_MITOSIS_SCOUT_MODEL` / `CLAUDE_MITOSIS_WORKER_MODEL`**: Claude Code model per tier (defaults `haiku` / `sonnet`; accepts `haiku`, `sonnet`, `opus`, `fable`).
- **`CLAUDE_MITOSIS_PIN_EFFORT=0`**: Stop adding `effort` to pinned Claude Code `Agent` calls.
- **`CLAUDE_MITOSIS_SCOUT_EFFORT` / `CLAUDE_MITOSIS_WORKER_EFFORT`**: Claude Code effort per tier (defaults `low` / `medium`).
- **`*_MITOSIS_AUTO_ALLOW=1`**: Enable workspace scope guard for automated in-workspace permissions (on Codex the guard only denies, because Codex rejects an allow without updatedInput).
- **`*_MITOSIS_MAX_DIRECT_EDITS=<int>`**: Cap direct primary agent file edits per turn (default: 3).
- **`*_MITOSIS_ALLOW_DIRECT_LOGS=1`**: Allow primary agent direct inspection of raw `.log` and transcripts.
- **`*_MITOSIS_FASTPATH_MODE=advise|enforce|off`**: Fast-path budget mode (default `advise`: never blocks, one advice note per kind per turn; `enforce` restores the denials; `off` disables). On agy the budget is per user turn.
- **`*_MITOSIS_ALLOW_DIRECT_FASTPATH=1`**: Same as `*_MITOSIS_FASTPATH_MODE=off`, with no tracking.
- **`*_MITOSIS_CIRCUIT_BREAKER_MODE=advise|enforce|off`**: Circuit breaker mode after 2 failed commands in a row in one turn (default `advise`: one note on agy, never blocks; `enforce` denies until the next turn).
- **`*_MITOSIS_CIRCUIT_BREAKER=0`**: Disable the circuit breaker; wins over the mode.
- **`AGY_MITOSIS_TURN_NUDGE_SECONDS=<int>`**: agy only. Seconds after a user request before the hook adds one reminder to write the deliverable once work has been delegated in that request (default 300; `0` disables; never blocks).
- **`*_MITOSIS_DEBUG=1`**: Enable verbose JSON diagnostic logging to `mitosis_orchestrator_debug.log`.
- **`MITOSIS_CODEX_YOLO=1`**: Run Codex subagents from the MCP server without sandboxing (default: scouts `read-only`, workers `workspace-write`).
