#!/usr/bin/env python3
"""The Hugging Face account the model plane acts as (account/huggingface.yml).

  load()            the account file, parsed
  validate()        the file against its rules
  token()           the token for a purpose, from the environment or token_path;
                    never printed, never written anywhere but token_path
  whoami()          who a token is and what it may do, without the token
  login()           check a token from the environment and keep it at token_path
  collections_plan()  one collection per specialization: title, description,
                    and each candidate at the repository the plane pins, with a note
  collections_sync()  the plan applied on the Hub: create, add, re-note; writes
                    account/collections.yml (the slugs), never deletes an item
                    unless asked to prune

What reaches outside the process: `whoami`, `login` and `collections --apply`
call the Hub's API with the account's token; `collections` without --apply reads
files only. huggingface_hub is imported only by those calls, so the rest runs
on any Python with PyYAML.

    model-plane account [whoami|login|collections] …
"""
from __future__ import annotations

import argparse
import json
import os
import stat
import sys
from pathlib import Path
from typing import Any

import yaml

from . import catalog as hfmodels
from . import profiles as hfprofiles

ACCOUNT = Path("account") / "huggingface.yml"
STATE = Path("account") / "collections.yml"
SCHEMA = "model-plane-hf-account/v1"
STATE_SCHEMA = "model-plane-hf-collections/v1"
# The Hub's limits on a collection (its API refuses longer ones).
TITLE_MAX, DESCRIPTION_MAX, NOTE_MAX = 60, 150, 500
READ_ENVS = ("HF_TOKEN", "HUGGING_FACE_HUB_TOKEN")
WRITE_ENVS = ("HF_TOKEN_WRITE", "HF_TOKEN", "HUGGING_FACE_HUB_TOKEN")


class AccountError(Exception):
    """The account file is unsound, or the Hub refused what was asked."""


# --------------------------------------------------------------------------- #
# Reading
# --------------------------------------------------------------------------- #
def load(root: Path) -> dict:
    path = Path(root) / ACCOUNT
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise AccountError(f"{ACCOUNT} cannot be read ({exc})") from exc
    if not isinstance(doc, dict):
        raise AccountError(f"{ACCOUNT} is not a mapping")
    return doc


def validate(acct: dict, prof: dict | None = None, cat: dict | None = None) -> list[str]:
    out: list[str] = []
    if acct.get("schema") != SCHEMA:
        out.append(f"schema must be {SCHEMA} (got {acct.get('schema')!r})")
    if not acct.get("token_path"):
        out.append("token_path is missing")
    elif cat is not None:
        store = hfmodels.hf_home(cat).resolve()
        if token_path(acct).resolve().is_relative_to(store):
            out.append(f"token_path is under the model store ({store}), which every runtime mounts")
    for i, t in enumerate(acct.get("tokens") or []):
        if not str((t or {}).get("env") or "").isidentifier():
            out.append(f"tokens[{i}]: env must name a variable")
        if (t or {}).get("needs") not in ("read", "write"):
            out.append(f"tokens[{i}]: needs must be read or write")
    col = acct.get("collections") or {}
    if not any(ph in str(col.get("title") or "") for ph in ("{title}", "{short}")):
        out.append("collections.title must use {title} or {short}")
    if prof is not None:
        known = set((prof.get("specializations") or {}).keys())
        for name in col.get("only") or []:
            if name not in known:
                out.append(f"collections.only names {name!r}, which is not a specialization")
    for section in ("repos", "gated"):
        if not isinstance(acct.get(section) or [], list):
            out.append(f"{section} must be a list")
    return out


def token_path(acct: dict) -> Path:
    return Path(str(acct.get("token_path") or "~/.config/model-plane/hf/token")).expanduser()


def token(acct: dict, *, write: bool = False, env: dict | None = None) -> str | None:
    """The token for a read or a write: the first variable set, else the kept one."""
    env = os.environ if env is None else env
    for name in WRITE_ENVS if write else READ_ENVS:
        if env.get(name):
            return env[name]
    p = token_path(acct)
    if p.is_file():
        return p.read_text(encoding="utf-8").strip() or None
    return None


