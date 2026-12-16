# Playbooks

One file per income combination, loaded by the `tax-filing` skill when the facts contain it.
Each names the schedules and cages that apply, the certificates to collect, and the mistakes
the official guide warns about. Citations read `[<PDF file stem> p.<page> "<quote>"]`; cages
read `Cage <id>` as in `data/forms/2025-2026/field_map.json`. `tests/test_playbooks.py`
checks both.
