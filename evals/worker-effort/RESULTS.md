# Results: does the sonnet worker need effort medium?

Run under `PROTOCOL.md` (sealed in `SEAL.json`, seed 20261222) on 2026-12-22. Plugin commit `f2062f8`, Claude Code 2.1.354, worker `claude-sonnet-5-6`, primary `claude-opus-5-6` at `medium`, one machine. 36 scored runs, none invalid. 10.78 USD including calibration. Costs, passes and pairs were recounted from the raw result events by a separate script and agree.

| task | effort | passed | median worker USD | median output tokens | median wall |
| :--- | :--- | ---: | ---: | ---: | ---: |
| `fix` | low | 6 of 6 | 0.1585 | 3,532 | 34 s |
| `fix` | medium | 6 of 6 | 0.1450 | 3,328 | 31 s |
| `lookup` | low | 6 of 6 | 0.1808 | 8,908 | 62 s |
| `lookup` | medium | 6 of 6 | 0.2016 | 9,535 | 67 s |
| `ops` | low | 6 of 6 | 0.0572 | 2,915 | 24 s |
| `ops` | medium | 6 of 6 | 0.0644 | 3,342 | 25 s |

**Outcome under the sealed rule: INCONCLUSIVE.** Low was cheaper in 13 of 18 pairs, but its median worker cost was 108% of medium's, and the rule asks for at most 85%. That median mixes three tasks of different size. Summed over the 18 pairs, low cost 97% of medium, which is not close to the threshold either.

Both arms answered all 30 lookup questions in every run, every first report passed the validator, and no report said COMPLETED on a failed task.

## Action

`flash-worker` stays at `medium`.

## What this does not show

- Both arms passed everything, so the tasks do not separate them on quality. Nothing here says that low is as good on harder work.
- The tasks are short (4 to 10 API calls). Most of the cost is reading, which effort hardly changes. Long runs with more thinking may differ.
- No comparison with Sonnet 5.5 was run.