def _hub():
    try:
        import huggingface_hub  # noqa: PLC0415 - only the calls that reach the Hub need it
    except ImportError as exc:
        raise AccountError("huggingface_hub is not installed here; run with the node's hf venv "
                           "(/mnt/fast/llm/venvs/hf/bin/python), or set MODEL_PLANE_PYTHON") from exc
    return huggingface_hub


# --------------------------------------------------------------------------- #
# Who
# --------------------------------------------------------------------------- #
def who(info: dict) -> dict:
    """What whoami says, without anything secret: the name, the organizations, and
    the token's own name and role."""
    auth = ((info.get("auth") or {}).get("accessToken") or {})
    return {"user": info.get("name"), "fullname": info.get("fullname"),
            "orgs": sorted(str(o.get("name")) for o in info.get("orgs") or []),
            "token_name": auth.get("displayName"), "role": auth.get("role")}


def whoami(acct: dict, *, api: Any = None, write: bool = False) -> dict:
    tok = token(acct, write=write)
    if not tok:
        raise AccountError("no token: set HF_TOKEN in the node's .env and run `model-plane account login`")
    api = api or _hub()
    try:
        info = api.whoami(token=tok)
    except Exception as exc:  # noqa: BLE001 - the Hub's errors carry no token; report and stop
        raise AccountError(f"the Hub refused the token ({type(exc).__name__})") from exc
    return who(info)


def login(root: Path, acct: dict, *, env_name: str = "HF_TOKEN", record: bool = False, api: Any = None,
          env: dict | None = None) -> dict:
    """Check the token in `env_name` and keep it at token_path (0600). With record,
    write the account's name into account/huggingface.yml."""
    env = os.environ if env is None else env
    tok = env.get(env_name)
    if not tok:
        raise AccountError(f"${env_name} is not set: load the node's .env first (set -a; . ~/bamr87/.env; set +a)")
    api = api or _hub()
    try:
        info = who(api.whoami(token=tok))
    except Exception as exc:  # noqa: BLE001
        raise AccountError(f"the Hub refused ${env_name} ({type(exc).__name__})") from exc
    if acct.get("user") and info["user"] != acct["user"]:
        raise AccountError(f"${env_name} belongs to {info['user']}, not {acct['user']} (account/huggingface.yml user)")
    p = token_path(acct)
    p.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(p.parent, stat.S_IRWXU)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(tok)
    os.chmod(p, 0o600)
    if record and not acct.get("user"):
        path = Path(root) / ACCOUNT
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace("\nuser: null\n", f"\nuser: {info['user']}\n", 1), encoding="utf-8")
    return {**info, "kept": str(p)}


