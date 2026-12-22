# Plugin evals

Cases for `claude plugin eval`: scout lookup, worker fix, the `/orchestrate` skill, and edit requests aimed at the scout.

The orchestrate skill case asks for the skill in plain language instead of typing `/orchestrate`, because a typed slash command expands the skill directly and never makes a Skill tool call, so the `skill-fired` grader could never pass.

Each case has `prompt.md`, `case.yaml` (scaffold script), and `graders/`.

## Run

From the plugin root:

    claude plugin eval . --trust-plugin --scaffold --allow-tools Bash Write Edit --runs 1 --ablation none --max-cost-usd 3 --json eval-results.json

`--scaffold` is required to create the fixture files, and `--allow-tools` is required because Bash, Edit and Write are not granted by `allowed_tools` alone. Put the target (`.`) before `--allow-tools` and `--json`.

## Two-arm comparison

Drop `--ablation none` (default is `with-without`) to also run a no-plugin baseline and get a delta:

    claude plugin eval . --trust-plugin --scaffold --allow-tools Bash Write Edit --runs 1 --max-cost-usd 6 --json eval-results.json

Graders marked `arm: with-only` are reported as indicators, not scored.

In the baseline arm, plugin agents (`flash-lite-scout`, `flash-worker`) fail with "Agent type not found". This is by design: the plugin is not loaded there, so the delta measures what the plugin adds.

## Overhead experiment

`evals/overhead/` (sealed separately from `evals/compare/`) splits the plugin's extra cost on a short task into static prefix text, output tokens and the rest; see its `PROTOCOL.md`.

## Long-session calibration

`evals/long/` is an unscored, unsealed calibration harness (eleven stages, `--resume`, off against delegate) that sizes a long-session fixture and finds out how cost and context growth behave; it applies no decision rule. See its `PROTOCOL.md`.

`evals/compare/run.py`'s seal check now reports `changed: repo:scripts/mitosis_generated.py` (and `new file: RESULTS.md`). That is expected for a closed experiment: the repository moved on after the seal, and the compare runs are finished. Do not reseal it to clear the message.

`evals/worker-effort/` (sealed) compares a sonnet worker at effort `low` and `medium` on the three `evals/compare/` tasks. `evals/report-limit/` (sealed) compares a worker report limit of 2,400 and 3,200 characters on four research briefs with fact checklists. Both dispatch one real `flash-worker` per run. See each `PROTOCOL.md` and `RESULTS.md`. `lookup` needs the exact standard library of its manifest: pass an unpacked Ubuntu python3.12 3.12.3-1ubuntu0.17 with `--stdlib-root` when the local one was updated.
