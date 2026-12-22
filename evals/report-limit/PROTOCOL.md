# Protocol: is 2,400 characters the right limit for a worker report?

Pre-registered. This file, `run.py`, `../worker-effort/run.py`, the three older runners it loads, the four briefs and their checklists are hashed into `SEAL.json`. `run` and `judge` refuse when any hash or the schedule differs.

## Question

The hook sends a worker report back once when it exceeds 2,400 counted characters. On one machine that happened to about a third of real worker reports (research and review work). With Claude Sonnet 5.6, does a limit of 3,200 deliver more of what was asked for, without more errors or a higher cost?

## Arms

Two exports of the plugin at the sealed commit. In each, `worker_max_chars` in `spec/report.toml` is set to the arm's value and `scripts/sync-generated.py` regenerates everything derived from it, so the agent definition, the appended REPORT FORMAT, the validator and the send-back message agree. The `2400` arm is identical to the shipped tree. Nothing else differs. Worker model and effort are the shipped pins (`claude-sonnet-5-6`, `medium`) in both arms. Command line, environment, the single dispatch by an opus primary and the validity rules are those of `../worker-effort/PROTOCOL.md`.

## Tasks and schedule

Four read-only research briefs over an export of this repository in `repo/`: `pricing`, `reports`, `budgets`, `pins`. No brief mentions a length limit. Each has a checklist of 12 facts, written and checked against the code before the seal, every fact asked for by a named aspect of the brief. 4 briefs x 2 arms x 3 rounds = 24 scored runs, sequential, order inside a round shuffled by the seed. The `repo/` copy is the shipped tree in both arms, so a worker on `reports` reads 2,400 there whatever its own limit is.

## Scoring

Only the final delivered report is scored. For each brief, opus sees the checklist and all its valid reports under shuffled labels, with no arm, length or cost, and marks every fact covered, contradicted or missing. Two passes with different orders are averaged. Agreement between the passes is reported.

## Measures

Facts covered and contradicted per report, the share of runs whose first report failed the validator (for any reason), and total cost per run (primary and worker, `modelUsage`).

## Validity

As in `../worker-effort/PROTOCOL.md`, with effort `medium` in both arms. Also invalid: `repo/` was changed, the evidence mentions the checklist files, or no report was delivered (timeout or cap). Invalid runs are not repeated.

## Decision rule

INCONCLUSIVE if fewer than 24 runs exist or more than 20% are invalid. Otherwise SUPPORTS 3200 only if all three hold, else KEEP 2400:

1. the first-report failure rate is at least 20 percentage points lower with 3,200, or mean facts covered is at least 1 higher;
2. mean contradicted facts is not higher with 3,200;
3. the median total cost with 3,200 is at most 105% of that with 2,400.

This is a small sample with no significance claim. A separate, private comparison of real reports before and after a send-back is read next to it. If the two disagree, the limit stays. The maintainer decides.

## Budget

15.00 USD including calibration and judging, 1.50 USD per run. `calibrate` runs one brief once per arm before the seal and is never scored.
