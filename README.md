# model-plane

> The fleet's Hugging Face model plane: which open-weight models the bamr87 fleet uses, pinned by commit and digest; which model each repo loads for each role and the benchmarks that chose it; the runtimes that serve them on the x870e node ("xe"); and the Hugging Face account the plane acts as.

It began in the hub (bamr87/bamr87#1405, ADR 0033) and moved here on 2026-12-21, so the models can be configured, stored and measured for every repo from one place. The operator's page is [docs/PLANE.md](docs/PLANE.md).

## What is here

| Path | What it holds |
| --- | --- |
| [`catalog/models.yml`](catalog/models.yml) | The supply side: every model the plane may pull, its repository, commit and each file's digest, the runtime that serves it, the trust policy (no pickle, trusted publishers, permissive licences), the store and the card |
| [`catalog/profiles.yml`](catalog/profiles.yml) | The demand side: the eval stacks, the benchmarks, ten specializations (legal, finance, documents, speech, retrieval, code, privacy, forecasting, media, assistant), and one profile per fleet repo: its model per role, the candidates, its variables and the benchmark a switch is held to |
| [`catalog/eval_runs.yml`](catalog/eval_runs.yml) | Every recorded benchmark run; written only by `model-plane eval … --run --record` |
| [`account/huggingface.yml`](account/huggingface.yml) | The Hugging Face account: its name, where the node keeps its token (never here), and the collections it holds, one per specialization |
| [`src/model_plane/`](src/model_plane/) | The code: the catalog, the profiles, the account, the hub it answers to |
| [`infra/`](infra/README.md) | The node's runtimes: llama.cpp's server and speaches as Quadlets, the generated router preset, the hf-lab image |
| [`tools/eval_mteb.py`](tools/eval_mteb.py) | The MTEB stack's runner, run with the node's evals venv |
| [`tests/`](tests/) | Offline tests, a fake Hub and made-up models: the code names no model and no publisher |

## Commands

```bash
bin/model-plane                                   # what is in the store, what is served, what fits
bin/model-plane check                             # the catalog and the profiles against their rules and the hub
bin/model-plane plan --set core                   # what a pull would fetch; `pull … --apply` does it (a node step)
bin/model-plane profile law-ai                    # a repo's models by role: on disk, served, scored
bin/model-plane specialization legal              # a domain's roles, candidates, benchmarks, models considered
bin/model-plane load law-ai --candidates          # import into Ollama and load on the servers; --apply does it
bin/model-plane eval law-ai --role embed          # the benchmark commands; --run runs them, --record keeps them
bin/model-plane env law-ai --from fleet           # the variables a repo sets
bin/model-plane account whoami                    # the account, from the kept token (never prints it)
bin/model-plane account collections               # one Hub collection per specialization; --apply writes them
python3 tests/test_catalog.py && python3 tests/test_profiles.py && python3 tests/test_account.py
```

`bin/model-plane` runs on `$MODEL_PLANE_PYTHON`, else the node's hf venv (`/mnt/fast/llm/venvs/hf`, which has `huggingface_hub`), else `python3`. Everything but the account's Hub calls needs only PyYAML.

## The Hugging Face account

The plane acts as one Hugging Face account. Its name lives in `account/huggingface.yml`; its tokens never enter this repository, the hub or the model store. The node keeps them in its `.env` (`HF_TOKEN` for reads, `HF_TOKEN_WRITE` for the collections), and logging in checks one and keeps it at `~/.config/model-plane/hf/token` (mode 600):

```bash
set -a; . ~/bamr87/.env; set +a; bin/model-plane account login --record   # prints the account and the token's role, never the token
```

From then on a pull runs as the account (`HF_TOKEN_PATH` in its commands: the account's rate limit, and gated models once their terms are accepted), and `account collections --apply` keeps one private collection per specialization on the Hub, each model with its roles and its pin. The ten were created on 2026-12-21; [`account/collections.yml`](account/collections.yml) records each one's slug, and a second `--apply` changes nothing unless the profiles do.

## Where it runs

On the x870e node: the store is `/var/mnt/llm/models/hf` (the Hub's cache layout, written only by `pull --apply`), eval output is `/var/mnt/llm/evals`, the hf and evals venvs are under `/mnt/fast/llm/venvs/`, and the runtimes listen on loopback (`127.0.0.1:11435` llama.cpp, `:11436` speaches, beside Ollama on `:11434`). Every step that changes the node (a pull, a load, a runtime started or restarted) is a deploy step that waits for Amr's yes (the hub's constitution § 10.5, § 30.1).

## The hub

This repository answers to the bamr87 hub. The hub holds what the plane is held to: the registry of fleet repos (`_data/projects.yml`), the allowlist and the local pins (`_data/fleet.yml` `ai_models`, constitution § 30.3: a catalog model runs harness work only when pinned there with its eval set green), the node's ports, and ADR 0033. `src/model_plane/fleet.py` finds the hub at `$FLEET_HOME`, then `../..` (this repository checked out as `projects/model-plane`), then `~/bamr87`, and `check` validates against it.

Until the hub registers this repository as a submodule, the hub's own copy (`_data/hf_*.yml`, `tools/fleetcore/hf*.py`, `infra/hf/`, `tools/dash hf`) is what `main` runs. The cutover is one hub pull request: register `projects/model-plane`, make `tools/dash hf` call `bin/model-plane`, and remove the hub's copies, keeping ADR 0033, the ports and the allowlist there.

## License

[MIT](LICENSE)