# --------------------------------------------------------------------------- #
# Collections
# --------------------------------------------------------------------------- #
def _cut(s: str, n: int) -> str:
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def collections_plan(root: Path) -> dict:
    """One collection per specialization: each candidate model at the repository the
    plane pins (an Ollama tag by its hf_twin), with the roles it is a candidate for."""
    root = Path(root)
    acct, cat, prof = load(root), hfmodels.load(root), hfprofiles.load(root)
    col = acct.get("collections") or {}
    only = set(col.get("only") or [])
    out = []
    for name, spec in (prof.get("specializations") or {}).items():
        if only and name not in only:
            continue
        spec = spec or {}
        items: dict[str, dict] = {}
        for role, row in (spec.get("roles") or {}).items():
            for cand in (row or {}).get("candidates") or []:
                r = hfprofiles.ref(cat, str(cand))
                if not r or not r.get("repo"):
                    continue
                item = items.setdefault(str(r["repo"]), {"repo": str(r["repo"]), "models": [], "roles": [], "why": ""})
                if r["name"] not in item["models"]:
                    item["models"].append(r["name"])
                if role not in item["roles"]:
                    item["roles"].append(role)
                if not item["why"]:
                    m = hfmodels.models(cat).get(r["name"]) or {}
                    lib = (cat.get("ollama_library") or {}).get(r["name"]) or {}
                    item["why"] = str(m.get("why") or lib.get("note") or "")
                    item["pin"] = str(r.get("revision") or "")[:12] if r["kind"] == "hub" else "Ollama " + str(r["revision"])[:19]
        rows = []
        for it in items.values():
            note = f"{', '.join(it['roles'])} · pinned {it['pin']} · {it['why']}"
            rows.append({"repo": it["repo"], "models": it["models"], "roles": it["roles"], "note": _cut(note, NOTE_MAX)})
        out.append({"specialization": name,
                    "title": _cut(str(col.get("title") or "{short}").replace("{title}", str(spec.get("title") or name))
                                  .replace("{short}", str(spec.get("title") or name).split(" — ")[0]), TITLE_MAX),
                    "description": _cut(str(spec.get("why") or spec.get("title") or name), DESCRIPTION_MAX),
                    "private": bool(col.get("private", True)), "items": rows})
    return {"user": acct.get("user"), "collections": out}


def load_state(root: Path) -> dict:
    p = Path(root) / STATE
    if not p.exists():
        return {}
    doc = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    return {str(k): str(v) for k, v in (doc.get("collections") or {}).items()}


def write_state(root: Path, slugs: dict[str, str]) -> None:
    lines = ["# account/collections.yml — the Hub's slug of each specialization's collection.",
             "# Written only by `model-plane account collections --apply`.",
             f"schema: {STATE_SCHEMA}", "collections:"]
    lines += [f"  {k}: {v}" for k, v in sorted(slugs.items())] or ["  {}"]
    (Path(root) / STATE).write_text("\n".join(lines) + "\n", encoding="utf-8")


def collections_sync(root: Path, plan: dict, *, api: Any = None, prune: bool = False) -> dict:
    """Apply a plan on the Hub with the write token. Creates a collection that is
    missing, adds the items it lacks, re-notes those whose note changed; deletes an
    item only with prune. Returns what it did, never the token."""
    root = Path(root)
    acct = load(root)
    tok = token(acct, write=True)
    if not tok:
        raise AccountError("no write token: set HF_TOKEN_WRITE (or HF_TOKEN with write access) and log in")
    api = api or _hub()
    me = who(api.whoami(token=tok))
    if me["role"] == "read":
        raise AccountError(f"the token of {me['user']} is read-only; collections need write access")
    if acct.get("user") and me["user"] != acct["user"]:
        raise AccountError(f"the token belongs to {me['user']}, not {acct['user']} (account/huggingface.yml user)")
    slugs = load_state(root)
    done = []
    for c in plan["collections"]:
        slug = slugs.get(c["specialization"])
        if slug is None:
            coll = api.create_collection(c["title"], namespace=me["user"], description=c["description"],
                                         private=c["private"], exists_ok=True, token=tok)
            slug = coll.slug
            action = "created"
        else:
            coll = api.get_collection(slug, token=tok)
            action = "kept"
            if coll.title != c["title"] or (coll.description or "") != c["description"]:
                api.update_collection_metadata(slug, title=c["title"], description=c["description"], token=tok)
                action = "updated"
        have = {it.item_id: it for it in (coll.items or []) if it.item_type == "model"}
        added, renoted, removed = [], [], []
        for it in c["items"]:
            cur = have.get(it["repo"])
            if cur is None:
                api.add_collection_item(slug, it["repo"], "model", note=it["note"], exists_ok=True, token=tok)
                added.append(it["repo"])
            elif (getattr(cur, "note", None) or "") != it["note"]:
                api.update_collection_item(slug, cur.item_object_id, note=it["note"], token=tok)
                renoted.append(it["repo"])
        if prune:
            want = {it["repo"] for it in c["items"]}
            for repo_id, cur in have.items():
                if repo_id not in want:
                    api.delete_collection_item(slug, cur.item_object_id, missing_ok=True, token=tok)
                    removed.append(repo_id)
        slugs[c["specialization"]] = slug
        done.append({"specialization": c["specialization"], "slug": slug, "action": action,
                     "added": added, "renoted": renoted, "removed": removed})
    write_state(root, slugs)
    return {"user": me["user"], "collections": done}


