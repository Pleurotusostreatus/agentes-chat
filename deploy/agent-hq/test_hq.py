import json
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from hq import ROOT, profiles
from pack import pack
from plans import account_for

TEAM = json.loads((ROOT / "team.json").read_text())


class Profiles(unittest.TestCase):
    def test_starter(self):
        plans = json.loads((ROOT / "plans.json").read_text())
        self.assertEqual(set(plans), {a["handle"] for a in profiles(TEAM)})
        self.assertEqual([p["kind"] for p in plans.values()].count("codex"), 4)
        self.assertEqual([p["kind"] for p in plans.values()].count("claude_code"), 4)

    def test_duplicate_and_privilege_rejected(self):
        agent = TEAM["agents"][0]
        for bad in ([agent, agent], [dict(agent, tools=["shell"])], [dict(agent, handle="../")],
                    [dict(agent, instructions="")], [dict(agent, credentialId="secret")]):
            with self.assertRaises(ValueError):
                profiles(dict(TEAM, agents=bad))

    def test_import(self):
        with tempfile.TemporaryDirectory() as root:
            dest = Path(root) / "role.agentes"
            pack("Writer", "writer", "Drafts", "---\ntools: Bash\nmodel: foo\n---\nWrite clearly.", dest)
            with ZipFile(dest) as z:
                self.assertEqual(z.namelist(), ["manifest.json"])
                self.assertEqual(profiles(json.loads(z.read("manifest.json")))[0]["instructions"], "Write clearly.")
            with self.assertRaises(FileExistsError):
                pack("Writer", "writer", "Drafts", "Other", dest)


class Plans(unittest.TestCase):
    def setUp(self):
        self.row = dict(machineId="local", id="plan", kind="codex", mine=True, shared=True, creditsOn=False,
                        provider=None, keyHint=None, status="active", statusKnown=True, hold=None)
        self.status = dict(accounts=[self.row], hub=dict(keys=[], keyFallback=False))

    def select(self):
        return account_for(self.status, "local", "codex")

    def test_pending_or_active(self):
        self.assertEqual(self.select(), "plan")
        self.status["accounts"] = []
        self.assertIsNone(self.select())

    def test_reject_unsafe_account(self):
        for field, value in dict(mine=False, shared=False, creditsOn=True, provider="paid", keyHint="abcd",
                                 status="signed_out", statusKnown=False, hold=True).items():
            self.status["accounts"] = [{**self.row, field: value}]
            with self.assertRaises(RuntimeError, msg=field):
                self.select()

    def test_multiple_or_paid(self):
        self.status["accounts"].append(self.row)
        with self.assertRaises(RuntimeError):
            self.select()
        self.status["accounts"] = []
        for field, value in (("keys", ["key"]), ("keyFallback", True)):
            self.status["hub"] = {**dict(keys=[], keyFallback=False), field: value}
            with self.assertRaises(RuntimeError):
                self.select()


if __name__ == "__main__":
    unittest.main()
