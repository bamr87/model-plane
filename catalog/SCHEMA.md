---
schema: '0.1'
coverage: listed
---

# SCHEMA — catalog

> The plane's data: the models that may be pulled, the profiles that say who uses which, and the recorded benchmark runs.

## Structure

| entry | kind | purpose | rules |
| --- | --- | --- | --- |
| `models.yml` | file | `fleet-hf-models/v1`: store, card, trust policy, runtimes, capabilities, sets, models, the Ollama library, frameworks | required |
| `profiles.yml` | file | `fleet-hf-profiles/v1`: stacks, benchmarks, specializations, one profile per fleet repo | required |
| `eval_runs.yml` | file | `fleet-hf-eval-runs/v1`: one row per recorded run | required, generated |

## Placement

- A model → `models.yml`; who uses it and how it is measured → `profiles.yml`.

## Forbidden

- Hand edits to `eval_runs.yml`: `model-plane eval … --run --record` is its only writer.
- A model without a 40-hex revision and a digest for every file.
