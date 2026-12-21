---
schema: '0.1'
coverage: listed
---

# SCHEMA — model-plane

> The fleet's Hugging Face model plane: what models exist and are trusted, who uses which for what, how each choice is measured, where they run, and the account the plane acts as.

## Conventions

- Data is YAML under `catalog/` and `account/`; code is the `model_plane` package under `src/`; the command is `bin/model-plane`.
- The code names no model and no publisher: every one comes from `catalog/models.yml`.
- No token, eval output or weights are ever committed: tokens live in the node's `.env` and at the account's `token_path`, weights in the node's store, eval output under `/var/mnt/llm/evals`.

## Structure

| entry | kind | purpose | rules |
| --- | --- | --- | --- |
| `catalog/` | dir | The models, the profiles and the recorded runs | required |
| `account/` | dir | The Hugging Face account the plane acts as | required |
| `src/` | dir | The `model_plane` package | required |
| `bin/` | dir | The command line | required |
| `infra/` | dir | The node's runtimes (Quadlets, the router preset, the hf-lab image) | required |
| `tools/` | dir | Runners for the eval stacks, run with the node's evals venv | |
| `tests/` | dir | Offline tests | required |
| `docs/` | dir | The operator's page | required |
| `.github/` | dir | CI | |
| `README.md` | file | What this is and how to use it | required |
| `AGENTS.md` | file | How an agent works here | required |
| `CLAUDE.md` | file | Imports AGENTS.md | required |
| `SCHEMA.md` | file | This file | required |
| `LICENSE` | file | MIT | required |
| `pyproject.toml` | file | The package; dependencies unpinned | required |
| `.editorconfig` | file | The fleet's editor settings | |
| `.gitignore` | file | What never enters the repository | |

## Placement

- A new model → `catalog/models.yml` `models:`; a new profile, specialization, benchmark or stack → `catalog/profiles.yml`.
- A new runtime → its Quadlet in `infra/` and its row in `catalog/models.yml` `runtimes:`.
- A new runner for an eval stack → `tools/`.
- Anything unrouted → propose an entry in this table first, then create it.

## Forbidden

- A token, a password or any `.env` content, anywhere in the tree.
- Model weights, datasets or eval output.
- Hand edits to `catalog/eval_runs.yml`, `account/collections.yml` or `infra/llama-models.ini`.
