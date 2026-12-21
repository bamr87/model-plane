---
schema: '0.1'
coverage: listed
---

# SCHEMA — model_plane

> The package `bin/model-plane` runs.

## Structure

| entry | kind | purpose | rules |
| --- | --- | --- | --- |
| `__init__.py` | file | The package | required |
| `__main__.py` | file | The command line: `account …` to account.py, the rest to catalog.py | required |
| `catalog.py` | file | The supply side: read, validate, status, plan, pull, verify, resolve, preset | required |
| `profiles.py` | file | The demand side: profiles, specializations, load, eval, env | required |
| `account.py` | file | The Hugging Face account: whoami, login, collections | required |
| `fleet.py` | file | The hub this repository answers to: its registry and pins | required |
| `yamlio.py` | file | The hub's cached YAML reader, vendored | required |
| `SCHEMA.md` | file | This file | required |

## Placement

- A new concern of the plane → a module here, its tests in `tests/`.

## Forbidden

- A model id or publisher written in code.
- Printing or logging a token.
