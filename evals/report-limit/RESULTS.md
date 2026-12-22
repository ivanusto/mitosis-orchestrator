# Results: is 2,400 characters the right limit for a worker report?

Run under `PROTOCOL.md` (sealed in `SEAL.json`, seed 20261223) on 2026-12-22. Plugin commit `f2062f8`, Claude Code 2.1.354, worker `claude-sonnet-5-6` at `medium`, primary and judge `claude-opus-5-6`, one machine. 24 scored runs, none invalid. 12.93 USD including calibration and judging. Costs and scores were recounted from the raw files by a separate script and agree.

| limit | runs | first report sent back | final report still too long | facts covered (of 12) | contradicted | mean final length | median total USD |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2,400 | 12 | 4 (33%) | 1 | 11.58 | 0 | 2,229 | 0.4702 |
| 3,200 | 12 | 2 (17%) | 2 | 11.75 | 0 | 2,772 | 0.4540 |

The two judge passes agreed on every verdict.

**Outcome under the sealed rule: KEEP 2400.** Failures fell by 16.7 points (20 needed) and coverage rose by 0.17 facts (1 needed). The error and cost conditions held.

## Next to it: real reports before and after a send-back

Twelve real worker reports from one machine (2026-12-13 to 2026-12-21, all Sonnet 5.5) were sent back for length and rewritten. A judge that did not know which version came first compared them. Eleven of the twelve rewrites lost at least one item it classed as able to change the reader's decision, 49 in total, most of them caveats and source warnings. A stricter second reading kept about 30. The rewrites were 790 characters shorter on average and cost about 0.024 USD each.

The two sources disagree, so by the protocol the limit stays. They also differ in model (5.5 against 5.6) and in material (open web research against a closed code base).

## Action

`worker_max_chars` stays at 2,400.

## What this does not show

- Coverage is near the ceiling in both arms (11 or 12 of 12 in every run), so the checklists could hardly show a gain. They test whether the asked-for facts arrive, not whether caveats survive.
- With 12 runs per arm, 2 against 4 send-backs is not a reliable difference.
- Workers wrote longer reports when allowed to, and two of twelve still passed 3,200. A higher limit moves the overflow rather than removing it.
- Three of the four reports sent back at 2,400 were over by less than 10%. One went from 2,413 to 2,403 characters and still failed. A tolerance before the send-back was not tested.
