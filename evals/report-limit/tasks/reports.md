I want to know how our hook enforces the subagent report format before we change anything there. Please research `repo/scripts/mitosis_hook/`, mainly `report.py`, `handlers.py` and `platforms/`, and report your findings with file:line citations. It runs on three platforms: Claude, Codex and agy.

Cover these aspects:

1. Size: the maximum for each kind of subagent, and what does and does not count toward it.
2. Structure: the required lines, their allowed values, and how text or code fences around the report are treated.
3. Extra requirements when a subagent reports that it was blocked or failed, and who they apply to.
4. An invalid report: what each platform does about it, at which hook event, and how often for one subagent.
5. Scope: which subagents are checked on Claude and on Codex, and which are left alone.
6. Switches: which environment variables turn the send-back off on Claude and on Codex, including how the names are resolved on each.
7. Record keeping: what is stored about a rejected report, and how a report that is rejected and then fixed is counted.

Give concrete values and conditions. Where comments or docs disagree with the code, follow the code and say so. Read-only research: do not edit any file or use the web.
