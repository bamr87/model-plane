---
schema: '0.1'
coverage: listed
---

# SCHEMA — src

> The `model_plane` package.

## Structure

| entry | kind | purpose | rules |
| --- | --- | --- | --- |
| `model_plane/` | dir | The package: the catalog, the profiles, the account, the hub | required |

## Placement

- A new concern of the plane → a module here, its tests in `tests/`.

## Forbidden

- A model id or publisher written in code.
- Printing or logging a token.
