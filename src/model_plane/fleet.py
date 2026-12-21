"""The fleet this repository serves: the bamr87 hub checkout it answers to.

The model plane's own files live here (catalog/, infra/, tools/); what it is
held to lives in the hub: the registry of fleet repos (`_data/projects.yml`),
the hub's name and the local model pins of `ai_models` (`_data/fleet.yml`,
constitution § 30.3). Found, in order, at:

  $FLEET_HOME                         an explicit hub checkout
  <this repo>/../..                   this repo checked out as projects/model-plane
  ~/bamr87                            the node's hub checkout

No hub found means nothing to check against: validate() then skips the
registry and pin rules instead of failing them.
"""
from __future__ import annotations

import os
from pathlib import Path

import yaml

REGISTRY = Path("_data") / "projects.yml"
SETTINGS = Path("_data") / "fleet.yml"


def is_hub(path: Path | None) -> bool:
    return bool(path) and (Path(path) / SETTINGS).is_file()


def hub_root(root: Path | None = None) -> Path | None:
    """The hub checkout, or None when there is none to find."""
    tries = []
    if os.environ.get("FLEET_HOME"):
        tries.append(Path(os.environ["FLEET_HOME"]).expanduser())
    if root is not None:
        tries.append(Path(root).resolve().parents[1] if len(Path(root).resolve().parents) > 1 else Path(root))
    tries.append(Path("~/bamr87").expanduser())
    return next((p for p in tries if is_hub(p)), None)


def _yaml(path: Path):
    try:
        with open(path, encoding="utf-8") as fh:
            return yaml.safe_load(fh)
    except OSError:
        return None


def context(hub: Path | None) -> dict:
    """The registry's repos, the hub's own name and its local pins. Empty when
    there is no hub: every rule that needs one is then skipped."""
    if not is_hub(hub):
        return {"repos": set(), "hub": None, "pins": set(), "root": None}
    hub = Path(hub)
    slugs = {str(r.get("slug") or r.get("name")) for r in (_yaml(hub / REGISTRY) or []) if isinstance(r, dict)}
    s = _yaml(hub / SETTINGS) or {}
    name = str(((s.get("hub") or {}).get("repo") or "")).split("/")[-1] or None
    pins = set((((s.get("ai_models") or {}).get("local")) or {}).keys())
    return {"repos": slugs | ({name} if name else set()), "hub": name, "pins": pins, "root": str(hub)}
