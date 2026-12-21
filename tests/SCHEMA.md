---
schema: '0.1'
coverage: listed
---

# SCHEMA — tests

> Offline tests: made-up models, a fake Hub, temporary checkouts. No download, no model, no network.

## Structure

| entry | kind | purpose | rules |
| --- | --- | --- | --- |
| `test_catalog.py` | file | catalog.py, and the committed catalog held sound | required |
| `test_profiles.py` | file | profiles.py, and the committed profiles held sound | required |
| `test_account.py` | file | account.py: the token never printed, kept 0600, collections planned and synced | required |

## Forbidden

- A real token, a call to the Hub, or a test that needs the node.
