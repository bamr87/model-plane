---
schema: '0.1'
coverage: listed
---

# SCHEMA — account

> The Hugging Face account the plane acts as: its name, where the node keeps its token, and the collections it holds.

## Structure

| entry | kind | purpose | rules |
| --- | --- | --- | --- |
| `huggingface.yml` | file | `model-plane-hf-account/v1`: user, token_path, the tokens' variables and uses, collections, repos, gated | required |
| `collections.yml` | file | `model-plane-hf-collections/v1`: each specialization's collection slug on the Hub | generated |

## Placement

- A model repository the account will own → `huggingface.yml` `repos:`; a gated model whose terms it accepted → `gated:`.

## Forbidden

- A token or any part of one. `token_path` names where the node keeps it, outside this tree and outside the store.
- Hand edits to `collections.yml`: `model-plane account collections --apply` is its only writer.
