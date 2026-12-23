---
schema: '0.1'
coverage: listed
---

# SCHEMA — infra/hf

> The Hugging Face model plane's runtimes on an enrolled node: llama.cpp's server for every GGUF the catalog pins, speaches for speech on the CPU, and the hf-lab image for batch jobs and training (ADR 0033, constitution § 30).

## Conventions

- Not OpenTofu: `.github/workflows/infra.yml` validates only directories with `.tf` files and skips this one. A node gets these files by a deploy step (§ 10.5) until Ansible owns it (ADR 0003).
- What is served is `catalog/models.yml`, never these files: a model is added there, and `llama-models.ini` is regenerated from it (`model-plane preset --write`; `tests/test_catalog.py` fails a stale one).
- Every runtime binds the node's loopback only (§ 30.1), joins the `fleet` network under its own alias, reads the store read-only and runs with `HF_HUB_OFFLINE=1`. The one writer of the store is `model-plane pull --apply`.
- Images are pinned by digest and bumped on purpose; Python libraries in hf-lab are unpinned (docs/DEPENDENCIES.md), and torch is always the base image's ROCm build.

## Structure

| entry | kind | purpose | rules |
| --- | --- | --- | --- |
| `README.md` | file | What runs, the store, the hf CLI, the install and rollback steps, and sharing the card | required |
| `llama-server.container` | file | The Quadlet for llama.cpp's server in router mode: the pinned ROCm image, GPU devices, loopback port 11435, `fleet` network, the store read-only, the preset, and `--models-memory-margin`, which must equal the catalog's `gpu.headroom_gb` in MiB (a test holds them equal) | required |
| `llama-models.ini` | file | The router's preset, generated from the catalog by `model-plane preset --write`; never hand-edited | required |
| `speaches.container` | file | The Quadlet for speaches on the CPU: loopback port 11436, `fleet` network, the store as its Hub cache, read-only | required |
| `hf-lab.Containerfile` | file | The ROCm PyTorch image with the Hugging Face libraries, offline, for batch jobs and adapter training | required |
| `hf-lab.requirements.txt` | file | hf-lab's libraries, unpinned; torch deliberately absent | required |

## Placement

- A new model → `catalog/models.yml` (its repo, revision, files and digests, runtime, sets, consumers), then `model-plane preset --write` when it runs on llama.cpp's server.
- A new runtime on the node → its Quadlet here, its row in the catalog's `runtimes:`, and its port in the hub's `_data/ports.yml` `nodes.x870e`.
- A library for hf-lab → `hf-lab.requirements.txt`, and its row in the catalog's `frameworks:`.
- Anything unrouted → propose an entry in this table first, then create it.

## Forbidden

- No model weights, caches or tokens: the store is on the node, and `HF_TOKEN` (when a gated model needs it) lives only in the node's `.env`.
- No port bound beyond loopback, and no runtime that downloads at serve time.
- No pickle weights (`*.pt`, `*.pth`, `*.ckpt`, `pytorch_model*.bin`): the catalog's trust policy refuses them.
