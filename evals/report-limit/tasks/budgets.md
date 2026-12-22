I need to know which guards our hook puts on the primary agent's own work. Please research `repo/scripts/mitosis_hook/`, starting with `handlers.py`, and report your findings with file:line citations. It runs on Claude, Codex and agy; point out differences.

Cover these aspects:

1. Fast-path mode: the possible modes, the default, and what can override it.
2. The direct-edit budget: its default size and variable, what counts as one unit, and when the count starts again on each platform.
3. Patches that touch several files: how they are counted, and what happens when one goes over the budget.
4. Files changed through Bash: how the hook learns about them, on which platforms, and what happens in each mode when they exceed the budget.
5. Test runs after edits: what triggers the guard and what does not.
6. Advice messages: how often they appear, and how they are delivered per platform.
7. Log and transcript reads: what is refused or exempt, which tools are covered, and how the fast-path mode affects this.
8. The circuit breaker: its threshold, default mode and what it can block, and how read-only commands affect the count.

Include environment variables and defaults. Where comments or docs disagree with the code, follow the code and say so. Read-only research: do not edit any file or use the web.
