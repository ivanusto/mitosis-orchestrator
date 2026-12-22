We are about to rely on the cost report for budget decisions, and I need to know how it turns Claude Code transcripts into dollars. Please research `repo/scripts/mitosis-cost-report.py` and whatever it loads, and report your findings with file:line citations.

Cover these aspects:

1. Cache writes: which rate applies to the primary and which to subagents.
2. Repeated records: how they are de-duplicated, which record's usage is kept, and whether the session and fleet views identify duplicates the same way.
3. The long-prompt surcharge: which models it affects, what triggers it, how prompt length is measured and what it costs.
4. Fast mode: how it is detected, what it costs, and what happens when a request also gets the long-prompt surcharge.
5. Model names: how a name in a transcript is matched to a price, including short names and ids that are not listed exactly.
6. Models without a price: what happens to their tokens, their cost and the output.
7. The savings figure: what is compared with what, and how the reference model is chosen.
8. Date filters: when they can be used, and what they are applied to.

Give concrete values, conditions and exceptions. Where comments or docs disagree with the code, follow the code and say so. Read-only research: do not edit any file or use the web.
