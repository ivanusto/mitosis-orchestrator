Please find out how our plugin chooses each subagent's model and effort, and how it later checks what really ran. Research `repo/scripts/`, mainly `mitosis_hook/models.py`, `mitosis_hook/pin_verify.py`, `mitosis_hook/platforms/` and `mitosis-doctor.py`, and report your findings with file:line citations.

Cover these aspects:

1. Defaults: model and effort for scouts and workers on Claude and Codex.
2. Model overrides on Claude and Codex: which variables are read, which values are accepted, and what happens to the others.
3. agy: what scouts and workers get, which worker models can be selected, and what else the hook changes when one is.
4. Claude's built-in agents: how Explore and general-purpose are treated by default and under each setting.
5. Codex spawns: when the pin is written into the spawn arguments, and what it depends on otherwise.
6. Evidence: which sources show the model that really ran on Claude and on Codex, which source wins, and how a pinned child is told apart from one that inherited its parent's settings.
7. Mismatches: who is told, when, and how this differs between Claude and Codex.
8. Heartbeat and doctor: which results are counted, and what makes doctor warn.

Give concrete values, conditions and exceptions. Where comments or docs disagree with the code, follow the code and say so. Read-only research: do not edit any file or use the web.
