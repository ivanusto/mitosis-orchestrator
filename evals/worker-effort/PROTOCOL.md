# Protocol: does the sonnet worker need effort medium?

Pre-registered. This file, `run.py`, the three runners it loads helpers from and every fixture file of the three tasks are hashed into `SEAL.json` by `run.py seal`. `run` refuses when any hash or the schedule differs, and `seal` refuses to overwrite an existing seal.

## Question

`flash-worker` is pinned to sonnet at effort `medium`. That default predates Claude Sonnet 5.6. On tasks with a mechanical grader, does effort `low` cost less, and does it finish as many of them?

## Arms

The only difference is `CLAUDE_MITOSIS_WORKER_EFFORT`, set to `low` or `medium` in the child environment. Every other mitosis variable and the subagent overrides of the caller are removed in both arms, then `CLAUDE_MITOSIS_DEBUG=1` and `CLAUDE_MITOSIS_WORKER_DOWNGRADE=0` are set in both.

Both arms: the plugin exported with `git archive` at the sealed commit (without `evals/`), loaded with `--plugin-dir`; `claude -p --model opus --effort medium --permission-mode acceptEdits --allowedTools <the task's list> --max-budget-usd 1.5 --setting-sources project --strict-mcp-config`. User settings and the user's CLAUDE.md are therefore not loaded. A fresh working directory per run.

The primary is told to make one `Agent` call of type `mitosis-orchestrator:flash-worker` with a fixed prompt and to do nothing else. The fixed prompt sends the worker to `TASK.md`, which holds the task text unchanged. For `fix` and `ops` the prompt adds that inline scripts are refused here and that Python code goes into a file under `scratch/`. The first calibration showed why: both `ops` runs ended BLOCKED because the CLI refuses an inline script it cannot check, which measures the permission system and not the worker. The note is the same in both arms, and no permission was widened. So the real pin and report path is used, and the primary adds almost nothing to the work.

## Tasks and schedule

The three fixtures of `evals/compare/tasks`, unchanged, each with its own grader: `fix` (six root causes, visible and hidden tests must pass), `lookup` (30 questions, at most 1 wrong), `ops` (21 dependent steps, exact final state). 3 tasks x 2 arms x 6 rounds = 36 scored runs, sequential, the order inside a round shuffled by the sealed seed. Runs of the same task and round form a pair, 18 pairs.

`lookup` is keyed to the exact files in its manifest (Ubuntu python3.12 3.12.3-1ubuntu0.17). Later security updates changed five of them, so the runner takes that package version unpacked, through `--stdlib-root`, and the fixture's own manifest check must pass on every copy.

## Measures

- Passed: the grader's exit code. A run that hits the 1.50 USD cap or the 1,800 s timeout is a failure at the cap cost.
- Worker cost: the sonnet entry of the result event's `modelUsage`.
- Reported, not decisive: total cost, lookup answers correct, output tokens, API calls, wall time, whether the first report passed the plugin's validator, and reports that say COMPLETED when the grader fails.

## Validity

A run is invalid, and is never repeated, if: there is not exactly one Agent call and one subagent record; the prompt was rewritten or the primary set a model or an effort; the subagent is not `flash-worker`, or its transcript shows any model other than `claude-sonnet-5-6` or any effort other than the arm's; the primary used another tool (ToolSearch excepted); a tool input names an answer key, hidden test or reference solution; or there is no result event without a timeout or cap.

## Decision rule

Only pairs with two valid runs count. A dropped pair counts as not cheaper. In this order:

1. INCONCLUSIVE: fewer than 36 runs, or more than 20% invalid.
2. QUALITY LOSS: low passes at least 2 fewer than medium in total, or at least 2 fewer on any one task.
3. SUPPORTED: the median worker cost of low is at most 85% of medium's, and low is strictly cheaper in at least 13 of the 18 pairs (one-sided sign test, about 0.048).
4. INCONCLUSIVE: anything else.

Only SUPPORTED is a reason to propose `low` as the default. The maintainer decides. A tie at the top of the scale means that these tasks do not separate the arms, not that harder work would not.

## Budget

30.00 USD including calibration. `calibrate` runs each task once per arm before the seal, is never scored, and exits 5 if the projected total passes the budget. The runner stops before a run that could pass it.
