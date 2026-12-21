#!/usr/bin/env python3
"""Tests for src/model_plane/account.py — the Hugging Face account the plane acts as.
Offline: a fake Hub stands in for huggingface_hub, and the token is a made-up string
that must never appear in anything the module prints or returns.

    python3 tests/test_account.py"""
from __future__ import annotations

import contextlib
import copy
import io
import json
import os
import stat
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from model_plane import account as acc  # noqa: E402
from test_catalog import Instance  # noqa: E402
from test_profiles import PROFILES  # noqa: E402

HUB = Path(__file__).resolve().parent.parent
SECRET = "hf_made_up_token_that_must_never_be_printed"

ACCOUNT = {
    "schema": acc.SCHEMA, "user": None, "token_path": None,
    "tokens": [{"env": "HF_TOKEN", "needs": "read", "for": "pulls"},
               {"env": "HF_TOKEN_WRITE", "needs": "write", "for": "collections"}],
    "collections": {"private": True, "title": "Fleet · {title}", "only": []},
    "repos": [], "gated": [],
}


class FakeHub:
    """The calls account.py makes, recorded; collections kept in memory."""

    def __init__(self, user: str = "someone", role: str = "write"):
        self.user, self.role, self.calls, self.colls = user, role, [], {}

    def whoami(self, token=None):
        self.calls.append(("whoami", token == SECRET))
        if token != SECRET:
            raise PermissionError("401")
        return {"name": self.user, "fullname": "Some One", "orgs": [{"name": "org-b"}, {"name": "org-a"}],
                "auth": {"accessToken": {"displayName": "node", "role": self.role}}}

    def _coll(self, slug):
        c = self.colls[slug]
        items = [SimpleNamespace(item_id=i["id"], item_type="model", item_object_id="obj-" + i["id"], note=i["note"])
                 for i in c["items"]]
        return SimpleNamespace(slug=slug, title=c["title"], description=c["description"], items=items)

    def create_collection(self, title, *, namespace, description, private, exists_ok, token):
        slug = f"{namespace}/{len(self.colls)}"
        self.colls[slug] = {"title": title, "description": description, "private": private, "items": []}
        self.calls.append(("create", title, private))
        return self._coll(slug)

    def get_collection(self, slug, token=None):
        return self._coll(slug)

    def update_collection_metadata(self, slug, *, title, description, token):
        self.colls[slug].update(title=title, description=description)
        self.calls.append(("meta", slug))

    def add_collection_item(self, slug, item_id, item_type, *, note, exists_ok, token):
        self.colls[slug]["items"].append({"id": item_id, "note": note})
        self.calls.append(("add", item_id))

    def update_collection_item(self, slug, obj, *, note, token):
        for i in self.colls[slug]["items"]:
            if "obj-" + i["id"] == obj:
                i["note"] = note
        self.calls.append(("note", obj))

    def delete_collection_item(self, slug, obj, *, missing_ok, token):
        self.colls[slug]["items"] = [i for i in self.colls[slug]["items"] if "obj-" + i["id"] != obj]
        self.calls.append(("delete", obj))


class AccountInstance(Instance):
    """A temporary checkout with this file's profiles and an account file."""

    def __init__(self, acct: dict | None = None):
        super().__init__()
        self.write("catalog/profiles.yml", yaml.safe_dump(PROFILES, sort_keys=False))
        a = copy.deepcopy(acct or ACCOUNT)
        a["token_path"] = a["token_path"] or str(self.root / "home" / "token")
        self.acct_text = yaml.safe_dump(a, sort_keys=False).replace("user: null\n", "user: null\n")
        self.write("account/huggingface.yml", self.acct_text)
        self.acct = a


class EnvScope:
    def __init__(self, **values):
        self.values = values

    def __enter__(self):
        self.old = {k: os.environ.get(k) for k in (*acc.WRITE_ENVS, *self.values)}
        for k in acc.WRITE_ENVS:
            os.environ.pop(k, None)
        os.environ.update(self.values)

    def __exit__(self, *exc):
        for k, v in self.old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