# --------------------------------------------------------------------------- #
# Text and CLI
# --------------------------------------------------------------------------- #
def who_text(w: dict) -> str:
    orgs = ", ".join(w.get("orgs") or []) or "none"
    return (f"user {w['user']} ({w.get('fullname') or '-'}) · orgs: {orgs} · "
            f"token {w.get('token_name') or '-'} ({w.get('role') or '?'})")


def plan_text(plan: dict) -> str:
    out = [f"account: {plan['user'] or '(not recorded: `model-plane account login --record`)'}"]
    for c in plan["collections"]:
        out.append("")
        out.append(f"{c['title']}  [{c['specialization']}, {'private' if c['private'] else 'PUBLIC'}, {len(c['items'])} model(s)]")
        out.append(f"  {c['description']}")
        for it in c["items"]:
            out.append(f"  - {it['repo']:<48} {', '.join(it['roles'])}")
    out += ["", "dry run. `model-plane account collections --apply` creates or updates them (writes to the account)."]
    return "\n".join(out)


def main(argv: list[str] | None = None, *, root: Path | None = None) -> int:
    ap = argparse.ArgumentParser(prog="model-plane account", description="The Hugging Face account the plane acts as.")
    ap.add_argument("--root", default=str(root or hfmodels.ROOT))
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("check", help="validate account/huggingface.yml")
    w = sub.add_parser("whoami", help="who the token is and what it may do (never the token)")
    w.add_argument("--write", action="store_true", help="the write token's identity")
    w.add_argument("--json", action="store_true")
    li = sub.add_parser("login", help="check a token from the environment and keep it at token_path (0600)")
    li.add_argument("--env", default="HF_TOKEN", help="the variable that holds it (default HF_TOKEN)")
    li.add_argument("--record", action="store_true", help="write the account's name into account/huggingface.yml")
    co = sub.add_parser("collections", help="one collection per specialization; --apply writes them to the Hub")
    co.add_argument("--apply", action="store_true")
    co.add_argument("--prune", action="store_true", help="with --apply: remove items no longer planned")
    co.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    r = Path(a.root).expanduser()
    try:
        acct = load(r)
        if a.cmd in (None, "check"):
            problems = validate(acct, hfprofiles.load(r), hfmodels.load(r))
            print("\n".join(problems) if problems else f"{ACCOUNT}: sound")
            return 1 if problems else 0
        if a.cmd == "whoami":
            info = whoami(acct, write=a.write)
            print(json.dumps(info, indent=2) if a.json else who_text(info))
            return 0
        if a.cmd == "login":
            info = login(r, acct, env_name=a.env, record=a.record)
            print(who_text(info) + f"\nkept at {info['kept']} (0600)" + ("\nrecorded in account/huggingface.yml" if a.record else ""))
            return 0
        if a.cmd == "collections":
            plan = collections_plan(r)
            if a.apply:
                res = collections_sync(r, plan, prune=a.prune)
                print(json.dumps(res, indent=2) if a.json else "\n".join(
                    f"{c['action']:<8} {c['specialization']:<14} {c['slug']}  +{len(c['added'])} ~{len(c['renoted'])} -{len(c['removed'])}"
                    for c in res["collections"]))
                return 0
            print(json.dumps(plan, indent=2) if a.json else plan_text(plan))
            return 0
    except (AccountError, hfprofiles.ProfileError, hfmodels.CatalogError) as exc:
        print(f"model-plane account: {exc}", file=sys.stderr)
        return 2
    return 0
