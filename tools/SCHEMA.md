---
schema: '0.1'
coverage: listed
---

# SCHEMA — tools

> Runners for the eval stacks, run with the node's evals venv (`/mnt/fast/llm/venvs/evals`), not the package's Python.

## Structure

| entry | kind | purpose | rules |
| --- | --- | --- | --- |
| `eval_mteb.py` | file | The `mteb` stack: one embedder, through a server or from the store, on MTEB tasks | required |