class ValidateTests(unittest.TestCase):
    def test_the_fixture_is_sound(self):
        i = AccountInstance()
        self.addCleanup(i.close)
        self.assertEqual(acc.validate(acc.load(i.root), PROFILES, i.catalog), [])

    def test_a_token_kept_in_the_store_is_refused(self):
        i = AccountInstance()
        self.addCleanup(i.close)
        a = acc.load(i.root)
        a["token_path"] = str(i.store / "token")
        self.assertTrue(any("under the model store" in p for p in acc.validate(a, PROFILES, i.catalog)))

    def test_rules(self):
        a = copy.deepcopy(ACCOUNT)
        a.update(schema="x", token_path="", tokens=[{"env": "not a name", "needs": "admin"}])
        a["collections"] = {"title": "no placeholder", "only": ["ghost"]}
        text = "\n".join(acc.validate(a, PROFILES))
        for bit in ("schema", "token_path is missing", "env must name", "needs must be", "{title} or {short}", "'ghost'"):
            self.assertIn(bit, text)


class TokenTests(unittest.TestCase):
    def test_the_environment_wins_and_a_write_prefers_its_own_variable(self):
        a = dict(ACCOUNT, token_path="/nonexistent/token")
        self.assertEqual(acc.token(a, env={"HF_TOKEN": "r"}), "r")
        self.assertEqual(acc.token(a, write=True, env={"HF_TOKEN": "r", "HF_TOKEN_WRITE": "w"}), "w")
        self.assertIsNone(acc.token(a, env={}))

    def test_login_keeps_the_token_private_and_prints_no_token(self):
        i = AccountInstance()
        self.addCleanup(i.close)
        hub = FakeHub(user="someone")
        out = acc.login(i.root, acc.load(i.root), env={"HF_TOKEN": SECRET}, record=True, api=hub)
        kept = Path(out["kept"])
        self.assertEqual(kept.read_text(), SECRET)
        self.assertEqual(stat.S_IMODE(kept.stat().st_mode), 0o600)
        self.assertNotIn(SECRET, json.dumps(out) + acc.who_text(out))
        self.assertEqual(acc.load(i.root)["user"], "someone")
        self.assertEqual(out["orgs"], ["org-a", "org-b"])
        # the kept token is what later calls use
        self.assertEqual(acc.token(acc.load(i.root), env={}), SECRET)

    def test_login_refuses_another_accounts_token(self):
        i = AccountInstance(dict(ACCOUNT, user="amr"))
        self.addCleanup(i.close)
        with self.assertRaises(acc.AccountError) as e:
            acc.login(i.root, acc.load(i.root), env={"HF_TOKEN": SECRET}, api=FakeHub(user="someone"))
        self.assertIn("belongs to someone, not amr", str(e.exception))
        self.assertFalse(Path(acc.load(i.root)["token_path"]).exists())

    def test_a_refused_token_says_so_without_echoing_it(self):
        i = AccountInstance()
        self.addCleanup(i.close)
        with self.assertRaises(acc.AccountError) as e:
            acc.login(i.root, acc.load(i.root), env={"HF_TOKEN": "hf_wrong"}, api=FakeHub())
        self.assertNotIn("hf_wrong", str(e.exception))


