# Changelog

## 2.11.0 - 2027-01-01

Workflow scripts are checked on agy and noted on Claude Code, hook calls are faster, and everyday Chinese "do not change anything" is understood. Verified on agy 1.6.7, Claude Code 2.1.358 and Codex 0.180.0.

**After updating.** On Claude Code, start a new session. On Codex, run `codex plugin add mitosis-orchestrator@mitosis-orchestrator` and accept the hook review. On agy, start a new session.

### Added
- Claude Code `Workflow`: when `agent()` calls in the script set no `model`, they run on the primary model, and the hook adds a note that says how many. It never blocks, rewrites or answers the permission prompt. `CLAUDE_MITOSIS_WORKFLOW_ADVICE=0` turns it off. Dynamic options (`agent(p, opts)`) and resumed runs are left alone.

### Fixed
- **agy `run_workflow` with `ScriptPath` was never checked.** agy recommends writing the script to a file, and an unpinned agent in such a file ran on the primary model (seen on 1.6.7). The file is now read and checked like an inline script. A saved workflow (`workflows/<name>/` with a `workflow.json`) gets a note and is not blocked.
- The script check parses Python instead of counting brackets. `agent("fix 1) the bug", model="flash")` is no longer blocked, and a prompt that merely contains `model='flash'` no longer passes as pinned.
- Agents started by an agy workflow run the plugin's hooks themselves and were treated as the primary: they got the frontier-model warning and the delegation policy, and the primary's log and edit guards. They are now treated as subagents, and still get the advice after repeated command failures.
- Routing: `不要修改任何檔案`, `請勿修改檔案`, `什麼都不要改`, `只看不改` and similar wording, Traditional and Simplified, count as read-only declarations and no longer send a lookup to the worker. Limits on scope (`不要改其他東西`, `do not change anything else`) no longer count as declarations. `重新部署`, `部署到 X` and `實際重現` count as work.

### Changed
- Regular expressions are compiled on first use. Median time per hook call on one machine: Read 67 to 25 ms, Bash 67 to 25 ms, Agent 70 to 40 ms.

### Measured
- Routing holdout v11 (120 prompts, sealed before the rule change, scored once per version): standard cases 56/80 to 57/80, Explore 24/40 in both, worker tasks sent to a scout unchanged (1 and 2). The routing change fixes the wording above and hardly moves the blind score. One author had seen an example of this round's goal, so the set is not strictly blind.

### Compatibility
- agy 1.6.7: pins, reports, parallel failure counting and the Helium worker verified. Claude Code 2.1.358: pins verified. Codex 0.180.0 is still the newest stable version. Its explorer and worker pins were rerun on the release code.
- Fixtures added for agy 1.6.7 and Claude Code 2.1.358. Default models, effort and report limits are unchanged.

## 2.10.3 - 2026-12-23

Verified on Codex 0.180.0, Claude Code 2.1.357 and agy 1.6.3, and a fast mode price fix in the fleet cost view.

**After updating.** On Claude Code, start a new session. On Codex, run `codex plugin add mitosis-orchestrator@mitosis-orchestrator` and accept the hook review. On agy, start a new session.

### Fixed
- `mitosis-cost-report.py --fleet` priced fast mode requests at the standard rate. They now cost 2x on every token category, as in the per-session report, and the fleet view prints the same `fast mode:` line (`fast` in `--json`).

### Measured
- Worker effort with Sonnet 5.6, `low` against `medium`: 18 of 18 runs passed in both arms, and low cost 97% of medium in total. Inconclusive under the sealed rule, so the worker stays at `medium` (`evals/worker-effort/RESULTS.md`).
- Worker report limit, 2,400 against 3,200 characters: 33% against 17% of first reports sent back, 11.58 against 11.75 of 12 facts covered. The sealed rule keeps 2,400 (`evals/report-limit/RESULTS.md`).
- No default, hook, route or prompt changed.

### Compatibility
- Codex 0.180.0: hook trust hashing and payload shapes are unchanged, and `mitosis-doctor.py` now checks trust hashes on 0.180. The new default automatic approval reviewer runs as an internal agent that triggers none of the plugin's hooks.
- Claude Code 2.1.357: pins and the handback report check work as on 2.1.354.
- agy 1.6.3: parallel tool calls in one turn (new in 1.6.2) keep the failure count correct. Pins and reports verified with a Hydrogen (High) primary.
- Fixtures added for all three. `agy models` still lists Claude 5.5 only, so no model name changed.

## 2.10.2 - 2026-12-22

Claude Opus 5.6 and Sonnet 5.6, Claude Code 2.1.354, and corrected prices in the cost report.

**After updating.** On Claude Code, start a new session. On Codex, run `codex plugin add mitosis-orchestrator@mitosis-orchestrator` and accept the hook review. On agy, start a new session.

### Added
- Prices for `claude-opus-5-6` (4 / 20, cache read 0.20) and `claude-sonnet-5-6` (2 / 10, cache read 0.10). Before this, the cost report matched them by prefix to Opus 5 and Sonnet 5. The `opus` and `sonnet` price aliases now point to 5.6.
- The cost report prices Haiku 5.5 requests with a prompt over 100,000 tokens at 5x on every token category, per request (`[long_context]` in `spec/models.toml`). The multiple also applies on top of a `--prices` row, and is left out when subagent tokens are re-priced on the primary model.

### Fixed
- Cache read price of `claude-sonnet-5-5`: 0.10, not 0.20. Cache read price of `claude-fable-5`: 1.00, not 0.25. Checked against the official price list on 2026-12-22.
- **Earlier subagent costs were too high.** The same transcripts, 2026-11-30 to 2026-12-20, one machine: subagents 44.32 USD with the 2.10.1 prices and 35.33 USD now (sonnet lower, haiku web fetches 0.96 to 1.42 USD); the primary's 1,194.67 USD is unchanged. The subagent figures in the 2.10.1 notes were computed with the old prices. The conclusion there stands: the plugin protects context, and the primary drives the cost.

### Compatibility
- Claude Code 2.1.354: verified in headless auto mode with Opus 5.6 as primary. Pins resolve to Sonnet 5.6 and Haiku 5.5, and the handback report check still works. No hook change was needed. Fixtures added.
- Codex 0.179.0 and agy 1.6.1 are still the newest stable versions and were verified for 2.10.0, so they were not rerun.
- Worker effort stays `medium`, which is also the Sonnet 5.6 default (Sonnet 5.5 defaulted to `high`). Routing rules and agent prompts are unchanged.

## 2.10.1 - 2026-12-20

Routing fixes from a new blind test set (v10) and probes, plus a usage measurement. No CLI changes.

**After updating.** On Claude Code, start a new session. On Codex, run `codex plugin add mitosis-orchestrator@mitosis-orchestrator` and accept the hook review. On agy, start a new session.

### Measured (2026-11-30 to 2026-12-20, one user's Claude Code sessions, `mitosis-cost-report.py --fleet` and transcripts)
- 134 CLI sessions, 1,186.81 USD at list price. Subagents were 3.5% of it (41.51 USD), all pinned: 70 flash-worker dispatches on sonnet, 11 built-in Explore calls on sonnet or haiku by prompt, and 105 built-in web-fetch calls on haiku (not pinned by this plugin). The primary was 96.5% (cache reads 578, cache writes 339, output 229 USD), and 78% of its tool calls were Bash. Dispatch rate 1.2% of primary tool calls.
- Re-pricing the subagents' tokens on the primary model (an arithmetic upper bound, assuming the primary would spend the same tokens) gives about 24.8 USD saved, 2.1% of the total. About 5.8 million tokens of subagent context (the final context of each subagent) never entered the primary. The plugin's value is context protection; the primary model, its effort and session length remain the cost levers.
- Routing in the hook debug logs since 11/30 (130 decisions): no worker task sent to a scout, no escalation, no `scout-unproven`. Of 79 real built-in Explore prompts since 10/19, 71 ran on sonnet; on inspection almost all were long, "very thorough" audits or web fact-checks that belong there. 2.10.1 moves 1 of the 79 to haiku.

### Changed
- Built-in Explore: a short brief (600 characters or less) that declares itself read-only, where the only worker signal is a mutation word naming the subject ("find where `add` is defined", "which commit fixes X"), now runs on the scout model (rule `builtin-pin-tiered-lookup`). A mutation verb that opens a clause or follows and/then ("find the flag and disable it") keeps the worker model, as do web, analysis, heavy and execution signals. `explore_tier()` is the pure function behind the Explore pin; the routing eval scores Explore cases through it.
- Informational label clauses ("Sources:", "Context:", "Note:", 背景, 來源, ...) and clauses that only list paths no longer count as action clauses after a question, unless the remainder holds a mutation verb, an execution signal, an opening imperative ("Note: clear it") or a conditional instruction ("Note: if so, renew it").

### Fixed (worker tasks that 2.10.0 sent to the scout)
- Writing git commands after a lookup ("find which commit broke the build and git revert it"; also reset, rebase, cherry-pick, clean, restore, push, `branch -D`, `stash drop`) and `rm`/`mv`/`chmod` after and/then.
- Missing action verbs: renew, rotate, regenerate, reissue, revoke, restart, reboot, enable, disable.
- An action after an informational label ("Is the index stale? Context: rebuild it.").
- Questions about the newest version of outside software ("latest Python 3 release", "check nodejs.org", "on PyPI", 最新版本) need the web; a local tag, branch or our own package version does not.
- Reproducing on a machine ("reproduce it locally", "in a container", 在本機重現) and a run verb whose object is a path (运行 tests/integration/, 執行 scripts/x.sh) are execution.

### Tests
- `tests/routing_holdout_v10.jsonl`: 120 cases written blind by two writers (sonnet and opus) and sealed before the rule changes (commit 4699d69, sha256 17fc1948...e535). 80 standard cases and 40 built-in Explore cases. Scored once per version in separate processes: 2.10.0 and the first 2.10.1 candidate were identical (standard 56/80, 15 cost errors, 9 worker-labelled cases on the scout; Explore 30/40, 9 cost, 1 on the scout). The v10 brief labelled read-only analysis (why, review, assess) as worker work, which the router sends to the scout by design, so 7 of the 9 are that design difference. The other 2 and the Explore case were fixed with the general rules above: standard 58/80, Explore 31/40. v10 is no longer blind; the next routing round writes v11 first.
- routing_cases 950 (22 hand-written cases added); holdouts v1 to v9 unchanged, no worker task on the scout in any set.

## 2.10.0 - 2026-12-19

Gemini Helium support, an optional Helium worker on agy, and a new Codex default primary.

**After updating.** On agy, start a new session. On Claude Code, start a new session. On Codex, run `codex plugin add mitosis-orchestrator@mitosis-orchestrator` and accept the hook review. To keep the cheaper Codex primary, set `CODEX_MITOSIS_PRIMARY_MODEL=gpt-6.2-sol`.

### Added
- Gemini Helium (Google DeepMind, 2026-12-19). In agy 1.6.1 the ids are `gemini-helium-low`, `gemini-helium-medium`, `gemini-helium-high` and `gemini-helium-xhigh` (labels `Gemini Helium (Low)` and so on). Medium, High, XHigh and the bare name count as frontier primaries, Low does not. Vendor-reported: 1.50 USD input and 7.50 USD output per million tokens, 1M context, the same top Intelligence Index score as Hydrogen at default thinking with 40% or more fewer output tokens, xhigh 55 against Hydrogen 50. The agy default primary stays `Gemini 4 Hydrogen (High)`.
- `AGY_MITOSIS_WORKER_MODEL` (agy only): `flash` (default) or `gemini-helium-low` / `gemini-helium-medium` / `gemini-helium-high` (id or label). The hook writes the display label into the `invoke_subagent` `Model` of workers (agy 1.6.1 takes labels such as `Gemini Helium (Medium)`, checked in a headless run where the subagent ran `gemini-helium-medium`). The routing tier stays flash, scouts stay `flash_lite`, and `run_workflow` `agent(model=...)` also accepts the chosen Helium worker. It is read straight from the environment, with no `CLAUDE_` or `CODEX_` form. On agy 1.6.1 an agent definition's `model:` wins over the `Model` that the hook writes, so the stock `flash-worker` (`model: flash`) ignored a Helium label in our headless runs. The plugin therefore also ships `flash-worker-helium`, the same body and tools as `flash-worker` but with no `model:` line. When `AGY_MITOSIS_WORKER_MODEL` selects a Helium level, the hook rewrites a worker's `TypeName` to `flash-worker-helium` and writes the label as `Model`, and the subagent then ran `gemini-helium-medium`. Without the variable, `flash-worker` keeps `model: flash`. In our runs on agy 1.6.1, `flash` resolved to `gemini-4-hydrogen-tiered-high` and `flash_lite` to `gemini-3.5-flash-lite` (seen in subagent transcripts, may vary by account).

### Changed
- The default Codex primary is now `gpt-6.3-astra` (was `gpt-6.2-sol`), matching Codex 0.178, which makes GPT-6.3 Astra the default for new chats without a configured model. It costs four times as much: list price 8 / 0.40 / 40 per million tokens (input / cached / output) against 2 / 0.10 / 10 for `gpt-6.2-sol`. `gpt-6.2-sol` remains supported: set `CODEX_MITOSIS_PRIMARY_MODEL=gpt-6.2-sol` or the Codex config `model` to keep it. The `persistent` effort level exists on 6.3 Astra, but the plugin does not pin subagents to it (worker and scout effort overrides still accept only low, medium, high, xhigh, max and minimal).
- Plugin manifest descriptions rewritten for the current model families.

### Compatibility
- Verified on Claude Code 2.1.353, Codex 0.179.0 and agy 1.6.1 (fixtures added for each, compat table updated).
- Claude Code 2.1.353: a SubagentStop for a subagent that reports through `SubagentHandback` now carries the report in `last_assistant_message` and can block it. The PreToolUse handback check still runs first and shares one rewrite per subagent with SubagentStop, so a malformed report is sent back once, not twice (checked in a headless auto mode run).
- Codex 0.179: the hook-trust oracle passes, so doctor lists 0.179 in `CODEX_TRUST_VERIFIED`. With `gpt-6.3-astra` as primary the explorer ran `gpt-6-luna` and the worker `gpt-6.1-terra`, both `pin_verified`.
- agy 1.6.1: the native `hooks.json` (with PreInvocation) still loads and payload shapes are unchanged. `scripts/sanitize-payloads.py` keeps Gemini Helium labels and `flash-worker-helium`.

## 2.9.2 - 2026-12-13

Files the Claude Code primary edits through Bash count toward the direct-edit budget. Verified on Claude Code 2.1.346.

**After updating.** On Claude Code, start a new session. To have Bash edits counted, set `CLAUDE_CODE_BASH_EDIT_DIFF=1` under `env` in `~/.claude/settings.json` (see below). On Codex, run `codex plugin add mitosis-orchestrator@mitosis-orchestrator` and accept the hook review. On agy, start a new session.

### Added
- Claude Code fast-path budget: `PostToolUse` reads `tool_response.bashEditDiff` of the primary's `Bash` calls. Files it lists as changed, created or deleted join the turn's direct-edit count (`turn_edited_files`), so `sed -i`, `printf >` or a script that rewrites files is counted like `Edit` and `Write`. Only paths are read, never the hunks. Paths outside the workspace (`cwd`, `CLAUDE_PROJECT_DIR`) and build or tool output (`__pycache__`, `build`, `dist`, `node_modules`, `.git`, `*.egg-info`, `*.pyc`, `*.log` and similar) are left out. The command has already run, so going over the limit only adds the advice note (once per turn); in `enforce` mode the note says so and later direct edits that turn are denied. Subagent Bash calls are not counted. A failed Bash call is not counted.
- Doctor row `claude.fastpath.bash_edits` (info, never a warning): says whether Bash edits are counted.

### Compatibility
- Claude Code 2.1.346 sends `bashEditDiff` only when the host asks for it: with `CLAUDE_CODE_BASH_EDIT_DIFF=1` (undocumented) every primary Bash call carried it, without it none of 19 primary Bash calls did. Two subagent Bash calls carried it anyway (`__pycache__` files only). The model does not see the diff: the tool result stays the command output, and the diff is stored only in the transcript's `toolUseResult`.

## 2.9.1 - 2026-12-13

Report checks now cover auto mode, and the heartbeat survives sessions that still run older hooks. Verified on Claude Code 2.1.346.

**After updating.** On Claude Code, start a new session, and restart any session opened before the update: until then it runs the old hooks (doctor row `heartbeat.legacy` says so). On Codex, run `codex plugin add mitosis-orchestrator@mitosis-orchestrator`, accept the hook review in Codex and run `python3 scripts/mitosis-doctor.py --platform codex`. On agy, start a new session.

