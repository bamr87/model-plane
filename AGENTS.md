# model-plane

The fleet's Hugging Face model plane: the model catalog, each repo's model profile, the eval stacks and benchmarks, the node's runtimes and the Hugging Face account. Read [README.md](README.md), then [docs/PLANE.md](docs/PLANE.md).

## Stack and commands

Python 3.12+ with PyYAML; `huggingface_hub` only for the account's Hub calls. No build.

```bash
bin/model-plane check                      # catalog + profiles + eval runs against their rules and the hub
bin/model-plane account check              # the account file
bin/model-plane preset --check             # infra/llama-models.ini is the catalog's
python3 tests/test_catalog.py && python3 tests/test_profiles.py && python3 tests/test_account.py
```

A change is done when all three suites pass, `check`, `account check` and `preset --check` are clean, and the nearest README.md and SCHEMA.md say what changed.

## Rules

- **Never print, log or commit a token.** Tokens live in the node's `.env` and at the account's `token_path`; code reads them, passes them to the Hub, and reports only the account's name and the token's role. A test holds this with a made-up token.
- **The store is written only by `pull --apply`.** Every runtime mounts it read-only and offline; nothing else downloads into it, and no token is ever kept under it.
- **Node steps wait for Amr's yes:** `pull --apply`, `load --apply`, `eval --run`, starting or restarting a runtime, and `account collections --apply` (a write to his Hugging Face account). Dry runs are free.
- **The code names no model and no publisher.** Every model comes from `catalog/models.yml`; tests enforce it.
- **Pins are commits and digests.** A new model needs its 40-hex revision and each file's size and digest from the Hub's API at that revision (`model-plane resolve` re-reads them). Pickle formats are refused; so are fine-tunes that strip refusals.
- **The catalog is not the allowlist** (hub constitution § 30.3): harness work needs the model in the hub's `ai_models.local` with its eval set green. A repo's own switch is that repo's pull request, held to its profile's gate.
- **`catalog/eval_runs.yml` and `account/collections.yml` are written by the tool**, never by hand.
- **Generated:** `infra/llama-models.ini` (`model-plane preset --write`).
- **Markdown** is one paragraph per line. Commits are Conventional Commits.

## The hub

This repository answers to bamr87/bamr87 (found at `$FLEET_HOME`, `../..` or `~/bamr87`): its registry, its `ai_models` pins, its ports and ADR 0033. Fleet conventions are the hub's AGENTS.md; the hub's constitution wins over this file.