class CollectionTests(unittest.TestCase):
    def setUp(self):
        self.i = AccountInstance()
        self.addCleanup(self.i.close)

    def test_one_collection_per_specialization_within_the_hubs_limits(self):
        plan = acc.collections_plan(self.i.root)
        self.assertEqual([c["specialization"] for c in plan["collections"]], list(PROFILES["specializations"]))
        for c in plan["collections"]:
            self.assertTrue(c["private"])
            self.assertLessEqual(len(c["title"]), acc.TITLE_MAX)
            self.assertLessEqual(len(c["description"]), acc.DESCRIPTION_MAX)
            repos = [it["repo"] for it in c["items"]]
            self.assertEqual(len(repos), len(set(repos)), "one item per repository")
            for it in c["items"]:
                self.assertLessEqual(len(it["note"]), acc.NOTE_MAX)
                self.assertIn("/", it["repo"])

    def test_only_limits_the_plan(self):
        a = acc.load(self.i.root)
        first = next(iter(PROFILES["specializations"]))
        a["collections"]["only"] = [first]
        self.i.write("account/huggingface.yml", yaml.safe_dump(a, sort_keys=False))
        self.assertEqual([c["specialization"] for c in acc.collections_plan(self.i.root)["collections"]], [first])

    def test_sync_creates_then_only_changes_what_differs(self):
        hub = FakeHub(user="someone")
        plan = acc.collections_plan(self.i.root)
        with EnvScope(HF_TOKEN_WRITE=SECRET):
            res = acc.collections_sync(self.i.root, plan, api=hub)
            self.assertNotIn(SECRET, json.dumps(res))
            self.assertTrue(all(c["action"] == "created" for c in res["collections"]))
            self.assertTrue(all(call[2] is True for call in hub.calls if call[0] == "create"), "private by default")
            state = acc.load_state(self.i.root)
            self.assertEqual(set(state), {c["specialization"] for c in plan["collections"]})
            # a second sync changes nothing
            hub.calls.clear()
            res2 = acc.collections_sync(self.i.root, plan, api=hub)
            self.assertEqual([c for c in hub.calls if c[0] != "whoami"], [])
            self.assertTrue(all(c["action"] == "kept" for c in res2["collections"]))
            # a changed note is re-noted, an extra item stays unless pruned
            slug = state[plan["collections"][0]["specialization"]]
            hub.colls[slug]["items"][0]["note"] = "stale"
            hub.colls[slug]["items"].append({"id": "someone/extra", "note": ""})
            res3 = acc.collections_sync(self.i.root, plan, api=hub)
            self.assertEqual(len(res3["collections"][0]["renoted"]), 1)
            self.assertIn("someone/extra", [x["id"] for x in hub.colls[slug]["items"]])
            res4 = acc.collections_sync(self.i.root, plan, api=hub, prune=True)
            self.assertEqual(res4["collections"][0]["removed"], ["someone/extra"])

    def test_sync_refuses_a_read_token_and_another_account(self):
        plan = acc.collections_plan(self.i.root)
        with EnvScope(HF_TOKEN_WRITE=SECRET):
            with self.assertRaises(acc.AccountError):
                acc.collections_sync(self.i.root, plan, api=FakeHub(role="read"))
            a = acc.load(self.i.root)
            a["user"] = "amr"
            self.i.write("account/huggingface.yml", yaml.safe_dump(a, sort_keys=False))
            with self.assertRaises(acc.AccountError):
                acc.collections_sync(self.i.root, plan, api=FakeHub(user="someone"))

    def test_the_plan_cli_reads_only_and_says_so(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(acc.main(["--root", str(self.i.root), "collections"]), 0)
            self.assertEqual(acc.main(["--root", str(self.i.root), "check"]), 0)
        self.assertIn("dry run", out.getvalue())


class PullTests(unittest.TestCase):
    def test_a_pull_runs_as_the_account_only_when_a_token_is_kept(self):
        from model_plane import catalog as hf
        i = AccountInstance()
        self.addCleanup(i.close)
        self.assertEqual(hf.token_env(i.root), "")
        tp = Path(acc.load(i.root)["token_path"])
        tp.parent.mkdir(parents=True)
        tp.write_text(SECRET)
        env = hf.token_env(i.root)
        self.assertTrue(env.startswith("HF_TOKEN_PATH="))
        self.assertNotIn(SECRET, env)


class CommittedTests(unittest.TestCase):
    def test_the_committed_account_file_is_sound_and_names_no_token(self):
        from model_plane import catalog as hf
        from model_plane import profiles as hfp
        a = acc.load(HUB)
        self.assertEqual(acc.validate(a, hfp.load(HUB), hf.load(HUB)), [])
        text = (HUB / acc.ACCOUNT).read_text()
        self.assertNotRegex(text, r"hf_[A-Za-z0-9]{20,}", "a token in the account file")


if __name__ == "__main__":
    unittest.main()