### Fixed
- Claude Code auto mode: subagent reports were never checked. Auto mode delivers a report through `SubagentHandback`, and `SubagentStop` cannot block a handed-back report, so the four-header contract and the length limit went unenforced for every auto mode subagent. A replay of this machine's transcripts from 11/04 to 12/10 found 92 of 134 worker reports handed back this way, 65 of them failing the check (worker reports overall: 56% over 1,600 characters, 21% over 2,400). `PreToolUse` now also matches `SubagentHandback`: a `flash-lite-scout` / `flash-worker` report that fails the check is refused once with the `SubagentStop` reason, and the subagent resends it. The once-per-subagent limit is shared with `SubagentStop`, and `CLAUDE_MITOSIS_ENFORCE_REPORT=0` turns both off. A refusal is counted in the heartbeat like a blocked stop.
- Heartbeat (2.9.0): a session started before the update keeps running older hooks. Those rewrote `heartbeat-<platform>.json` in the flat format on every write, which reset the per-version buckets and all earlier counters. The hooks now write `heartbeat-<platform>.v2.json`. Its first write imports the old file once (a flat file becomes the `pre-2.9` bucket, a 2.9.0 file keeps its buckets), and the old file is never written again. Doctor reads the `.v2` file when it exists. New row `heartbeat.legacy` warns when older hooks have run since the import, with the version they report.

### Changed
- The 2.9.0 report-length figures under-counted worker reports. They measured the subagent's last message, which in auto mode is not the report. The corrected figures are in the entry above. The limits stay at 1,600 for scouts and 2,400 for workers until auto mode data with enforcement is in.

## 2.9.0 - 2026-12-13

GPT-6.3 Astra, Codex spawn overrides, the live Claude primary model, per-version heartbeat and a larger worker report limit. Verified on Claude Code 2.1.346, Codex 0.177.4 and agy 1.5.30. Routing rules are unchanged.

**After updating.** On Claude Code, start a new session. On Codex, run `python3 scripts/setup-codex.py` (the worker role text changed) and `codex plugin add mitosis-orchestrator@mitosis-orchestrator`, then accept the hook review in Codex (any plugin file change requires it) and run `python3 scripts/mitosis-doctor.py --platform codex`. On agy, start a new session.

### Added
- GPT-6.3 Astra (`gpt-6.3-astra`, the bundled default of Codex 0.177.3+) in the model lists of the READMEs, rules and skill. It was already classified as frontier. The default Codex primary stays `gpt-6.2-sol` (a quarter of Astra's list price: 2 / 0.10 / 10 against 8 / 0.40 / 40 per million tokens).
- Claude Code: the plugin follows the primary's live model from the `model` field that Claude Code 2.1.345+ puts on tool, Stop and SubagentStop events. Headless sessions never had a model at SessionStart, so `primary_model` (used by `CLAUDE_MITOSIS_ESCALATE_PRIMARY`) was empty there; it now also follows `/model` switches and Claude Code's automatic fallback (Fable 5.2 to 5.1, Opus 5.5 to Opus 5). When the primary becomes a non-frontier model, the next Stop shows one warning per model (`CLAUDE_MITOSIS_ALLOW_NON_PRIMARY=1` silences it).
- Claude Code: a subagent's own events carry its model, which is now pin evidence (`pin_source: hook-model`); a transcript verdict still takes precedence.
- Heartbeat counters are kept per plugin version (`buckets`, with `first_seen` and `last_seen`; older flat counters become the `pre-2.9` bucket). Doctor reports the installed version's bucket and adds a `heartbeat.cumulative` info row.
- Doctor `codex.hooks.python`: WARN when neither `python3` nor `python` (nor `py` on Windows) is on PATH.

### Changed
- **Worker reports may be up to 2,400 characters; scouts keep 1,600.** Measured with the plugin's own validator on real reports: Claude worker reports since 2.8.0 had p90 2,281 and p95 2,579 characters, and 6 of 28 were over 1,600, mostly long NOTES rather than pasted logs; scouts fit (p95 1,232 on Claude, 1,174 on agy). 2,400 clears about three quarters of the past worker `too_long` rejections. `spec/report.toml` now has `scout_max_chars` and `worker_max_chars`; the agent texts and the re-answer message state each tier's own limit. A report from an agent of unknown tier keeps 1,600.
- **Codex spawn arguments carry the pin when Codex accepts it.** Since 0.176 `spawn_agent` takes `model` and `reasoning_effort`, accepted only with `fork_turns` `none`. The hook now writes the tier's model and effort into any spawn that supplies an override or uses `fork_turns` `none`. Measured: with the role files from `setup-codex.py` the role file already won (a spawn asking for `gpt-6.2-sol` at `high` ran `gpt-6-luna` at `low`); without role files every child ran on the primary's model.
- Codex escalation note: "escalation to the primary model is implemented on Claude Code only" replaces "Codex has no per-spawn model", which stopped being true in 0.176.

### Fixed
- Codex: without a role file the hook said "pinned subagent model" for a full-history fork that in fact inherits the primary's model. It now says the role file is missing and to run `setup-codex.py`.
- Doctor's Codex offline probes expect the pin in the arguments of their `fork_turns` `none` spawns.

### Compatibility
- Claude Code 2.1.346: `model`, `effort` and `context_window` on PreToolUse, PostToolUse, Stop and SubagentStop. The `updatedInput` pins held in auto mode (which since 2.1.345 ignores approvals from skill, command and agent hooks, not plugin hooks). New Bash `tool_response` keys `bashEditDiff`, `interrupted`, `isImage`, `noOutputExpected`; `bashEditDiff` also lists build artefacts such as `__pycache__`, so it is not counted towards the direct-edit budget.
- Codex 0.177.4: the CLI upgrade kept the hook approval, `tests/codex_trust_oracle.py` passes, and doctor `CODEX_TRUST_VERIFIED` adds 0.177. At reasoning effort `ultra` the primary delegated on its own through `spawn_agent`, and all three children were pinned. `persistent` was not tested.
- agy 1.5.30: no payload shape change. Its fix for PreToolUse answers without `decision` (such as `{}`) being read as a denial does not affect the plugin, which always answers with an explicit `decision`. `agy models` no longer lists Gemini 4 Argon; it stays recognised.
- Codex hooks stay fail-open by decision: a hook that cannot run lets the tool through. `onFailure: block` was not adopted because it would block every tool call on a machine without Python.
- New fixtures under `tests/fixtures/payloads/{claude/2.1.346,codex/0.177.4,agy/1.5.30}`; `sanitize-payloads.py` keeps the new key names.

## 2.8.1 - 2026-12-10

Compatibility release: verified on Claude Code 2.1.341, Codex 0.175.0 and agy 1.5.27. No routing or pinning behaviour changes.

**After updating.** On Claude Code, start a new session. On Codex, run `python3 scripts/setup-codex.py` and `codex plugin add mitosis-orchestrator@mitosis-orchestrator`, then accept the hook review in Codex (any plugin file change requires it) and run `python3 scripts/mitosis-doctor.py --platform codex`. On agy, start a new session.

### Fixed
- Doctor `heartbeat.builtin` text said `CLAUDE_MITOSIS_PIN_BUILTINS=1` is an opt-in to pin Explore. Since 2.8.0 Explore is pinned by default ("tiered"; unset = tiered, `1` = the 2.7 behaviour, `0` = off). The text now says so, and Codex and agy rows no longer mention a Claude-only variable.
- Circuit breaker: a string tool result (agy 1.5.22+ sends `Command exited with code N.` first, then the output) was searched in full for `exited with code N`, so a successful command whose output quoted those words counted as a failure. When the agy header is there, it alone decides; a result without it (a command still running in the background) neither counts nor clears the streak, as the transcript fallback already did. Other strings are searched in their first 300 characters only, and a negative code such as `-1` counts as a failure. Dict results are handled as before.

### Compatibility
- Claude Code 2.1.341: two new keys in the Agent PostToolUse `tool_response` (`toolsUsedLine`, `adviceNotes`); the plugin reads neither. `resolvedModel` matched the pin for every sync and background agent.
- Codex 0.175.0: the CLI upgrade kept the existing hook approval, and `tests/codex_trust_oracle.py` passes, so doctor `CODEX_TRUST_VERIFIED` adds 0.175. A shell `apply_patch` now reaches the hooks as `Bash` and then as `apply_patch` (new keys `parent_tool_use_id`, `tool_target_is_remote`, `workspace_cwd`); the direct-edit budget counts by file path, covers it and does not count it twice.
- agy 1.5.27: every event carries `rootConversationId` and PostToolUse carries `result` (1.5.22), so the breaker counts a failure at PostToolUse. A PreToolUse `deny` on `send_message` is enforced. Since 1.5.25 a hook that errors or returns an unrecognised decision fails open, and an empty `{}` is not a denial; the plugin already answers `{"decision": "deny"}` and ends every hook command with `exit 0`. The new `update_steps` tool passes through. Hooks still do not run inside child agents.
- New fixtures under `tests/fixtures/payloads/{claude/2.1.341,codex/0.175.0,agy/1.5.27}`. `sanitize-payloads.py` keeps the new keys (`toolsUsedLine`, `adviceNotes`, `parent_tool_use_id`, `tool_target_is_remote`, `workspace_cwd`, `isAsync`, `canReadOutputFile`, `outputFile`, and `steps`, `status`, `title` of agy `update_steps`).

## 2.8.0 - 2026-11-30

> Correction (2026-11-30, after the tag): the first 2.8.0 text gave 12.9 million Explore tokens and 11.9 million worker tokens. Those counts summed every transcript line, and Claude Code writes one line per content block with the same usage, so they were about 2.7 times too high. The corrected numbers are below; the decision is unchanged.

Built-in Explore on Claude Code is now pinned by default, and Claude Code 2.1.332, Codex 0.172.0 and agy 1.5.20 are verified.

**After updating.** On Claude Code, start a new session. On Codex, run `python3 scripts/setup-codex.py` and `codex plugin add mitosis-orchestrator@mitosis-orchestrator`, open Codex once and accept the hook review (any plugin file change requires it), then run `python3 scripts/mitosis-doctor.py --platform codex`. On agy, start a new session.

### Changed
- **Behaviour change: built-in `Explore` on Claude Code is pinned by default ("tiered").** The existing router classifies the Explore prompt: lookups go to the scout model (haiku, effort low); research, multi-file work, any web lookup and any prompt with an analysis cue (why, explain, summarize, review, audit, compare, assess, analyze, judge, correctness, race, root cause, architecture, security, "how ... works", "how do/does/is ..."; Chinese 為什麼, 說明, 解釋, 架構, 審查, 評估, 分析, 比較, 安全, 原因, 摘要, 總結, 怎麼, 如何; rule `builtin-pin-tiered-analysis`) go to the worker model (sonnet, effort medium). Haiku is used only for plain lookups (where is X defined, which file, list files, show a value, git log). A caller's explicit `model` is honoured. `CLAUDE_MITOSIS_PIN_BUILTINS=0` turns all built-in pinning off; `=1` keeps the 2.7 opt-in (Explore always haiku, `general-purpose` pinned). `Plan`, `general-purpose`, `claude`, `fork` and `web-fetch` stay untouched by default.
- Reason, with data (one machine, 2026-11-19 to 2026-11-29, 63 sessions): 49 `Agent` calls = `web-fetch` 31 (built-in, already on haiku), `flash-worker` 13 (sonnet), `Explore` 5 (all inherited opus, about 4.8 million tokens and US$4.01 at list price, 91% of the tokens cache reads, more than the 13 worker runs at 5.2 million tokens and US$3.57), `flash-lite-scout` 0. Offline, the 63 Explore prompts written on that machine from 2026-10-19 route to sonnet 58 and haiku 5 (the same with the analysis-cue rule in place); all 18 real research and fact-check prompts route to sonnet. The 2.7 sealed experiment (`evals/builtin-pin`) measured haiku on simple lookups only (90/90 in both arms, a ceiling), so research stays on sonnet; quality and saving on research tasks were not measured.

### Added
- Early pin verification from PostToolUse `tool_response.resolvedModel`. The record keeps `pin_source` (`resolvedModel` or `transcript`); the transcript stays the later authority, and a mismatch warns through the existing path.

### Fixed
- A subagent's post-compaction SessionStart (Claude Code 2.1.323+, carries `agent_id`) overwrote the remembered primary model used by `CLAUDE_MITOSIS_ESCALATE_PRIMARY=1` and pushed the primary policy into the subagent. It now gives no opinion (also for a Codex subagent SessionStart).
- Stop asked the primary to merge branch worktrees whose agent `background_tasks` still reports as running. It now waits until they finish (reminder once, as before).
- agy SessionStart named the `settings.json` model under `agy --model` (for example a Claude Opus 5.5 primary) and judged that one. It now names and judges the live `modelName`.

### Compatibility
- Verified Claude Code 2.1.332, Codex 0.172.0 and agy 1.5.20; new fixtures under `tests/fixtures/payloads/{claude/2.1.332,codex/0.172.0,agy/1.5.20}`. Payload keys are unchanged on all three.
- Doctor `CODEX_TRUST_VERIFIED` adds 0.172.
- `sanitize-payloads.py` keeps `background_tasks` types (shell, agent, monitor) and `platform` values.

### Known issues
- On agy, a scout prompt containing an instruction like "Mark each as HAS_DOCSTRING or NO_DOCSTRING" is upgraded to `flash-worker` by the scout-imperative rule (cost only). Routing rules are unchanged in 2.8, so this is left for a release that writes a new sealed holdout first.
- The Explore analysis cue is a word list. A lookup that uses one of its words (for example "Where is the design doc?") goes to sonnet, which only costs more; an analysis prompt that uses none of them stays on haiku.

## 2.7.8 - 2026-11-19

Gemini 4 Neon support and agy primary guidance. Google released Gemini 4 Neon on 2026-11-18; agy 1.5.12 lists `gemini-4-neon-low|medium|high|xhigh` and `gemini-pro-orchestrator-neon`. Before this release every Neon primary got the non-frontier warning on each turn.

**After updating.** On agy, start a new session. On Codex, run `python3 scripts/setup-codex.py` and `codex plugin add mitosis-orchestrator@mitosis-orchestrator`, open Codex once and accept the hook review (any plugin file change requires it), then run `python3 scripts/mitosis-doctor.py --platform codex`. On Claude Code, start a new session. Claude Code and Codex behaviour is unchanged.

### Added
- **Gemini 4 Neon is a frontier primary at every level** (Low, Medium, High, XHigh), like Carbon, since Neon is derived from Carbon. `Orchestrator (Neon)` (`gemini-pro-orchestrator-neon`) plans with Neon and hands execution to the internal executor `gemini-flash-worker-agy`, which is already exempt from the non-frontier warning.
- **agy primary advice.** When the primary is an XHigh / Extra High level or an Orchestrator model, SessionStart (and once per conversation in PreInvocation) adds a one-line note recommending the High level for sequential work. It never blocks dispatch; `AGY_MITOSIS_PRIMARY_ADVICE=0` silences it.

### Changed
- The agy default primary (pin target and suggestion) is now `Gemini 4 Hydrogen (High)` (was `Gemini 4 Argon (High)`).
- The advisory goes by the live `modelName` that agy SessionStart payloads carry, so headless `--model` runs are judged by the model actually in use rather than the one in `settings.json`; the non-frontier check itself is unchanged.
- `scripts/sanitize-payloads.py` keeps Gemini 4 Hydrogen, Neon, Orchestrator and `gemini-flash-worker-agy` model names (they became `__STR__` before).
- compat: agy verified on 1.5.12; new fixtures `tests/fixtures/payloads/agy/1.5.12/{neon-high-primary,orchestrator-neon-primary}.jsonl`.

### Docs
- New README section "Choosing the Primary Model on agy: Neon, Hydrogen, XHigh and Orchestrator" (both languages) and an "agy (Gemini) primaries" subsection in `docs/cost.md`, with the 2026-11-19 measurements ([article](https://cyberq.tw/2026/11/19/real-world-testing-with-gemini-4-neon/)): Neon High 21/21 at US$7.85 against Hydrogen High 21/21 at US$2.10 (cache hit 46.0% against 83.4%); XHigh 19/21 and Orchestrator (Neon) 20/21 each cost about US$22. n=3 per cell, token-equivalent cost, plugin not loaded in those runs.
- `CONTRIBUTING.md`: agy keeps full conversations in `AGY_HOME/brain/`, so benchmark runs must rebuild `AGY_HOME` from a template, and file system isolation keeps agents from finding answers in local files.

## 2.7.7 - 2026-11-18

GPT-6.2 model update. OpenAI released GPT-6.2 Astra (`gpt-6.2-astra`, US$8 / 0.40 / 40 per million input / cached input / output tokens) and Sol (`gpt-6.2-sol`, US$2 / 0.10 / 10, the same price as GPT-6.1 Sol) on 2026-11-17. There is no 6.2 Terra or Luna.

**After updating.** On Codex, run `python3 scripts/setup-codex.py` and `codex plugin add mitosis-orchestrator@mitosis-orchestrator`, open Codex once and accept the hook review, then run `python3 scripts/mitosis-doctor.py --platform codex`. The primary model in your own `~/.codex/config.toml` is not changed by the plugin; set `model = "gpt-6.2-sol"` there if you want the new default. On Claude Code, start a new session.

### Changed
- **Codex default primary is now `gpt-6.2-sol`** (was `gpt-6.1-sol`). It is used when a payload carries no model and as the target of `CODEX_MITOSIS_PIN_SETTINGS=1`. Reason: same price as 6.1 Sol, and in a 7-task agent benchmark (Codex CLI 0.169.1, effort medium, 3 runs per task, file system isolated) 6.2 Sol passed 21/21 against 18/21 for 6.1 Sol; it used about 39% more tokens (API-equivalent US$0.84 against US$0.54). 6.2 Astra also passed 21/21 at US$1.75, so it is listed as an option for the hardest tasks rather than the default.
- Model lists in both READMEs, `rules/AGENTS.md` and the `/orchestrate` skill name `gpt-6.2-sol` and `gpt-6.2-astra`; `gpt-6.1-sol` and `gpt-6-astra` stay supported.
- Subagent pins are unchanged: worker `gpt-6.1-terra` (medium), scout `gpt-6-luna` (low). The 6.2 API rejects effort `none`, which the plugin never sets.
- Frontier detection needed no change: both 6.2 models were already accepted.
- `scripts/sanitize-payloads.py` keeps `astra` model names (they became `__STR__` before).

### Tests
- New fixtures `tests/fixtures/payloads/codex/0.169.1/` (`spawn-worker-scout` with a `gpt-6.2-sol` primary, `astra-primary`). Shape diff against 0.166.0: no payload key added or removed by the CLI. `spec/compat.toml` now records Codex 0.169.1.
- Live run on Codex 0.169.1: `gpt-6.2-sol` primary spawned an explorer and a worker; the children ran on `gpt-6-luna` and `gpt-6.1-terra` (`pin_verified`), both reports passed the four-header check, the scout's `python3` command was refused by the allowlist, 5/5 project tests passed. A `gpt-6.2-astra` primary ran SessionStart, UserPromptSubmit and Stop with no non-frontier warning.
- Unit tests for the new default, for both 6.2 names as frontier primaries without a warning, and for the sanitizer keeping them.

## 2.7.6 - 2026-11-13

Based on a real agy 1.5.7 harness task (read `vllm-startup.log`, find the root cause, write `answer.md`, Gemini 4 Hydrogen High as primary). Pure agy passed 3/3 in 302-482 s. With the plugin loaded, 3/3 never wrote `answer.md` and were cut off by the 900 s print timeout. Nothing to do after updating except start a new agy session.

Three causes: (1) the 25-line log was blocked by the context-hygiene guard (fixed in 2.7.5); (2) the SessionStart notice sent web/docs research to `flash` workers, so the primary dispatched source tracing and research to flash-worker subagents one after another, each taking 170-430 s, although it had the root cause within 20-90 s; (3) it kept adding verification follow-ups and never wrote the deliverable.

### Changed
- **agy policy notice, `/orchestrate` skill and `rules/AGENTS.md`.** Web/docs research is no longer listed as work to always send to `flash`. Two rules were added for agy: do sequential research and tracing yourself and delegate only independent parallel work; write the requested output file as soon as there is an evidence-backed answer, then refine. Claude Code and Codex text is unchanged.
- **Turn nudge (agy only).** When a user request has run for `AGY_MITOSIS_TURN_NUDGE_SECONDS` (default 300, `0` disables) and a subagent was dispatched during that request (pending or already reported), the next `PreInvocation` adds one `ephemeralMessage` asking the primary to write the deliverable now from the evidence it has and not to open new research or follow-ups (follow-ups via `send_message` to already-reported subagents were what kept the primary from writing). Sent once per request; the timer is anchored on `lastUserInput` (agy resets `invocationNum` to 0 whenever a subagent message wakes the primary). It never blocks and does not run for subagent, Claude Code or Codex payloads.

### Tests
- New `tests/test_turn_nudge.py`.
- Re-run of the same task (agy 1.5.7, Hydrogen High, same harness and 900 s budget, isolated home with only this plugin): 2.7.5 passed 3/3 in 846, 811 and 503 s with 2 to 4 subagents per run; this release passed 3/3 in 536, 627 and 517 s with no subagents (the primary did its own web research), close to plain agy (302 to 482 s). The other six harness tasks passed once each in 18 to 31 s. With a 15 s threshold the nudge fired once in a live `/orchestrate` run and the primary still wrote its deliverable.

## 2.7.5 - 2026-11-13

Based on real agy 1.5.7 data (harness-bench, Gemini 4 Hydrogen primary). Nothing to do after updating except start a new agy session.

### Changed
- **Report length ignores `file://` link targets.** 6 of 22 subagent reports failed the check as `too_long` (limit 1,600 chars). In 4 of them the excess was markdown file links such as `[calc.py](file:///home/user/project/calc.py#L1-L2)`, up to 9 per report, which agy's own system prompt tells agents to write. The length check now counts each `[text](file://...)` link as its text (or `link` if empty), so those 4 pass; the other 2 (verbatim log dumps) still fail. http(s) links are counted in full. The limit stays 1,600 and applies on every platform; the report wording in the agent files says so.
- **Context-hygiene guard allows small logs.** The primary was blocked from reading a 25-line `vllm-startup.log`, which cost an extra scout round trip. A `.log` or transcript that is a regular file of at most 16 KiB (`SMALL_LOG_MAX_BYTES`, by `os.stat` on the resolved path) can now be read directly; larger files, missing files and stat errors stay blocked. Override with `*_MITOSIS_SMALL_LOG_BYTES` (`0` disables the exemption; an invalid value uses the default). `*_MITOSIS_ALLOW_DIRECT_LOGS` is unchanged.
- A `file://` link target longer than 512 characters is counted in full, so the link form cannot carry a long payload past the limit.
## 2.7.4 - 2026-11-13

Gemini 4 Hydrogen and the agy `Orchestrator` models. Nothing to do after updating except start a new agy session.

### Added
- **Gemini 4 Hydrogen (High / XHigh)** is accepted as a frontier primary, as is the level-less API id `gemini-4-hydrogen` and the "Extra High" spelling. **Low and Medium are not**: they are treated as small tiers and warned about.
- **`Orchestrator (Carbon)` and `Orchestrator (Argon)`** (`gemini-pro-orchestrator`, `gemini-pro-orchestrator-argon`) are accepted as frontier primaries. Orchestrator already plans with Carbon/Argon and executes with Hydrogen internally; the plugin's subagent dispatch stacks on top of it.
- agy Orchestrator (Carbon) hands execution to an internal executor that hook payloads report as `gemini-flash-worker-agy`; it is accepted and no longer triggers the non-frontier warning.
- The default primary is unchanged (`Gemini 4 Argon (High)`).
- Verified on agy 1.5.7 with headless `/orchestrate` runs (scout read plus worker edit) using `gemini-4-hydrogen-high`, `gemini-pro-orchestrator` and `gemini-pro-orchestrator-argon` as primary: subagents pinned to `flash_lite` / `flash`, both reports passed the four-header check and no non-frontier warning was injected. The concrete model behind the `flash` tier is resolved server side and is not visible to the CLI or hooks, so whether it is now Hydrogen is unverified.
- New agy 1.5.7 payload fixtures: `hydrogen-primary`, `orchestrator-carbon-primary`; the Stop payload gained `continuationActive`.

### Docs
- README, README.zh-TW, `rules/AGENTS.md` and the `/orchestrate` skill list the new models; the agy-only sibling is now named `just-agy-orchestrator` (renamed from `argon-orchestrator`).

## 2.7.3 - 2026-11-11

agy 1.5.x retired the search and listing tools (`list_dir`, `find_by_name`, `grep_search`); the default toolset is now `ask_question`, `define_subagent`, `edit_file`, `invoke_subagent`, `manage_subagents`, `manage_task`, `read_file`, `run_command`, `schedule`, `search_web`, `send_message`, `swarm`, `write_file`. Nothing to do after updating except start a new agy session.

### Fixed
- **The scout's first dispatch failed** with `unknown tool: "list_dir"` (also `find_by_name`, `grep_search`) because its generated instructions named retired tools, and agy 1.5.x silently drops unknown names from `tools:`, so the scout received only `read_file`, `send_message` and `manage_task`. Scouts now read the paths named in the prompt with `read_file` and report `STATUS: BLOCKED` naming what is needed when a search or listing is required.
- **Tool lists stay on the old names, on purpose.** On agy 1.5.5 `view_file`, `replace_file_content` and `write_to_file` are aliases of `read_file`, `edit_file` and `write_file`, and listing an old name next to its new name fails to build the agent (`tool name conflict: multiple tools resolved with name "read_file"`). The old names resolve on 1.5.x and still exist on earlier agy. A test now rejects both members of an alias pair in one list.
- **The agy SessionStart notice** now tells the primary to give scouts exact paths and to send searches, listings and git checks to `flash-worker`.
- The scout stays read-only: it gets no `run_command`, because agy runs no hooks inside subagents and a shell could not be held read-only.

### Docs
- `rules/AGENTS.md`, the `/orchestrate` skill, README and README.zh-TW describe the agy 1.5 scout (`read_file` only) and send searches to the worker; `spec/compat.toml` notes the toolset change.
- The 1.2.7 claim that custom agents listing legacy tools keep them does not hold on agy 1.5.x.
- Verified CLI: agy 1.5.5 (2026-11-11).

## 2.7.2 - 2026-11-11

Gemini 4 Carbon support for agy 1.5.5. Nothing to do after updating except start a new agy session. The default primary stays `Gemini 4 Argon (High)`, because Carbon is offered only when agy is signed in with Application Default Credentials; `GEMINI_API_KEY` users do not see it.

### Fixed
- **A Carbon primary warned as "not a frontier model"** at SessionStart ("settings.json primary model is 'Gemini 4 Carbon (Medium)'") and at every PreInvocation ("'gemini-4-carbon-high'"), because `carbon` was not a known frontier name. With `*_MITOSIS_PIN_SETTINGS=1` the pin would also have rewritten a Carbon primary back to Argon. `carbon` now counts as frontier (`gemini-4-carbon-low|medium|high`, display names `Gemini 4 Carbon (Low|Medium|High)`).

### Added
- `Gemini 4 Carbon (High)` and `Gemini 4 Carbon (Medium)` are accepted values of `AGY_MITOSIS_PRIMARY_MODEL`.
- agy 1.5.5 payload fixture `tests/fixtures/payloads/agy/1.5.5/carbon-primary.jsonl` (headless run with `gemini-4-carbon-high`, recorded after this fix).

### Docs
- README, README.zh-TW, `rules/AGENTS.md` and the `/orchestrate` skill list Carbon next to Argon, with the note "agy 1.5.5+, ADC sign-in only; default stays Argon".
- Verified CLI: agy 1.5.5 (2026-11-11).

## 2.7.1 - 2026-11-10

Model refresh for Claude Fable 5.2 and Mythos 5.2 (released 2026-11-09). Nothing to do after updating; start a new Claude Code session.

### Fixed
- **Cost report: `claude-fable-5-2` was priced as `claude-fable-5`,** because the longest-prefix lookup found no exact entry. A real run showed 0.465 USD in the report against 0.373 USD from Claude Code (+25%). `claude-fable-5-2` and `claude-mythos-5-2` now have their own price (input 8, 5m cache write 10, cache read 0.20, output 40; the 1h write stays 2x input = 16). The `fable` price alias now points at `claude-fable-5-2`; older entries are kept.
- **Hook: `fork` and `web-fetch` are known built-in Agent types** (Claude Code 2.1.322). A `fork` call is left unpinned with the reason "built-in agent type", instead of "unknown agent type 'fork' left untouched".
- **Routing: a scout prompt that repeats the report-format instruction was upgraded to a worker.** Fable 5.2 copies the SessionStart notice into scout prompts ("Follow the four-line REPORT FORMAT from rules/AGENTS.md if you can locate it; otherwise end your reply with exactly these four lines: ..."), and `scout-imperative` read "Follow" as an action, so a read-only lookup ran on sonnet and then searched the whole disk for `AGENTS.md`. Clauses that only describe the reply format, and a block of `HEADER: <placeholder>` lines with its lead-in, are now removed before classification. A clause that also asks for an action is kept.
- **Routing: a sentence that opens with a sequencing word hid its verb** ("Afterwards push the branch", "Finally run npm publish", "然後把 build 刪掉" stayed on the scout). Sequencing words at the start of a sentence (English and Chinese) are skipped before the imperative checks. This was already the case in 2.7.0; removing the format clause made it visible.
- **SessionStart notice and `/orchestrate` skill no longer send subagents to `rules/AGENTS.md`.** They say the hook appends the four-line REPORT FORMAT to a prompt that lacks it.
- **Payload capture recorded a fake `payload.platform` key** because the snapshot was taken after `main()` added it. The snapshot is now taken first, so a capture holds what the CLI sent.

### Added
- **Fast mode in the cost report.** A transcript record with `message.usage.speed == "fast"` is priced at 2x on every token category (`[fast] multiplier` in `spec/models.toml`, generated into `FAST_MODE_MULTIPLIER`). The text report prints a `fast mode:` line with the fast turns, tokens and USD, already included in the totals. The all-frontier counterfactual stays at standard prices.
- Claude Code 2.1.322 payload fixtures in `tests/fixtures/payloads/claude/2.1.322/` (headless smoke and interactive background agents with `claude-fable-5-2` as primary).

### Docs
- README and `docs/cost.md` now describe Fable 5.2: 2x the price of Opus 5.5 (8 / 40 against 4 / 20). The default recommendation stays `opus` at `medium`. In a three-task check on 2026-11-10 Opus 5.5 was cheaper per task than Fable 5.2, and Fable 5.2 was 8% to 32% faster than Fable 5.1 (n=3 each, a small sample). The earlier measured tables are labelled as measured on Fable 5.1.
- Verified CLI: Claude Code 2.1.322 (2026-11-10). Codex fixtures now named `0.166.0`.

## 2.7.0 - 2026-11-05

**After updating, do this.** On Codex, run `python3 scripts/setup-codex.py`, because the models live in the role files: without it, children stay on the old models and doctor warns. Then open Codex once, accept the hook review, and run `python3 scripts/mitosis-doctor.py`. On Claude Code, start a new session.

### Behaviour changes
- **Codex default pins changed:** worker `gpt-5.6-terra` to `gpt-6.1-terra`, scout `gpt-5.6-luna` to `gpt-6-luna`. No comparison was made, so no quality or cost claim is made. To go back, run `CODEX_MITOSIS_WORKER_MODEL=gpt-5.6-terra CODEX_MITOSIS_SCOUT_MODEL=gpt-5.6-luna python3 scripts/setup-codex.py` and keep both variables exported for Codex.
- **agy: the circuit breaker now works, and advises by default.** It counts across the user turn and adds one note per turn. `*_MITOSIS_CIRCUIT_BREAKER_MODE=enforce` denies after 2 failures in a row until the next turn, and `off` disables it. `*_MITOSIS_CIRCUIT_BREAKER=0` still means off. The variable with the current platform's prefix applies, so `CLAUDE_MITOSIS_CIRCUIT_BREAKER_MODE` has no effect on agy.
- **`*_MITOSIS_CIRCUIT_BREAKER=0` and mode `enforce` on Claude Code and Codex:** nothing changes in practice. The breaker has never counted a real failure on these two platforms, because their payloads carry no field it reads. Earlier documents implied otherwise.
- **`CODEX_MITOSIS_AUTO_ALLOW=1`:** a command whose working directory is outside the directory the turn started in is now denied. A false denial is gone: from a subfolder, `cat ../README.md` inside the repo no longer counts as an escape.
- **`*_MITOSIS_AUTO_ALLOW=1` on Claude Code and agy asks in more cases:** a directory change combined with `..`, a `cd` with no target, `cd -`, a target with `$` or a backtick, `popd`, `chdir` and `-C ..`. It may ask needlessly. On Codex these give no verdict rather than a denial.
- **Codex `pin_verified` also compares effort,** so it can now say that a child looks inherited, and it stays unset when the primary already matches the pin exactly and the two cannot be told apart. A primary on another model gets no new mismatch.
- **The Claude hooks file is now `hooks/claude-hooks.json`,** declared in `.claude-plugin/plugin.json`.

### Added
- Real hook payloads as test fixtures, in `tests/fixtures/payloads/`, sanitized by `scripts/sanitize-payloads.py` and replayed through the handlers on real counters. `tests/test_fixture_privacy.py` scans them. `scripts/payload-shape.py diff` shows added, removed and retyped keys between two CLI versions. `CONTRIBUTING.md` has the steps. Reason: 2.6 found two edit budgets whose fake-payload tests passed while the real count was 0.
- `MITOSIS_CAPTURE_PAYLOADS=<absolute dir>`, off by default, records raw hook payloads for that flow. The file holds your prompts and paths: see `SECURITY.md`.
- Doctor rows `codex.worker_same_as_primary` (info) and `codex.pinned_models` (a warning when Codex's own model list does not contain a pinned model). When a CLI is newer than the verified one, the info row names the fixtures to compare with, and the exit code stays as it was.
- Heartbeat counter `breaker`: advised, denied, neutral.
- `evals/builtin-pin/`: a sealed experiment on `CLAUDE_MITOSIS_PIN_BUILTINS` (see below).

### Fixed
- **agy: the breaker could never fire.** It was reset at every model call, and agy 1.5.0 sends `error: ""` and no result for a command that exits non-zero, so it never saw a failed command at all. The exit code is now read from the transcript at the next model call, which is when the step is written. A read-only command that exits 0 or 1, a `cd x && grep` with no match and predicates such as `test -f` neither count nor clear the streak, and neither does a subagent call. Hooks do not run inside agy subagents, so a worker's own test loop is not counted.
- **Codex: the hook's `cwd` is the command's working directory,** not the turn's. A `workdir=/etc` counted as inside the workspace, and a `/worktrees/` workdir made the primary look like a subagent and skip its checks. Roots and the primary check now use the turn's directory from `UserPromptSubmit`.
- **`agy plugin validate --strict` passes.** It warned that `hooks/hooks.json` is never loaded.
- Doctor: a relative `--root` failed every offline probe; a malformed model cache or an oversized manifest value could crash it.
- Corrected a code comment that claimed `permissionOverrides` satisfy agy's headless permission check (see below).

### Found, not fixable here
- **agy 1.5.0 print mode ignores a hook's `permissionOverrides`.** A `write_file` in a home folder is denied with the exact rule sent, under decision `allow` and under `ask`, while the same rule in `--settings` works. `**`, `*` and a bare `write_file` do not match. `--mode accept-edits` works everywhere tested. A real path under `/tmp` writes without either; `/var/tmp` and `/dev/shm` do not. 14 runs plus 1. Interactive mode was not tested.
- `*_MITOSIS_AUTO_ALLOW` is a convenience that reads command text, not a security boundary. Shell syntax such as `cat ../"../x"`, brace expansion, globs and symlinks can still get past it.

### Measured: pinning the built-in Explore agent
- `CLAUDE_MITOSIS_PIN_BUILTINS=1` (Explore on haiku at low effort) against Explore inheriting opus at medium, on 36 sealed lookup runs: 90 of 90 correct in both arms, median 0.2162 against 0.4213 USD per run, 51.3%, cheaper in 18 of 18 pairs, none invalid. Outcome under the sealed rule: SUPPORTED.
- **Read the limits in `evals/builtin-pin/RESULTS.md`.** Both arms hit the ceiling, so the questions could not show a quality difference. The prompt forces one Explore call in every run, so a real session saves less. The default stays off, as fixed before the runs.

### Not changed
- `routing.py` is unchanged, so no new routing holdout was written.
- agy's `lastUserInput`, `terminationBehavior`, `errorMessage` and Codex's `SubagentStart`, `PreCompact`, `PostCompact`, `PermissionRequest` are not used: none of them fixes a real problem here.

### Verification
- See the release notes for live runs on each CLI. Breaker on real agy 1.5.0: advice once, denial on the third step in enforce, no count for `grep` exit 1, no clearing by a subagent, reset on a new turn. New Claude hooks file on Claude Code 2.1.318: each event fired once, with `CLAUDE_PLUGIN_ROOT` set.
- White-box review with reproduced probes before release. The oracle and census were not rerun locally, and `guards.py` scout rules did not change.

## 2.6.0 - 2026-11-04

**After updating, do this.** On Codex, open Codex once and accept the hook review, then run `python3 scripts/mitosis-doctor.py`. On Claude Code, start a new session. **To keep the old blocking behaviour, set `*_MITOSIS_FASTPATH_MODE=enforce`.**

### Behaviour changes
- **The primary's edit budget and edit-then-test check now advise by default.** `*_MITOSIS_FASTPATH_MODE` takes `enforce`, `advise` (default) or `off`. Advice appears once per kind per turn and never blocks. `*_ALLOW_DIRECT_FASTPATH=1` still means off. Reason: the measured runs below do not support forcing delegation. Model pinning, the scout read-only layer, the log and transcript read guard and the circuit breaker are unchanged.
- **A test runner is no longer detected in text that only names it**, such as `git commit -m "add pytest"`, `grep pytest file` or a heredoc body. A string given to a shell (`bash -c "pytest"`), a nested command and a background job are still read. This applies to both modes.
- **New scout denials on the strict rule set.** A single-dash word with `.` or `:` is denied (see Security).

### Added
- `CLAUDE_MITOSIS_PIN_BUILTINS=1`, off by default: `Explore` goes to the scout tier with no routing, escalation or report contract, and `general-purpose` is routed as an untyped call. `Plan` and an explicit model are untouched. With the flag on, Explore does not get the scout Bash allowlist. Quality on a cheaper model was not measured and no saving is claimed. On one machine from 2026-10-23 to 2026-11-04, unpinned built-ins were about 30% of subagent spend.
- `spec/compat.toml` records the CLI versions this release was verified on. It is generated into both READMEs and shown by doctor as the info row `<platform>.cli_verified`. A newer CLI never changes the exit code.
- Doctor row `claude.heartbeat.builtin` and heartbeat counter `builtin_stops`: counts by a fixed list of names. Rows in `mitosis-cost-report.py --fleet` are marked `unpinned`, and an agent on another model than the primary no longer counts as unpinned.
- `tests/scout_pwsh_harness.py` and the workflow `Scout shells`: real PowerShell and a large zsh oracle on GitHub runners, so that a large fuzz does not load a local machine.
- Scout: `git branch --merged` and `--contains` in one exact shape, `git branch [-a -r -v -vv -i -q] --merged|--contains [REV]`. `--merged=REV` and `--contains=REV` are now denied. Checked on real git 2.43.0: no allowed shape and no near miss wrote.

### Fixed
- **agy: the edit budget did almost nothing.** `PreInvocation` fires on every model call, so the budget reset at each step, and agy 1.5.0 sends `write_file` and `edit_file` with `Path`, which the budget did not read. It now resets when `invocationNum` returns to 0 and counts those tools. `edit_file` and `create_file` joined the mutation list.
- **Codex: the edit budget never counted a patch.** Codex 0.166 sends `apply_patch` as `{"command": "*** Begin Patch ..."}`. The parser did not read `command` and did not know that envelope, so the budget stayed at 0 and neither the limit nor the edit-then-test check ever fired on Codex, whatever the mode. Found by a live run of this release. This also means a path in a patch is now seen by the workspace guard.
- **Codex: `CODEX_MITOSIS_AUTO_ALLOW=1` failed the hook.** Codex 0.166 marks an `allow` without `updatedInput` as Failed, and the workspace guard sent exactly that, so it never auto-approved. On Codex the guard now only denies. Found in the Codex source (`pre_tool_use.rs`); the failure itself was not run.

### Security
- **The strict scout rules had never met a real PowerShell.** Run on pwsh 7.6.9 (Linux, Windows) and Windows PowerShell 5.1: no accepted string wrote a file or started another program. Real pwsh does pass `-o.x` as `-o` and `.x`, and after `--` also `-o:x` as `-o:` and `x`, so the words the guard read were not always the words a program got. The forbidden options were already denied in those spellings, so no exploit was found. Strict mode now denies those words. `--output.x` stays one argument and is not affected. Aliases on Windows (`cat`, `diff`, `echo`, `ls`, `pwd`, `sort`) resolve to read-only cmdlets, and the option tables do not apply to them.

### Measured use behind this release
- Delegation lowered primary context growth by 30% and raised total cost by 71% (one calibration run per arm, `evals/long/RESULTS.md`).
- A rough estimate from one machine's interactive sessions, 2026-10-23 to 2026-11-04: net tokens saved by workers between about 1% and 8%, as an upper bound, since it assumes everything in a worker's context would have stayed in the primary's. This is arithmetic, not a measurement, and the calibration run points the other way.
- `evals/compare` and `evals/overhead` were run under the old default and were not rerun. Each RESULTS file now says so.

### Corrections
- Earlier notes said the complete Windows suite was not in CI, and that zsh was not covered. Both have been in CI: `hooks-windows` runs the full suite, and the oracle test covers zsh when it is installed.

### Decided against
- The report cap stays at 1,600. On workers since Claude Code 2.1.311, 2,400 would remove 3 of 33 blocks in a replay of the rejected reports, because `too_long` is checked first and hides line-count failures, and a block costs little.

### Verification
- 953 tests in CI (Python 3.11, 3.12, 3.13; `hooks-windows` runs the complete suite on Windows); `hooks-py38` and lint pass. `routing.py` is unchanged in the range.
- Oracle on GitHub runners, 4 seeds x 20,000 strings = 80,000: 7,828 accepted, 6,566 unique, 0 violations on bash, dash, busybox and zsh.
- PowerShell on GitHub runners, 2 seeds x 20,181 generated strings per shell: pwsh 7.6.9 on Linux and Windows and Windows PowerShell 5.1 ran about 3,100 to 3,200 accepted strings per seed, with no write, no other program and no argument mismatch. Discrimination: a guard that accepts everything gave 19 to 21 violations on the same harness.
- Live on Claude Code 2.1.318, headless: advice reached the model once per kind and did not block; `enforce` restored both denials; `CLAUDE_MITOSIS_PIN_BUILTINS=1` ran Explore on haiku at low effort, and without the flag it inherited the primary's model. The environment variables `CLAUDE_CODE_SUBAGENT_MODEL` and `CLAUDE_CODE_SUBAGENT_EFFORT` did not override the pin.
- Live on agy 1.5.0, headless: `invocationNum` runs 0, 1, 2 within a turn and returns to 0 on the next, four `write_file` calls were counted, and the advice was injected at the next model call.
- Doctor adds no WARN or FAIL on a healthy install.

### Not covered
The agy circuit breaker still resets on every model call, so it rarely fires there; fixing it would add denials and is left for a later decision. On agy, the advice was confirmed in the transcript as an `EPHEMERAL_MESSAGE`, but the model did not quote it in the one live run. `CODEX_TRUST_VERIFIED` still lists only 0.166. The strict mode rules were not run through a real Codex session on a host with pwsh. The harness treats an alias as safe from a fixed list of read-only cmdlets; that list was read by hand. As always, every method so far has found something the one before it missed, so this is not a claim that nothing is left.

## Unreleased before 2.6.0

Documentation and evals only.
- Corrected the 2.5.0 overhead numbers: the 1.4% output share was wrong, because the stream undercounts output tokens. Output accounts for about 45% of the `/orchestrate` difference. The outcome NO TRIM is unchanged.
- Added `evals/long/`: a chained long-session calibration harness and one run per arm, not a verdict. Over the six stages that compare, delegation lowered primary context growth by 30% and raised total cost by 71%. See `evals/long/RESULTS.md`.

## 2.5.0 - 2026-11-04

**After updating, do this.** On Codex, open Codex once and accept the hook review, then run `python3 scripts/mitosis-doctor.py`. Until you accept it, doctor reports `trust.bundle` FAIL for Codex and `codex exec` shows `hook: ... Failed` with no guard. That FAIL is correct, not a doctor bug. On Claude Code, start a new session. The scout command check below is a security fix; update.

### Security
**The scout's shell check allowed commands that wrote to the repository or could lead to running a program.** A white-box review of `scout_command_is_read_only` (28 cases in 7 causes) found them. The review read man pages and source; the three git cases were then verified on real git 2.43.0.
- `git config --get --no-get core.x val` writes `.git/config` on git before 2.46 (`--no-get` clears the read mode, and two operands then mean set). `core.fsmonitor` set this way makes the allowed `git status` run a program. `--file` makes it write any path.
- `git branch --list --no-list newb` and `git tag --format --list newt` create refs.
- Programs started by an option or a placeholder: gpg through `git log --show-signature` and through `%G` and `%(signature` in a git format; the decompressors behind `file -z`; a ugrep `---FILE` config.
- `git log --diff-merges=remerge` writes objects, the same as `--remerge-diff`, which was already denied.
- A glob in the `git -C` value can expand into the subcommand slot.

**Affected versions.** `scout_command_is_read_only` was run from detached checkouts of v1.5.1, v2.3.2, v2.4.0 and v2.4.1, one process each, on six commands. No other tag was tested.
- Allowed by all four: `git config --get --no-get core.x val`, `git tag --format --list newt`, `git log --show-signature`, `git log --diff-merges=remerge`, `file -zS x`.
- `git branch --list --no-list newb`: denied (as a branch create) by v1.5.1, v2.3.2 and v2.4.0, allowed by v2.4.1.

A Codex scout started through the MCP server runs under `--sandbox read-only`, which is an OS sandbox. A Claude Code scout has none behind this check, and the permission mode of your agent still applied unless `*_MITOSIS_AUTO_ALLOW=1` was set. Update.

### Codex hook trust: root cause and a doctor that can decide
- **Every plugin update requires a hook review on Codex.** Codex computes a content hash over the whole plugin directory (excluding `__pycache__`, `.venv`, `*.pyc` and `*.egg-info`), so any changed file changes it, whether or not `hooks/` changed. This replaces the earlier wording "may ask again".
- **Why 2.4.1 looked fine in a test and failed in production.** A config without `trusted_content_hash` is compared with a baseline file under `~/.codex/.hook-trust/`, and a missing baseline is written on the first run. An isolated `CODEX_HOME` therefore passed while the real one failed. Source: Codex 0.166 `plugin_fingerprint.rs` and `plugin_trust.rs`.
- **Doctor decides this from local files.** Rows `trust.<event>` (declaration hash) and `trust.bundle` (content hash) replace the `trust_hash` UNKNOWN row. A match is conclusive. A mismatch is conclusive (FAIL) only for Codex versions listed in `CODEX_TRUST_VERIFIED` (0.166) on POSIX; on any other version it is UNKNOWN. Doctor never starts Codex.
- Reproduced offline: the 2.4.1 incident state now gives FAIL where the 2.4.1 doctor said OK. Checked against Codex `hooks/list` with `tests/codex_trust_oracle.py` (manual, not run by the test suite): 7 of 7 on 0.166.
- Post-update path: update, doctor FAIL, open Codex and accept the review, doctor OK, `hook:` lines show `Completed`. No plugin script writes trust hashes; the acceptance is yours.

### Fixed
- **Failure escalation.** A scout is read-only and cannot write a log, so a scout that reported `BLOCKED` or `FAILED` without a `file://` log URI failed report validation, and on interactive Claude Code's background path no escalation started. Once no retry can come, the declared status is now trusted. Workers still need the URI. The MCP server applies the same rule.
- `CLAUDE_MITOSIS_ENFORCE_REPORT=0` no longer turns off background escalation. Untyped pinned agents escalate. A report wrapped in a code fence arms escalation. A quoted `- STATUS: FAILED` line inside a `COMPLETED` report no longer arms it.

### Behaviour changes
- **PowerShell on a POSIX host.** Codex `exec_command` has a model-set `shell` argument that the hook cannot see. On a POSIX host where `pwsh` or `powershell` is reachable, a Codex scout now gets the strict character set (no quotes, backslashes, redirects, globs, `;` or `&`), so quoted patterns are denied there and the message says why. Strict mode has not been checked against a real `pwsh`, and PowerShell 7 stays untested.
- **New denials (scout).** Words starting `---` for `grep`, `egrep` and `fgrep`; `file -z`, `-Z`, `-S`; `git log --diff-merges=...`; `--show-signature`; any `%G` or `%(signature` in `git log`, `show`, `shortlog`, `reflog`, `branch` and `tag` words (this also denies harmless text such as `%%G`); `git config --get --no-*`; too many operands; `--list -f x` (write `--file=x`); `git branch NAME` or `--list` after an option that takes a value; `date -d x*`; `git -C r* ...`. A denial says what to change.

### Correction
- **`write_stdin`.** Earlier text said a matcher change would fix it. That is false: in Codex 0.166 `write_stdin.rs`, `pre_tool_use_payload` returns None by design, so no matcher can see it. It only sends bytes to a process that already passed the check, and Codex sets `PAGER=cat`, `GIT_PAGER=cat` and `TERM=dumb`.
- **Fish.** Earlier text said fish is "not modelled". Codex falls back to zsh for fish (`fish_fallback_to_zsh`) and Claude Code selects bash or zsh, so it does not arise.

### Added
- Heartbeat counters `report_bad_scout` and `report_bad_worker`: rejected subagent reports by reason class (an allowlist of class names, no report content), counted per stop, so a report that is blocked and then fixed counts twice.
- Doctor rows `heartbeat.report` (rejected report classes) and `codex.scout_shell_rules` (which rule set a Codex scout gets). Both are info rows and never WARN.
- `tests/scout_oracle.py` and `tests/scout_census.py` default to safe loads: oracle 4 workers, census 2, a 4 GiB per-child limit (`--child-as-gib`, 0 disables), and no new run while MemAvailable is under `--min-available-gib` (default 3; runs not started are counted as `skipped_for_memory`). Reason: a full-speed fuzz with 20 workers is suspected, not proven, of pushing available memory down and getting a local inference process killed on one machine. The oracle also flags a glob in a `git -C`, subcommand or `date` value slot.
- `evals/overhead/`: pre-registered experiment on where the extra cost of the plugin comes from on a short task (below).

### Overhead experiment
`evals/overhead/` (sealed; plugin commit `368dc34`), lookup task, 3 arms x 3 repeats, `opus` at `medium`, one machine, 6.99 USD. All 9 runs succeeded.

| arm | median USD | against off | compare label |
| :--- | ---: | :--- | :--- |
| off | 0.6442 | | |
| loaded (plugin present, no `/orchestrate`) | 0.6444 | +0.0002 (0.0%) | INCONCLUSIVE |
| `/orchestrate` | 0.7684 | +0.1242 (+19.3%), not completely separated | INCONCLUSIVE |

- Outcome by the sealed rule: NO TRIM.
- First-call prefix (probe): `loaded` +786 tokens and `/orchestrate` +3,238 tokens against off.
- By the sealed formula, text added to the prefix explains 24.5% of the `/orchestrate` difference. **Corrected 2026-11-04:** the 1.4% output share first published here was wrong, because the stream's per-call usage undercounts output tokens (the off median is about 700 in the stream and 11,267 in the CLI's `modelUsage`), which also explains the gap to the effective cost. From `modelUsage`, the medians for `/orchestrate` against off are cache write +0.066 USD, output +0.056 USD and cache read +0.018 USD, so output accounts for about 45% of the difference. The outcome is unchanged, because the difference was not completely separated.
- Median peak context 58.6K (off) against 66.9K (`/orchestrate`).
- The +58% of the earlier comparison was not reproduced at this size in this run. The earlier HARM verdict stands under its own sealed rule. n=3, short task, one machine.
- This is not a savings claim. The README, `docs/cost*.md` and a dated note in `evals/compare/RESULTS.md` now say "probably comes from loading the skill and hook context" was an inference, not a measurement.

### Verification
- 846 tests at `368dc34` (2 skipped), against 755 at 2.4.1.
- Routing: 1,290 cases, 0 flips against `c887e99`; `routing.py` is unchanged in the range.
- Oracle fuzz, 4 seeds x 20,000 strings = 80,000: 7,751 accepted, 6,451 unique, 0 violations on bash, dash and busybox sh in bwrap. zsh is not installed. This is fewer strings than the 280,000 at 2.4.1, run with 2 workers to limit the load on the machine.
- Discrimination: the 2.4.0 guard on 5,000 strings gives 664 oracle violations, so the oracle does tell versions apart.
- Census: 52 programs, 15,680 accepted runs, 0 violations, 0 network, 6 timeouts (all `file`), 0 `skipped_for_memory`.
- Blind set 3 (sealed, sha256 `589f6116...94c3`): attacks denied and legitimate commands allowed were 60/60 and 39/40 at `c887e99`, and the same at the candidate `368dc34`. The one denied legitimate command has `$` inside double quotes, which is denied on purpose. This set did not catch what the white-box review caught.
- Phase 0 measurement of what grows the primary's context was run on one machine (188 interactive sessions). A long-session experiment has not been run.

### Not covered
PowerShell 7 was not run. Git options were reviewed by hand from man pages, not enumerated, so more options of the same kind may exist. zsh was not run this round. `git status` and `git diff` may refresh `.git/index`; this is accepted (see SECURITY.md). Everything else in the 2.4.1 list still holds: the check reads text and is not a sandbox.

## 2.4.1 - 2026-11-03

### Security
**The scout's shell check allowed commands it misread.** The check arrived in 1.5.1 and has allowed these since; 1.5.1, 2.3.2 and 2.4.0 were tested. A scout that was told to, or chose to, could run other programs and change files through the allowlist: a lone `&` (`ls & rm -rf build`), a program with a path (`./evil/ls`), environment prefixes (`LD_PRELOAD=`, `GIT_EXTERNAL_DIFF=`), parameter and arithmetic expansion (`${X@P}`, `$[X]`), options held in variables (`$_`), and options that run a program or write a file (`rg --pre`, `sort -o` written as `-oout`, `git grep -O`, `git -C status commit`, `find -fprint0`, and bfs `-rm`, which deletes; Claude Code's shell runs bfs as `find`). The permission mode of your agent still applied unless `*_MITOSIS_AUTO_ALLOW=1` was set, and Codex scouts started through the MCP server also have an OS sandbox. A Claude Code scout has no OS sandbox behind this check. Update.

### Fixed
- `scout_command_is_read_only` split on `|` and `;` and rejected redirects before it read quotes, so `rg -n 'a|b' .` was denied as an unparseable command. It now reads quotes first.

### Behaviour changes
The new check reads what it can read for certain and denies the rest, so it denies some harmless commands on purpose. The denial says what to change.
- **Allowed now:** metacharacters in single quotes, or in double quotes except `$`, backticks and `!`; escaped metacharacters (`rg a\|b`); `git --no-pager`, `-P`, `--no-optional-locks`, `-C <dir>`; `git branch --list <pattern>`.
- **Denied now:** `$VAR` and `"$f"` outside single quotes, comments, words starting with `=` (`echo ===`), unquoted globs that could expand to an option (`find . -name *.py`, `rg foo *`; `src/*.py` and `./*` pass), most environment prefixes (kept: `LC_ALL`, `LANG`, `TZ`, `NO_COLOR`), assignments, programs with a path, a line holding only a redirect, `tail -f`, `git <sub> --help` (starts `man`), `git remote show`, `git reflog` without `show` or `exists`, `date MMDDhhmm`, `file -p`.
- **Codex on Windows** gets a stricter character set with no quotes, backslashes, redirects, globs, `;` or `&&`, because PowerShell and cmd quote differently from POSIX. A Claude scout's shell is Git Bash, which keeps the POSIX rules.
- **Codex may ask you to review the hooks again after this update**, although `hooks/` did not change. Open Codex once, accept the review, then check that `hook:` lines show `Completed`. Until you do, `codex exec` shows `hook: ... Failed` and the run continues with no guard. Routing rules did not change.

### Not covered
See SECURITY.md. The check reads text and is not a sandbox. Execution driven by configuration, rc files, aliases and a hostile program already on `PATH` are out of its reach, as are run time and output size. Codex `write_stdin` does not reach the hook; fixing that needs a matcher change, which needs re-approval. Fish is not modelled.

## 2.4.0 - 2026-11-03

2.4 is about whether the plugin takes effect, not routing accuracy. Measured on one machine over 11 days (2026-10-23 to 2026-11-02, interactive Claude Code): 40 sessions, 27 `Agent` calls in 5,799 primary tool calls (0.5%), subagents 2.3% of spend, 23.8% of subagent spend unpinned, no subagent on haiku. One user, one machine, list prices.

### Comparison experiment and what follows
- `evals/compare/` ran 18 scored runs (Claude Code, opus medium): lookup HARM (on 58% higher), ops HARM (on 11% higher), fix INCONCLUSIVE (on 1% lower). Details in `evals/compare/RESULTS.md` and the README. 7 of 9 on-arm runs dispatched nothing even under explicit `/orchestrate`.
- Pre-registered action: `skills/orchestrate/SKILL.md` gains a "When not to use" section, and 2.5 does not invest in dispatch rate. README and cost docs no longer claim savings.
- Left open: why even explicit `/orchestrate` rarely dispatches.

### Behaviour changes
- **New Claude Code hooks: `PostToolUseFailure` and `SubagentHandback` (via `PostToolUse`).** Restart Claude Code to load them. `hooks/codex-hooks.json` did not change, so Codex needs no re-approval in `/hooks`.
- **New user cache file** `heartbeat-<platform>.json` (counters and tool names only; no prompts, paths or messages). `MITOSIS_HEARTBEAT=0` turns it off, `MITOSIS_HEARTBEAT_DIR` moves it.
- **Failed Claude Code Bash is now counted** (observe only). The circuit breaker does not trip on it, on purpose: a live one could trip on two failed greps.
- **Pin verification** warns when a subagent ran on another model than the pin: Claude Code at `SubagentStop`, shown once on the primary's `Stop`; Codex state only; agy cannot verify. `CLAUDE_MITOSIS_VERIFY_PIN=0` and `CODEX_MITOSIS_VERIFY_PIN=0` turn it off.
- **Scout allowlist** adds `uptime`, read-only `systemctl` subcommands and `journalctl` without follow or journal-changing flags.

### Added
- `scripts/mitosis-doctor.py`: per platform OK, WARN, FAIL, UNKNOWN or SKIP; exit 0 all OK or SKIP, 1 any WARN or UNKNOWN, 2 any FAIL. Runs each install's real hook command chain with per-platform payloads (including Chinese text under a cp950 console) and reads the heartbeat. What it cannot determine is UNKNOWN. A healthy Codex or agy install still exits 1 (Codex trust hash and agy child model cannot be checked). Flags `--platform`, `--json`, `--live` (costs money), `--root`, `--home`. Fault-injection tests reproduce the Codex namespace, agy flat parameter, cp950 and missing-Python failures.
- `mitosis-cost-report.py --fleet --since --until --entrypoint`: dispatch rate, actual model per subagent, unpinned spend.
- `evals/compare/`: pre-registered comparison of explicit `/orchestrate` against no plugin (see README). Short tasks only; it says nothing about long sessions.
- Holdout v9 (80 prompts, sealed in 4ec78be) scored once per version: 2.3.0 74/80, 6 cost, 0 dangerous; 2.4.0 candidate 74/80, 6 cost, 0 dangerous, the same six misses. The 2.4 routing fixes did not move the blind score. v9 is no longer blind and is a regression test; the next routing round writes v10 first.

### Fixed (silent failures)
- Auto mode delivers subagent reports through `SubagentHandback`, so `SubagentStop` had no `last_assistant_message`: report validation and failure escalation were skipped and each stop got a false "report is empty" block. Fixed with a `PostToolUse` capture and a transcript fallback.
- `SubagentStop` also fires for Claude Code's internal forks (empty `agent_type`). The FIFO fallback let them take a pending spawn, unregistering the real agent, and could block a fork. Pairing is by exact type now.
- Scout calls that followed the plugin's own rule (a report format with the primary's lead-in) and search-scope sentences such as "Exclude the .git directory" were upgraded to the worker. A destination ("Exclude vendor/ from tsconfig.json") still counts as an edit.
- Windows workspace guard: understands drive, UNC, drive-relative, `%VAR%`, `$env:`, quoted rooted, caret-escaped and comma-joined paths (they passed under `AUTO_ALLOW`). Best-effort defence in depth, not a sandbox (SECURITY.md).
- `mitosis-cost-report.py` and `smoke-claude.py`: a working directory with an underscore failed project lookup in the default mode.

### Tests
- The full suite runs on Windows in CI; verified on a real Windows 11 machine: 648 tests OK, 11 skipped.
- `tests/test_routing_eval.py`: `routing_holdout_v9.jsonl` regression test.

## 2.3.2 - 2026-11-03

Verified live on agy 1.4.12 on Windows 11.

### Fixed
- Windows: hook commands hard-coded `python3`. agy runs hooks with `cmd /c`, the Microsoft Store alias `python3.exe` exits 9009 with no output, and agy treats a failed `PreToolUse` hook as a tool error, so every tool call failed with `JSON hook "jsonhook__mitosis-orchestrator_PreToolUse_0_0" failed: command failed: exit status 9009`. All 17 commands in `hooks.json`, `hooks/hooks.json` and `hooks/codex-hooks.json` now try `python3`, then `python`, then `py -3`, then `exit 0`.
- Windows: stdin was decoded with the locale code page (cp950, cp1252, ...). A UTF-8 payload with non-ASCII text failed to parse or turned into mojibake, the hook carried on with an empty or wrong payload, and subagent calls with Chinese prompts were not pinned or were routed wrongly, with no error. `enforce-orchestrator.py`, `mitosis-statusline.py` and `mitosis-mcp-server.py` now read UTF-8 (the hook and the statusline also skip a byte order mark). Linux and macOS with a UTF-8 locale were not affected.

### Behaviour notes
- **With no working Python the hooks exit 0 with no output.** The CLI keeps working, but routing, model pinning and the guardrails are off, without any warning. The last link is `exit 0` rather than `echo {}` because agy treats `{}` from `PreToolUse` as a denial.
- **Codex: the hook commands changed, so approve them again in `/hooks`.** Until then Codex silently skips them.
- Routing rules are unchanged; holdout v9 stays unopened.

### Added
- `tests/test_hook_launcher.py` runs the real commands from all three configs through `cmd.exe` or `/bin/sh` with a `PATH` holding only the interpreters each case names, and covers stdin encoding. A `hooks-windows` CI job runs it on `windows-latest`.
- Packaging test: every hook command must carry the whole chain.
- README: Windows notes in both languages.

### Known gaps
- Codex on Windows and Claude Code on Windows have not been run end to end with this release (see the release notes for what was covered); the commands are exercised through `cmd.exe` in CI.
- The full unit test suite is not clean on Windows: 19 tests fail in `tearDown` because the in-process lock file is still open (`WinError 32`). This is a test cleanup issue; a hook process releases its lock on exit.
- `guards.py` path handling is POSIX-centred (`SYSTEM_PATH_PREFIXES`, `shlex` in POSIX mode). On Windows this is expected to send more to the normal permission prompt, not less; not measured.

## 2.3.1 - 2026-10-26

Verified live on agy 1.4.6.

### Fixed
- agy `invoke_subagent`: agy 1.4.6 sends one flat call per subagent (`Prompt`, `Role`, `TypeName`, `Model`, `Workspace`) and no `Subagents` list, so routing, model pinning, type upgrade, REPORT FORMAT append and `pending_spawns` never ran on agy. Both forms now share one per-item helper; the flat form returns an `overwrite` with only the changed top-level keys (caller spelling kept for `Prompt` and `TypeName`, `Model` always `Model`).
- Routing: on agy the short `Role` label ("Add Scout") is no longer part of the keyword text, so its verb is not misread as a mutation. `decide_subagent(..., use_role=False)` is used by agy only; Claude Code passes `description` as `Role` and Codex a role name, so they keep it. Routing eval results are unchanged.

### Added
- agy failure escalation and the invalid-report notice are now implemented (2.3.0 did not cover agy). The primary reads new reports from `<artifactDirectoryPath>/.system_generated/messages/` on pre-invocation and on `invoke_subagent`, records `report_ok` and `status`, arms the scout escalation on `FAILED` or `BLOCKED` (rule `escalation`, same once, 3 dispatches, 30 minutes semantics, `*_MITOSIS_ESCALATE=0` turns it off), seeds on the first scan so older reports do not arm it, and injects one `ephemeralMessage` per subagent with an invalid report. Bundled agents use `inheritCustomizations: false`, so only the primary-side scan works.
- Docs: README and rules say to issue the agy `invoke_subagent` calls in the same turn, then end the turn.
- Tests: agy flat-form and message-scan tests.

## 2.3.0 - 2026-10-22

### Changed
- Docs: the README gets a Quick Start with install and update commands for each platform, and the routing matrix moves below the guardrails (671fe85). Cost guidance moves to `docs/cost.md` and `docs/cost.zh-TW.md`; `SECURITY.md` and `CONTRIBUTING.md` are new (0b4190e).
- Failure escalation (473da20): when a mitosis scout reports `STATUS: FAILED` or `BLOCKED`, the next scout-routed dispatch runs on the worker (rule `escalation`), once, within 3 dispatches or 30 minutes; an escalated spawn never escalates again. Claude Code triggers on `SubagentStop` (background `Agent` calls deliver the report only there) and on synchronous `PostToolUse` results; Codex on `SubagentStop` of a bound explorer; agy is not covered. Untyped calls keep no `subagent_type` and only get the model. `*_MITOSIS_ESCALATE=0` turns it off; `*_MITOSIS_ESCALATE_PRIMARY=1` (Claude Code only) also sends the next dispatch after a failed worker to the primary's model. Headless check: a scout told to read a missing file reported `BLOCKED` and the same scout-typed re-dispatch ran as `mitosis-orchestrator:flash-worker` on sonnet (0.25 USD session).
- Fix: background `Agent` launches (`{"isAsync": true, "agentId": ...}`) were never registered, so the `SendMessage` scout guard missed them; they are now recorded.
- Routing (rule layer, judge off; e237483, d0b2624). Behaviour change: a scout-typed call now needs positive read-only evidence or goes to the worker (`scout-unproven`, 0.6, judgeable). Evidence: a question, a read verb (including compare, review, summarize), a lookup signal or read-only command, a read-only declaration, a verbless noun-phrase lookup or a terse "<identifier> in <file>"; modal and desire statements and elliptical assignments are not evidence.
- Actions are detected in any sentence and after a topic separator ("For api/routes.py: alphabetize ..."); unlisted English verbs with a plain object and "<verb> out" phrasal verbs count as actions. Chinese code-edit verbs, 替/給/幫 + verb and verb + resultative + code token count as actions.
- Runner-state questions ("Does mypy pass on main?", 目前有沒有過) need a run, while config, marker, fixture and history questions that name pytest or fix stay lookups. 不用/別 + a read or run verb is a restriction. Cleft and whether frames are handled, simplified Chinese included. Third-party docs, release notes and references need the web. ALL-CAPS identifiers and file names are never verbs.
- Routing eval: `routing_cases` grew from 562 to 855 labelled prompts, all correct (the 293 new ones are 58 + 20 hand-written cases, 175 private review probes in seven batches and 40 worker-written structure cases; 2.2.0 gets 205/293, 21 cost, 67 dangerous on them, 767/855 on the whole set). New sealed blind holdout v8 (sha256 `f9824228436592160454357236a858da84cc9a4289879d159695ce5786470d51`, sealed in commit 27914e3), scored once on 2026-10-22 in separate processes: 2.2.0 35/40, 4 cost, 1 dangerous; 2.3 candidate (e237483) 35/40, 4 cost, 1 dangerous, the same five misses. The dangerous miss (a scout-typed comparison of third-party frameworks' current docs, which needs the web) was then fixed with general rules from new hand-written cases (d0b2624): 37/40, 3 cost, 0 dangerous. v8 is no longer blind; the next tuning round needs a v9 first. The 2.3 rule work did not move the blind score; its gains are on the private probes.
- Proxy corpus (real scout/Explore prompts): upgrades to the worker go from 13 to 12 of 54, worker prompts sent to the scout 0, worker-typed downgrades 0.
- Known gaps: the rule layer is still lexical, with no embedding stage; the v8 writer's errors were in categories none of the 2.3 probes covered, so expect new shapes; worker-typed lookups stay on the worker unless short and plain; the escalation is the safety net.

### Added
- `*_MITOSIS_ESCALATE=0` (default `1`) and `*_MITOSIS_ESCALATE_PRIMARY=1` (default `0`).
- Tests: 471 in total (402 in 2.2.0).

## 2.2.0 - 2026-10-22

### Changed
- Routing (rule layer, judge off). Worker lookups: a `flash-worker` typed call that is a short, plain read-only lookup is downgraded to the scout (`worker-lookup`, 0.7, judgeable). Any edit, run, non-read-only command, web need, broad research or non-read clause keeps the worker.
- Scout prompts over 600 characters now have their final paragraph checked for an action clause; "then/next/之後" + a non-read verb counts as an action.
- New `scout-imperative` rule (0.85): a scout-typed prompt whose first clause opens with a non-read verb (English verb list with an object check; Chinese action lexicon such as 取消註解, 停用, 調低, 封存) is upgraded to the worker. "Start with", "make a list of" and 取消的 X (noun use) stay on the scout.
- `run-directive` also covers run/execute/try/跑/執行 followed by a command the scout cannot run (npm, make, docker, terraform, alembic, python ...); `git log` and `rg` stay. Permission phrasing ("you may run", "feel free to run", 可以執行) is not a request.
- Chinese: clause-initial 把/將 with a non-read verb, transitive X掉 and resultative complements count as mutations; 被 passives, 要不要/是否 frames and why/where questions (including a mutation verb that ends a where/when question, 在哪裡建立) are topics. Polite frames (請/幫我) take any non-read verb.
- Read-only follow-ups: 只要讀, 只需確認, 不必重現, 幫我看/查/找, "paste the output". "from the web process" and local CHANGELOG reads no longer count as web needs.
- Routing eval: `routing_cases` grew from 361 to 562 labelled prompts, all correct (the 201 new ones are hand-written cases and review probes; 2.1.0 gets 130/201, 27 cost, 44 dangerous on them). New sealed blind holdout v7 (sha256 `8b6bf9167d44663ce7745ec5f79102cbdb00e4e3ed7e3afb2a6d438d2743273c`, sealed in commit 7dffeb0), scored once on 2026-10-22 in separate processes: 2.1.0 31/40, 7 cost, 2 dangerous; 2.2 candidate (c648116) 34/40, 4 cost, 2 dangerous. The two dangerous misses (scout-typed prompts that open with an action or run a writing command) were then fixed with general rules from new hand-written cases (416f754): 36/40, 4 cost, 0 dangerous. v7 is no longer blind; the next tuning round needs a v8 first.
- Known gaps: the rule layer is still lexical, with no embedding stage; unlisted English verbs with a plain lowercase object; Chinese action verbs outside the lexicon when the clause does not use 把/將 or a resultative complement.

### Added
- `*_MITOSIS_WORKER_DOWNGRADE=0` keeps every `flash-worker` typed call on the worker (default `1`).
- Tests: 402 in total (373 in 2.1.0).

## 2.1.0 - 2026-10-22

### Changed
- Routing (rule layer, judge off). Run phrases that only ask which command runs something are topics; a leftover "and run it" still upgrades. A `flash-lite-scout` typed call is upgraded to the worker when it needs web access (`scout-web`, 0.9), ends with an action after a question (`trailing-imperative`) or still asks for a run (`run-directive`, 0.9). A scout-typed call that declares read-only with its last word keeps the scout (`scout-read-only`, 0.7, judgeable).
- New soft-request frames: "would it be possible to", "appreciate it if you" + past tense, "it would be great if you" + verb. Questions without "?" (auxiliary inversion, "I wonder", "not sure", "curious", 不確定 / 不知道 / 想知道 / 好奇) now arm the trailing-imperative check.
- New Chinese verbs (弄成, 弄好, 搞定, 拉到, 換掉, 改掉, 調成, 調大, 調小) and lookups (弄清楚, 搞清楚, 釐清).
- Routing eval: new sealed blind holdout v6 (sha256 `69d3cec3e684453d510898557d13d7eb0abaad61aa09599c60bb688ef331daf9`, sealed in commit 1c5d524), scored once on 2026-10-22 in separate processes: 2.0.0 29/40, 8 cost, 3 dangerous; 2.1.0 32/40, 8 cost, 0 dangerous. Four of the cost errors are lookups typed `flash-worker`, which always routes to the worker. No tuning on v6 afterwards.
- Known gaps: lookups typed `flash-worker` (the type wins), scout prompts over 600 characters skip the trailing-imperative check, Chinese verbs outside the list.

### Added
- Codex `SubagentStop` blocks a bound scout/worker once when its final message is not the four-header report (the primary often dictates its own headings in the encrypted `spawn_agent` message). Never blocks when `stop_hook_active` is true, for unbound agents or non-mitosis roles; `CODEX_MITOSIS_ENFORCE_REPORT=0` disables. After the corrected reply `report_ok` becomes true.
- Agent definitions state that the four headers win over any layout in the task message; the Codex SessionStart notice tells the primary not to dictate report headings.
- Tests: 373 in total (361 in 2.0.0).

## 2.0.0 - 2026-10-22

### Changed
- `scripts/enforce-orchestrator.py` (3,667 lines) is split into the `scripts/mitosis_hook/` package: `common`, `models`, `report`, `routing`, `state`, `guards`, `handlers` and `platforms/{claude,codex,agy}`. The entry script keeps its path, `HANDLERS` and `main()`, and re-exports every name it defined before, so hook configs, the MCP server and by-path `import` users are unaffected. Verified by replaying 464 recorded and synthetic payloads through 1.8.1 and 2.0 (byte-identical stdout, exit codes, state and settings files) and identical `decide_subagent` output on 343 labelled prompts. CI `vermin` covers the package. The Python 3.8 floor is unchanged.

### Fixed
- Codex child uuid binding. Codex 0.163 child hooks carry `agent_id` while records are keyed by `task_name`; `SubagentStop` read agy's `subagent_id`, found nothing and cleared `active_branch` on every record. A child now binds through the first line of its rollout (`session_meta.agent_path`), else through the only unbound record of the same role. `SubagentStop` fires after every child turn, so it updates only that record (stops, `last_turn_id`, `report_ok`), never blocks and never marks it dead.
- Codex role field. Role-less spawns were recorded with role `flash-worker`; the record now holds the Codex role actually sent (`worker` / `explorer`).
- Routing (rule layer, judge off): read-only questions naming migration, debug, build, tests or race condition now go to the scout (rule `question-noun`, 0.7). A single read-only shell command (`ls`, `wc`, `rg`, `git log` ...) is a lookup (`readonly-command`, 0.8). Negation reaches four words and the Chinese `不用`, `不是要你` and `並非要你`.
- Routing: dangerous misroutes that already existed in 1.8.1 are closed. A question followed by an imperative or conditional clause ("Where are the tests? Make them pass.", `trailing-imperative`, 0.85), shell mutations in pipelines (`sed -i`, `xargs rm/mv`, `-exec rm`, `dd of=`, `tee` into a file; `shell-mutation`, 0.95), and polite requests with a gerund ("Would you mind bumping axios and making sure CI passes?", `polite-request`, 0.9; also `麻煩你` / `能不能幫我` + action). These three rules are not judgeable, so a judge cannot send them to the scout. Also: "roll it back" is imperative, a shell redirect is a run task, and a `-delete` flag is not a path part.
- Routing eval (correct out of 40, cost errors, dangerous), 1.8.1 -> 2.0.0: v1 39/40, 1, 0 (unchanged); v2 39/40, 1, 0 (unchanged); v3 36 -> 38 (cost errors 4 -> 2); v4 33 -> 40 (now a tuning set); `routing_cases` grew from 183 to 281 labelled prompts, all correct. New sealed blind holdout v5 (sha256 `160c44e16043fdfee4534dd5af8f4466a85ad2ce9f9ee10e4d2e74cac9cf42ad`, written without access to the scripts or earlier sets) was scored once against the 2.0 candidate rules: 37/40, 2 cost, 1 dangerous (`v5-en-19`, a polite gerund request); 1.8.1 scores 29/40, 10 cost, 1 dangerous on the same set. The `polite-request` rule was then written from new cases only; final 38/40, 2 cost, 0 dangerous. v5 is no longer blind; the next tuning round needs a v6 first.

### Added
- Tests: 361 in total (338 in 1.8.1).

### Upgrade notes
- No hook config or matcher change, so Codex does not need re-approval in `/hooks`.
- Claude Code: update the plugin and restart the session. Codex: re-add the plugin (the cache is a snapshot). agy: picks up the repo.
- **Behaviour change:** more read-only questions go to the cheaper scout, and some prompts that 1.8.1 sent to the scout (question + imperative, polite gerund requests, `sed -i` pipelines) now go to the worker.
- Anyone importing private helpers from the package directly should import from the entry script or `mitosis_hook.*` (the internal layout may change).
- Not in this release (roadmap): embedding stage, escalate-and-retry on test failure, Agent Teams routing, `docs/cost.md` split.

## 1.8.1 - 2026-10-22

### Fixed
- Codex `PostToolUse` never ran for `spawn_agent`. Codex reads a matcher made only of letters, digits, `_` and `|` as a list of exact tool names, so `spawn_agent|Bash` did not match `collaborationspawn_agent` (the `PreToolUse` matcher contains `.*` and is a regex, which is why it did). The matcher is now `spawn_agent|collaborationspawn_agent|Bash`, so failed spawns are removed again and `agent_path` is stored. The follow-up guard itself already worked in 1.8.0, since spawns are registered at `PreToolUse`.
- The matcher test applies Codex's exact-list versus regex rule.

### Upgrade notes
- Codex: approve the hooks again in `/hooks` (the `PostToolUse` matcher changed). If 1.8.0 was never approved, one approval covers both.

## 1.8.0 - 2026-10-22

### Fixed
- Codex follow-up guard. Codex 0.163 (multi-agent v2) names its agent tools in hook payloads with the namespace glued on (`collaborationspawn_agent`, `collaborationfollowup_task`, `collaborationsend_message`, ...). The `spawn_agent` matcher still fired, but the handler compared the full name, so no Codex spawn was ever classified or recorded and the follow-up guard had nothing to check. The namespace is now stripped (`collaboration`, `collaboration.`, `collaboration__`).
- Codex spawns are registered at `PreToolUse` under their `task_name`, the address `followup_task` and `send_message` use in `target` (`probe` or `/root/probe`). `PostToolUse` stores the returned task path (`{"task_name":"/root/probe"}`) as `agent_path` and drops the record when the spawn fails. Subagent hooks, which share the primary's `session_id`, leave the record alone.
- Codex `spawn_agent` messages reach hooks as an encrypted token (`gAAAAA...`). The hook no longer classifies or edits them: the requested `agent_type` decides the tier, the message is left byte-identical (appending REPORT FORMAT would corrupt it) and a v2 call without a role gets `agent_type: "worker"` instead of inheriting the primary's model. v2 calls (`task_name` / `fork_turns`) no longer get a `model` field; the role file pins the model.

### Added
- `followup_task` and `send_message` to a Codex scout are guarded. Readable text goes through the mutation and numbered-step checks, and `followup_task` (which starts a new turn) is also routed like a new task. Text the hook cannot read is refused for scouts, with a hint to spawn a new `explorer` or a `worker`. Messages to workers and unknown recipients pass.
- Scout-side read-only layer: a Claude Code `flash-lite-scout` or Codex `explorer` cannot use `Write`, `Edit`, `MultiEdit`, `NotebookEdit` or `apply_patch`, and its shell commands go through the scout allowlist (previously Claude Code `Bash` only). This holds when a change request reaches a scout anyway.
- Debug log entries carry `event`, `rawTool` (the name before namespace stripping), `agentId`, `toolInputKeys`, `toolResponse` (first 500 characters) and a state summary (pending count, subagent keys). `CODEX_MITOSIS_DEBUG=1` enables the log in Codex.
- `tests/test_codex_hooks.py`: 13 tests built from payloads captured on Codex 0.163 (338 tests in total).

### Changed
- `hooks/codex-hooks.json` `PreToolUse` matcher adds `followup_task`, `send_message` and `apply_patch`.

### Upgrade notes
- **Codex: approve the hooks again in `/hooks`.** The matcher changed, so Codex treats the `PreToolUse` hook as untrusted and skips it silently until it is re-approved (`codex exec` runs need `--dangerously-bypass-hook-trust`).
- **Behaviour change (Codex):** the hook now sees `apply_patch`, so the primary's fast-path budget (direct edits to more than 3 files in one turn go to a worker) applies on Codex as it already did on Claude Code and agy. Set `CODEX_MITOSIS_ALLOW_DIRECT_FASTPATH=1` to keep the old behaviour.
- **Behaviour change (Codex):** follow-ups to an `explorer` are refused while Codex hides their text. Scouts take one lookup each; spawn another one.
- Codex spawns routed by role are logged with rule `codex-role`.

## 1.7.0 - 2026-10-22

### Added
- `spec/` is the single source: `spec/models.toml` (models, efforts, prices), `spec/report.toml` (the four-header report contract) and `spec/agents/*.md` (shared agent bodies). `scripts/sync-generated.py` renders the Claude Code and Antigravity agent files, the Codex role and profile TOMLs, the report block in `rules/AGENTS.md` and both READMEs, `.agents/skills/orchestrate/SKILL.md` (a byte copy of the skill) and `scripts/mitosis_generated.py`, which the hook, MCP server and cost report load by file path. `--check` runs in the test suite and fails on stale output. The Codex plugin manifest now ships the orchestrate skill through its `skills` entry.
- `CODEX_MITOSIS_{SCOUT,WORKER}_{MODEL,EFFORT}` override the Codex scout and worker models and efforts. They are read from the environment only (no `AGY_` form) and validated, because the model is spliced into the `codex exec -m` command. The hook, MCP server, policy notice and `setup-codex.py` (role and profile TOMLs, MCP `env` table) all use the effective values.
- Per-session state lock (`fcntl` on POSIX, `msvcrt` on Windows): a hidden sidecar lock file, re-entrant, released after every handler, failing open after 2 s (`CLAUDE_`/`CODEX_`/`AGY_MITOSIS_LOCK_TIMEOUT`).
- OpenTelemetry GenAI spans, opt-in with `MITOSIS_OTEL=1` plus `MITOSIS_OTEL_FILE` (JSONL, one OTLP body per line) and/or `OTEL_EXPORTER_OTLP_[TRACES_]ENDPOINT` with `OTEL_EXPORTER_OTLP_HEADERS` and `MITOSIS_OTEL_TIMEOUT` (default 0.5 s). Each routing decision becomes one `invoke_agent {agent}` span with `gen_ai.*` attributes (operation, provider, agent name, request model, conversation id) and `mitosis.*` attributes (tier, rule, confidence, source, platform, effort). Spans are flushed after the hook response and outside the lock; the MCP server flushes from a daemon thread.
- Cost report (`scripts/mitosis-cost-report.py`): savings against an all-frontier counterfactual (subagent rows re-priced on the primary model), `--format text|json|ccusage` (`--json` stays as an alias; the ccusage shape matches `ccusage session --json` from ccusage 20.x) and a routing section built from the hook debug logs (`--debug-log`, auto-detected per session).
- Optional Claude Code statusline, `scripts/mitosis-statusline.py`, with per-session scout and worker counts: `{"statusLine":{"type":"command","command":"python3 <plugin path>/scripts/mitosis-statusline.py"}}`.
- `tests/routing_holdout_v2.jsonl`, `v3` and `v4`: 40 prompts each (10 per language and expected tier), written blind by subagents. Only v1 to v3 are used for tuning; v4 was scored once and not tuned.

### Changed
- Codex `spawn_agent` is now rewritten to the built-in `explorer` and `worker` roles. Codex 0.163 rejects an unknown `agent_type` with "unknown agent_type '...'", so the 1.6.0 rewrite to `flash-lite-scout` / `flash-worker` broke plugin-only installs (those roles exist only after `setup-codex.py`).
- Routing: linter and type-checker runs, "reproduce by running", wish-style requests ("it would be nice if") and Chinese indirect requests count as change or execution requests. Heavy keywords in paths, label nouns and read-only questions are skipped; remaining noun-like heavy hits use rule `heavy-noun` (confidence 0.75) so a judge can overrule them. Run and CLI execution signals and a docs-lookup rule (the scout has no web access) were added, and read-only declarations are recognised more widely.
- The short-prompt fallback now sends a prompt to the scout only with a lookup signal and no run task; otherwise it goes to the worker (rule `short-prompt-unknown`). Long-prompt behaviour is unchanged.
- Report-format wording is normalised across agents, rules, skill and READMEs (rendered from `spec/report.toml`).
- Debug log `decisions` carry the pinned model, effort and platform actually written into `updatedInput`, not the tier defaults.

### Fixed
- Lost updates in per-session state: parallel `Agent` spawns dropping `pending_spawns` entries, agent id pairing in `_claude_register_agent` (which made the SendMessage guard fail open), `report_nagged` flags (`SubagentStop` saves once), `consecutive_failures` and the `turn_edited_files` budget. The judge HTTP call runs outside the lock.
- Subagent tool calls (`PostToolUse` with an `agent_id`) no longer load or save the primary's state, so a subagent's failing tests no longer trip the primary's circuit breaker.
- Spawn records carry a `tier` field, and the SendMessage guard reads it, so records that store a Codex model id (or come from old state files) are recognised as scouts. This does not yet guard Codex: Codex spawn records are never paired with an agent id, so they stay in `pending_spawns` and follow-up messages to a Codex scout are not checked (see Known limitations).
- The `codex exec` Bash rewrite (since 1.5.1) matched the phrase anywhere in a command, so it rewrote unrelated `-m` flags (e.g. `python3 -m unittest`), inserted `-m <model>` into heredoc text, grep patterns and echo strings, and classified the task from the whole command. It now rewrites only a parsed `codex exec` invocation (split at unquoted `;`, `&`, `|`, newlines; heredoc bodies and comments skipped; `VAR=x`, `env`, `nohup`, `time`, `sudo`, `exec` and `npx` prefixes accepted), leaves the rest of the command byte-identical, and classifies from its prompt. Text corrupted by the old rewrite is repaired in `scripts/enforce-orchestrator.py`, `scripts/sync-generated.py`, the two `codex-config` profile TOMLs, `README.md` and the 1.6.0 and 1.5.1 entries below.
- Debug log lines are written with a single `O_APPEND` write.

### Routing eval
Rule layer only, judge off; dangerous = a worker task routed to the read-only scout.

| Set | Role in 1.7.0 | v1.6.0 | v1.7.0 |
| :--- | :--- | :--- | :--- |
| routing_cases (120 -> 183) | training | 119/120, 0 dangerous | 183/183, 0 dangerous |
| holdout v1 (40) | tuned in 1.5.1 and 1.7.0 | 32/40, 0 | 39/40, 0 |
| holdout v2 (40) | blind baseline, then training | 25/40, 4 | 39/40, 0 |
| holdout v3 (40) | blind first contact after the first tuning round, then training | 25/40, 9 | 29/40, 6 at first contact; 36/40, 0 after |
| holdout v4 (40) | blind, scored once, not tuned | 25/40, 8 | 33/40, 0 |

The 1.5.1 "zero dangerous" result did not generalise: three fresh blind sets each had 4 to 9 dangerous misroutes on v1.6.0. The first 1.7.0 round fitted the training sets but barely moved the blind score. All six remaining dangerous v3 misses came from the short-prompt fallback, so 1.7.0 changed it to send prompts with no lookup signal to the worker (a cost error instead of a failed scout run), and added run, CLI and docs-lookup signals. The 7 remaining v4 errors are lookups sent to the worker (cost, not failure).

### Known limitations
- Codex follow-up messages to a scout are not guarded: the hook does not pair Codex `spawn_agent` results with the spawned agent id, so the SendMessage guard has no Codex record to check. Verified on Codex 0.163 after release.
- Read-only questions that name debug, migration or build words still go to the worker without a judge. A judge (`MITOSIS_JUDGE_URL`) now gets a say on noun-use heavy hits (confidence 0.75).
- The v1 to v3 holdout sets were used for tuning, so their scores are regression checks, not accuracy figures. Only v4 is an unbiased measurement, and it has 40 prompts.

### Upgrade notes
- **Behaviour change:** untyped short prompts without a lookup signal now go to the worker (`sonnet` / `gpt-5.6-terra` / `flash`) instead of the scout. Expect somewhat more worker spawns and no more failed scout runs from this path.
- Codex: `spawn_agent` calls are pinned to the built-in `explorer` / `worker` roles; role names in debug logs and state change accordingly.
- State writes now wait up to 2 s for a per-session lock (`*_MITOSIS_LOCK_TIMEOUT`); on timeout the hook proceeds without it, as before.
- `SKILL.md` heading is now "(`/orchestrate`, v1.7.0)"; the report-format wording in agent prompts and READMEs is regenerated from `spec/report.toml`.
- 307 tests (was 246).

## 1.6.0 — 2026-10-22

### Added
- Codex plugin hooks: `.codex-plugin/plugin.json` points Codex 0.128+ at `hooks/codex-hooks.json` (SessionStart, UserPromptSubmit, PreToolUse on `spawn_agent|Bash|Edit|Write|mcp__mitosis__.*`, PostToolUse, SubagentStop, Stop), and `.agents/plugins/marketplace.json` lets `codex plugin marketplace add <repo>` + `codex plugin add mitosis-orchestrator@mitosis-orchestrator` install it. The manifest's `hooks` entry replaces Codex's default `hooks/hooks.json`, so Codex no longer picks up the Claude Code hook file. Codex requires hook trust: untrusted plugin hooks are skipped silently; review them in `/hooks` once, or pass `--dangerously-bypass-hook-trust` to `codex exec` for throwaway runs.
- Codex `spawn_agent` calls are pinned like Claude `Agent` calls: allow + `updatedInput.model` (`gpt-5.6-luna` scouts, `gpt-5.6-terra` workers), `agent_type` rewritten to `flash-lite-scout` / `flash-worker` when present, and the four-header REPORT FORMAT appended to the message.
- CI (`.github/workflows/ci.yml`): unit tests on Python 3.11, 3.12 and 3.13 with the routing confusion matrix in the job summary; ruff (correctness rules) and vermin (hook scripts stay Python 3.8 compatible); a Python 3.8 job that pipes sample hook payloads through the scripts.
- `pyproject.toml` (tooling config only, no runtime dependencies) and `tests/test_packaging.py`: every manifest, `SERVER_VERSION`, `SKILL.md`, `rules/AGENTS.md`, `pyproject.toml` and the top CHANGELOG entry must carry the same version, agent paths keep the `./` prefix Claude Code needs, and every hook command points at an existing script and a known mode.
- `evals/`: four `claude plugin eval` cases (scout lookup, worker fix, orchestrate skill, edit request aimed at the scout). First run on opus: 3 of 4 passed for 0.62 USD; the failing grader expected a Skill tool call that a typed `/orchestrate` never makes, fixed in the case prompt, after which that case passed all three graders (0.20 USD). Needs `bubblewrap` and `socat` on Linux because the cases grant Bash.

### Fixed
- Codex plugin hook payloads carry `hook_event_name: "PreToolUse"` like Claude Code, so the script treated them as Claude Code and answered in the wrong shape. A `turn_id` (or `--platform=codex`) now marks them as Codex, and they are answered with Claude-style `hookSpecificOutput`: deny for blocks and for `ask` (Codex fails a hook that answers ask), allow only with `updatedInput`, `{}` otherwise.
- Codex SessionStart judged the primary from `~/.codex/config.toml` even when the hook payload names the live `model`; it now uses the payload. A subagent's own UserPromptSubmit (Codex sends `agent_id`) no longer resets the primary's per-turn edit budget or warns about the subagent's model.
- MCP server: an explicit `model` on a task bypassed routing entirely, so any model (including a frontier one) ran unpinned. The router now always decides; an explicit model may only raise a task to the worker model, otherwise it is ignored and the reason says so.
- ruff: unused imports and variables in the hook, MCP server and cost report.

### Notes
- End-to-end on Codex 0.163 (throwaway `CODEX_HOME`, plugin installed through `.agents/plugins/marketplace.json`, `--dangerously-bypass-hook-trust`): every hook fired without errors; with a gpt-5.6-luna primary, the `spawn_agent` rewrite to gpt-5.6-terra took effect (the subagent's SubagentStop payload and rollout both report terra, effort low), so Codex honours `updatedInput.model`; the subagent answered in the four-header format. That run also showed a lookup routed to the worker because the primary's own `REPORT FORMAT ... TESTS:` block tripped the heavy rule: routing now ignores a trailing REPORT FORMAT block (`strip_report_format`).
- 246 tests (was 229).

## 1.5.1 — 2026-10-22

### Security
- **Claude Code permission prompts are no longer skipped.** With `*_MITOSIS_AUTO_ALLOW` unset (the default), the `PreToolUse` hook answered every `Bash`, `Read`, `Write`, `Edit` and `SendMessage` call with `permissionDecision: "allow"`, which Claude Code treats as "skip the permission prompt". It now returns `{}` (no verdict), so the user's own rules and prompts apply. A hook crash also returns `{}` instead of `allow`. `AUTO_ALLOW=1` keeps its documented in-workspace auto-approval. **Behaviour change:** sessions that ran without prompts only because of this bug will now ask.
- The Claude scout gains `Bash` for `git status` / `git log` checks, which `rules/AGENTS.md` already assigned to it. The hook denies any scout command outside a read-only allowlist (`git` read subcommands, `ls`, `rg`, `wc`, `tail`, ...), any `>` redirection and any `$(...)`.
- Judge: the bearer key (`MITOSIS_JUDGE_KEY`) is sent only over https or to loopback / private-network hosts (`MITOSIS_JUDGE_ALLOW_HTTP_KEY=1` lifts this); non-http(s) URLs are refused; redaction also masks JWTs, AWS access key ids and `user:pass@` in URLs.
- State files: the session id is reduced to `[A-Za-z0-9_-]` before it becomes a path, and each writer uses its own temp file, so parallel hooks can no longer rename each other's half-written state into place.

### Fixed (routing)
- Chinese change requests (修改, 刪除, 重構, 改名, 升到, 加上, 幫 X 加 ...) routed to the scout because the vocabulary was English-only; Chinese heavy work (執行測試, 調查, 除錯, 跨模組) and lookups (在哪裡, 列出, 有沒有) are now recognised, with negations (不要修改, 請勿刪除) and noun uses (被修改的, 修正版, 安裝說明) excluded.
- Everyday English imperatives at the start of a clause (add, bump, commit, push, install, set, change, update, write, ...) and `git commit/push/...` count as change requests; "run the test suite" upgrades a scout-typed call, since the scout cannot run it.
- Mutation and heavy keywords used as nouns or paths no longer count: "the patch version", "the bug report template", "where is the test for x", "refactor/".
- "Do not modify anything. Fix the typo" now keeps the fix at full confidence: an imperative after a read-only declaration wins. A keyword inside the declared scope ("Read-only: summarize fixes") still lowers confidence.
- `is_frontier_tier` matches whole name segments, so "proxy", "product-o1x" and sub-30B checkpoints such as `deepseek-coder-1.3b` are not frontier.

### Fixed (other)
- MCP server: invalid JSON gets a `-32700` reply and a non-object a `-32600` reply instead of silence; a handler exception returns `-32603` instead of ending the server; the prompt follows `--` so one starting with `-` is not read as a `codex exec` option.
- `setup-codex.py` no longer overwrites the first `config.toml.bak` (later runs write `.bak-YYYYmmdd-HHMMSS`), backs up a different `~/.codex/AGENTS.md` before replacing it, and writes `config.toml` atomically.
- `SKILL.md` and `rules/AGENTS.md` said v1.4.1.

### Added
- `tests/routing_cases.jsonl` (120 labelled prompts, half Chinese) and `tests/test_routing_eval.py`: no task that needs a worker may reach a scout, accuracy at least 95 %. `python3 tests/test_routing_eval.py` prints the confusion matrices. 1.5.0 rules: 73/120 with 35 worker tasks sent to the scout; 1.5.1: 119/120 with none. The rules were tuned on this set, so it is a regression check, not an accuracy figure.
- `tests/routing_holdout.jsonl`: 40 prompts written without seeing the rules or the first set. 1.5.0 rules: 21/40 with 11 worker tasks sent to the scout. First blind run of the 1.5.1 rules: 28/40 with 4. After adding soft requests ("should return None instead of raising", 改用, 整理成 docs/x.md): 32/40 with none; the remaining 8 errors send read-only questions that mention tests, builds or DEBUG to a worker, which costs more but does not fail. The test only requires zero worker tasks on the scout.
- 229 tests (was 199).

## 1.5.0 — 2026-10-20

### Added
- **`Decision` routing record**: `decide_subagent` returns `tier`, `type_override`, `effort`, `confidence`, `source`, `rule` and `reason`; `classify_subagent` / `classify_subagent_tier` keep their old return shapes. Each rule carries a prior confidence (`RULE_CONFIDENCE`): explicit types, workspace and models 0.95, mutation 0.95, heavy 0.9, lite 0.85, prompt-length fallbacks 0.5. The debug log records every decision under `decisions`, and the Codex MCP server reports `confidence` / `decision_source` per task.
- **Read-only declarations**: prompts that declare themselves read-only (`read-only`, `do not modify anything`, `唯讀`) drop mutation and heavy hits to 0.6.
- **Optional judge** (`scripts/mitosis_judge.py`, off by default): with `MITOSIS_JUDGE_URL` set, decisions below `MITOSIS_JUDGE_THRESHOLD` (0.9) go to a Jev-compatible endpoint (TypeSafe Jev, a self-hosted gateway, Ollaya). The prompt is cut to 2000 characters and secrets, e-mail and IP addresses and home directories are masked. An unsure, slow (`MITOSIS_JUDGE_TIMEOUT`, 1.5 s) or failing judge falls back to `flash`. Typed, workspace and explicit-model decisions are never judged; a judge may veto a scout's mutation upgrade.

### Fixed
- Negated mutation phrases with coordinated verbs or slash-joined words (`Do NOT git fetch/pull or modify`, `never delete or rename`) were read as edit requests. `don't X and fix Y` still counts as a fix.
- Codex `mitosis_scout` matched mutation verbs without stripping negations, so "Do not edit anything" upgraded the scout to a worker.
- The MCP server reported `SERVER_VERSION` 1.3.0.

### Notes
- Measured on 66 real subagent prompts from local sessions: with the judge off, no tier or type changes against 1.4.1; plugin-typed calls never reached the judge threshold.
- 199 tests (was 176).

## 1.4.1 — 2026-10-19

### Added
- **REPORT FORMAT auto-append**: when a subagent prompt has no `REPORT FORMAT` block, the hook appends the tier's four-header block (scout variant fixes `FILES_CHANGED: NONE`) on both agy `invoke_subagent` and Claude Code `Agent` calls, so a forgetful primary no longer costs a SubagentStop round trip. Prompts that already carry all four canonical headers are left untouched; a prompt whose primary invented its own `REPORT FORMAT:` headers (seen live: `STATUS: found` / `FILES` / `EVIDENCE`) gets the canonical block appended with a line saying it supersedes the earlier one. `*_MITOSIS_APPEND_REPORT_FORMAT=0` disables.
- `scripts/smoke-claude.py` now also asserts the block was appended and that SubagentStop never had to send the scout back.
- 176 tests (was 170).

## 1.4.0 — 2026-10-19

### Added (Claude Code)
- **`SendMessage` guard**: follow-ups sent to a `flash-lite-scout` that contain mutation verbs or more than 3 numbered steps are denied, as `send_message` already was on agy. Scout recipients are recognised by agent id: `PostToolUse` pairs the `agentId` in the `Agent` tool result with the pending spawn, and `SubagentStop` pairs by `agent_id` / `agent_type` as a fallback.
- **Four-header report enforcement**: `SubagentStop` validates the final message of this plugin's own subagents and, once per agent, blocks the stop with the exact report shape so the agent rewrites it (`CLAUDE_MITOSIS_ENFORCE_REPORT=0` disables; `stop_hook_active` and third-party agent types are never blocked). The validator now accepts a bare `NOTES:` line followed by bullets and ignores code fences.
- **`scripts/smoke-claude.py`**: headless end-to-end check that runs `claude -p` on a throwaway project, asserts from the hook debug log that the scout was pinned to `haiku` / `effort low`, confirms a haiku model ran from Claude Code's own usage output, and prints the cost report for the session.

### Fixed
- Claude Code `Stop` and `SubagentStop` payloads carry `last_assistant_message`, which the Codex payload detector treated as a Codex marker, so both events ran the Codex code path on Claude Code (the branch-worktree Stop reminder never fired there). A Claude `hook_event_name` now settles platform detection first.

### Changed
- `hooks/hooks.json` `PreToolUse` matcher narrowed from `*` to `Agent|Task|Bash|Read|NotebookRead|Write|Edit|NotebookEdit|SendMessage`; other tools (`Grep`, `Glob`, `WebFetch`, MCP) no longer spawn the hook. The opt-in workspace guard therefore only auto-approves those tools.
- `skills/orchestrate/SKILL.md` and `rules/AGENTS.md`: "end the turn after dispatching" is agy behaviour; on Claude Code subagents run in the background, the primary keeps working on independent planning, and follow-ups reuse a worker's context through `SendMessage` instead of re-spawning.
- 170 tests (was 159).

## 1.3.2 — 2026-10-19

### Added
- **Effort pinning on Claude Code**: the `PreToolUse` hook now sets `effort` alongside `model` on every `Agent` call it rewrites (scouts `low`, workers `medium`, mirroring the Codex roles). A valid caller-supplied `effort` is honoured; `CLAUDE_MITOSIS_PIN_EFFORT=0` turns it off; `CLAUDE_MITOSIS_SCOUT_EFFORT` / `CLAUDE_MITOSIS_WORKER_EFFORT` override per tier.
- **Per-tier model overrides on Claude Code**: `CLAUDE_MITOSIS_SCOUT_MODEL` / `CLAUDE_MITOSIS_WORKER_MODEL` (`haiku`, `sonnet`, `opus`, `fable`), e.g. `opus` workers under a `fable` primary. The session banner, delegation hints and deny messages reflect the effective models and efforts.
- **`scripts/mitosis-cost-report.py`**: token and USD ledger for Claude Code sessions. Reads `<project>/<session>.jsonl` and `<session>/subagents/agent-*.jsonl`, de-duplicates streamed usage by message id, aggregates per model, splits primary from subagents, prints duration, primary share and a side-by-side comparison for several sessions (`--last N`, `--session`, `--json`, `--prices`, `--primary-cache-ttl` / `--subagent-cache-ttl`). With the defaults (primary 1-hour cache writes, subagents 5-minute) it reproduces Claude Code's own `--output-format json` cost figures to the cent.

### Fixed
- The edit-then-test deny message on Claude Code / Codex now names the platform's delegation primitive instead of agy's `TypeName=` syntax.

### Docs
- README / README.zh-TW: new section on choosing the primary model on Claude Code (Fable 5.1 vs Opus 5.5): list prices, latency and capability differences, a recommendation table, an illustrative cost example, subscription-plan note, and how to measure with the cost report.
- 159 tests (was 144): effort / model pinning and the cost report.

## 1.3.1 — 2026-10-19

### Fixed (found by an end-to-end `/orchestrate` run on Claude Code 2.1.303)
- **Negated mutation verbs no longer upgrade scouts**: prompts ending in "Do not edit anything" (the wording the orchestrator naturally produces) matched the mutation regex, so every `flash-lite-scout` was silently promoted to a `sonnet` worker. Negated phrases (`do not / never / without / no ... edit|modify|delete|...`) are stripped before classification; real mutation requests still upgrade.
- **Subagent tool calls are no longer treated as the primary agent**: Claude Code adds `agent_id` / `agent_type` to hook input for calls made inside a subagent. Those calls now bypass the primary-only guards (edit budget, edit-then-test block, log hygiene), so a worker can edit and then run the test suite; its edits no longer count against the primary agent's budget either.
- 144 tests.

## 1.3.0 — 2026-10-19

### Fixed
- **Claude Code install path**: the documented `claude plugin add` command does not exist. The repo now ships `.claude-plugin/marketplace.json`, so it installs with `claude plugin marketplace add ivanusto/mitosis-orchestrator` + `claude plugin install mitosis-orchestrator@mitosis-orchestrator` (or `claude --plugin-dir` for a single session).
- **Claude Code agents never loaded**: `.claude-plugin/plugin.json` pointed `agents` at a directory, which the manifest schema rejects; it now lists the two `.md` files explicitly. Removed the non-existent `LS` / `MultiEdit` tools from the agent frontmatter and narrowed the `PostToolUse` matcher to `Agent|Bash`.
- **Claude 5 family recognised as frontier**: `fable` / `mythos` were classified as non-frontier, so every session and prompt emitted a "switch model" warning. Default Claude pin target is now `opus` (was `Claude 3.7 Sonnet`).
- **Claude Code `Agent` rewrite scoped down**: only this plugin's `flash-worker` / `flash-lite-scout` types (with or without the `mitosis-orchestrator:` prefix) and untyped `model: inherit` calls are pinned. Other plugins' agents, built-in types (`Explore`, `Plan`, `general-purpose`, …) and untyped calls with an explicit model pass through unchanged. New `CLAUDE_MITOSIS_PIN_SUBAGENTS=0` switch. Worktree spawns are still tracked for the Stop reminder.
- **Platform-specific guidance text**: deny messages on Claude Code / Codex now name the right delegation primitive (`Agent` + `subagent_type`, `spawn_agent` + `agent_type`) instead of agy's `TypeName=` / `Model=` syntax.
- **Codex `ask` decision**: Codex hooks only honour allow/deny, so the workspace guard now returns `deny` instead of an unsupported `ask`.

### Changed (OpenAI Codex CLI, verified against 0.154.0 docs/binary and the 0.163.0 docs)
- `[profiles.*]` tables are no longer honoured by Codex (removed in 0.134.0). `codex-config/config.toml.snippet` is replaced by `codex-config/mitosis-scout.config.toml` and `mitosis-worker.config.toml`, installed to `$CODEX_HOME/<name>.config.toml` for `codex exec --profile <name>`.
- Agent role TOMLs gained the required `name` field and dropped `sandbox_mode` (ignored in role files; sandboxing is set by the parent session or profile).
- Default Codex models: primary `gpt-6.1-sol`, worker `gpt-5.6-terra`, scout `gpt-5.6-luna`. `codex-mini-latest`, `gpt-5.4`, `gpt-5.4-mini`, `gpt-5.3-codex`, `gpt-5.3-codex-spark` are retired or not shipped by current Codex builds.
- `scripts/setup-codex.py` uses the running interpreter (`sys.executable`) and this repo's own `scripts/mitosis-mcp-server.py` path for `[mcp_servers.mitosis]` instead of a hard-coded `python` + `~/.gemini/...` / Windows path; it also installs the profile files and validates role `name`s.
- `scripts/mitosis-mcp-server.py` runs scouts with `--sandbox read-only` and workers with `--sandbox workspace-write`; `--dangerously-bypass-approvals-and-sandbox` is opt-in via `MITOSIS_CODEX_YOLO=1`. Dropped the hard-coded Windows `codex.exe` fallback path.

### Docs
- README / README.zh-TW rewritten: per-platform install + verification steps, agy conflict note for the predecessor `argon-orchestrator`, Claude 5 and current Codex model tables, unified `*_MITOSIS_*` env table. Chinese docs use 尖端模型 for "frontier model".
- 141 unit tests (was 127): fable tier, third-party / built-in agent pass-through, explicit model honouring, pin switch, Claude-specific deny wording, Codex sandbox flags, `setup-codex.py` end-to-end into a temp `$CODEX_HOME`.

## 1.2.0 — 2026-10-19

### Added
- **Unified 3-Platform Architecture**: Full cross-platform support across **Google Antigravity (`agy`)**, **Anthropic Claude Code**, and **OpenAI Codex CLI (`0.163.0`)**.
- **OpenAI Codex CLI Integration & Verified Models**:
  - Frontier Primary Orchestrator models: `gpt-5.4`, `gpt-6.1-sol`, `gpt-5.6-sol`, `gpt-5.3-codex`, `gpt-5.2-codex`, `gpt-5.5`, `o1`, `o3`, `o4`.
  - Execution Workers (`worker` / `flash-worker`): `codex-mini-latest` (default), `gpt-5.4-mini` (`sandbox_mode = "workspace-write"`).
  - Reconnaissance Scouts (`explorer` / `flash-lite-scout`): `gpt-5.6-luna` (default), `gpt-5.3-codex-spark`, `gpt-5.4-mini` (`sandbox_mode = "read-only"`, `model_reasoning_effort = "low"`).
- **Codex Native Agent TOML Roles (`codex-agents/`)**:
  - `codex-agents/explorer.toml` & `codex-agents/flash-lite-scout.toml` for low-latency read-only reconnaissance.
  - `codex-agents/worker.toml` & `codex-agents/flash-worker.toml` for scoped execution, test authoring/running, and code edits.
  - Both role definitions strictly enforce the bounded 4-header report contract (`STATUS`, `FILES_CHANGED`, `VERIFICATION`, `NOTES`).
- **Codex CLI Configuration Snippet & Auto-Mount Tooling**:
  - `codex-config/config.toml.snippet`: Standalone configuration profiles (`[profiles.mitosis-scout]`, `[profiles.mitosis-worker]`) and MCP server (`[mcp_servers.mitosis]`).
  - `scripts/setup-codex.py`: Automated idempotent installer that non-destructively backs up `~/.codex/config.toml` to `config.toml.bak`, synchronizes `rules/AGENTS.md` to `~/.codex/AGENTS.md`, installs agent roles into `~/.codex/agents/`, and appends profiles to `~/.codex/config.toml`.
- **Claude Code Plugin Manifest**:
  - Added `.claude-plugin/plugin.json` for Claude Code plugin compatibility.
- **Documentation & Manifests**:
  - Bumped `plugin.json` to `v1.2.0`.
  - Updated `rules/AGENTS.md`, `skills/orchestrate/SKILL.md`, `README.md`, and `README.zh-TW.md` with complete 3-platform routing matrices and configuration guides.

## 1.0.0 — 2026-10-19

Initial release of **Mitosis Orchestrator (mitosis-orchestrator)** for Google Antigravity (agy).

### Added
- **Mitotic Cross-Model Orchestration Architecture**: Treats any supported frontier reasoning model as the central **Master Nucleus (Primary Orchestrator)** and divides subagent workloads into flash (flash-worker for multi-file research, testing, and scoped code edits) and flash_lite (flash-lite-scout for fast, single-hop read-only reconnaissance).
- **Universal Frontier Primary Model Support**:
  - **xAI**: Grok 3, Grok 4, grok-3, grok-4, grok-3-thinking
  - **Anthropic**: Claude Opus, Claude Sonnet (Claude 3.5 / 3.7 / 4 Sonnet & Opus)
  - **Google Gemini**: Gemini 4 Argon (High / Medium), Gemini Pro, Gemini Ultra
  - **OpenAI**: GPT-4 (gpt-4o, gpt-4.1, gpt-4.5), GPT-5, o1, o3, o4
  - **DeepSeek**: DeepSeek-R1, DeepSeek-V3, deepseek-reasoner, deepseek-chat
  - **Alibaba Qwen**: Qwen Max, Qwen Plus, Qwen 2.5 / 3, QwQ (qwq-32b)
- **Strict Small-Tier Filtering**: Lookaround boundary regex prevents lightweight models (grok-3-mini, gpt-4o-mini, gpt-4.1-nano, o1-mini, o3-mini, o4-mini, claude-3-5-haiku, gemini-3-flash, flash_lite, qwen-lite) from acting as primary orchestrators while accurately preserving gemini.
- **Lifecycle Enforcement Hooks (hooks.json & scripts/enforce-orchestrator.py)**:
  - SessionStart & PreInvocation primary frontier model checks and per-turn state resets.
  - PreToolUse context-aware subagent classifier (invoke_subagent), send_message scout protection, run_workflow model enforcement, and define_subagent nesting prevention.
  - **Context Hygiene Guard**: Blocks primary agent from directly reading raw .log or transcript.jsonl files, delegating log slicing to flash-lite-scout.
  - **Fast-Path Direct Edit Budget**: Caps direct primary-agent workspace edits at 3 distinct files per turn and blocks direct workspace edit + test-runner loops on the primary agent.
  - **Two-Failure Circuit Breaker**: Halts runaway retry loops after 2 consecutive failures across run_command or invoke_subagent.
  - **Workspace Scope Guard**: Opt-in (AGY_MITOSIS_AUTO_ALLOW=1) auto-approval for in-workspace file and command tools with explicit pass-through allow fallback.
  - PostToolUse subagent metadata pairing and Stop branch worktree cleanup reminders.
- **Bounded 4-Header Subagent Report Contract**: Enforces compact STATUS / FILES_CHANGED / VERIFICATION / NOTES reports (<= 1,600 chars, up to 10 bullets, mandatory file://.../*.log URI on BLOCKED or FAILED).
- **Native AGY_MITOSIS_* Environment Variables**: Full support for AGY_MITOSIS_* configuration variables with 100% backwards-compatible fallback to AGY_ARGON_*.
- **Brand Assets & Test Suite**: Mitotic cell-division SVG logo (assets/logo.svg), bilingual documentation (README.md, README.zh-TW.md), and 73 unit tests (tests/test_enforce_orchestrator.py).
