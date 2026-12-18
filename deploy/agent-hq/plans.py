"""Assign the HQ runner and pin individual roles to explicitly chosen subscription accounts."""
import argparse
import json

from hq import Client, ROOT, profiles


def account_for(status, machine, kind):
    if status["hub"]["keyFallback"] is not False or status["hub"]["keys"]:
        raise RuntimeError("Remove API keys and turn off fallback first")
    rows = [a for a in status["accounts"] if a["machineId"] == machine and a["kind"] == kind]
    if not rows:
        return None
    if len(rows) != 1:
        raise RuntimeError(f"Ambiguous {kind} accounts, select the account manually")
    row = rows[0]
    if (not row["mine"] or not row["shared"] or row["provider"] is not None
            or row["keyHint"] is not None or row["creditsOn"] is not False
            or row["status"] != "active" or row["hold"] or not row["statusKnown"]):
        raise RuntimeError(f"Check {kind} ownership, sign-in, sharing and credits")
    return row["id"]


def configure(client, mapping, apply):
    orgs = client.login()["organizations"]
    if len(orgs) != 1 or orgs[0]["name"] != "Agent HQ":
        raise RuntimeError("Expected a dedicated Agent HQ workspace")
    base = "app/organizations/" + orgs[0]["id"] + "/"
    status = client.call(base + "ai-accounts")
    machines = [m for m in status["computers"] if m["mine"] and m["online"] and m["name"] == "HQ Plans"]
    if len(machines) != 1:
        raise RuntimeError("Expected one online HQ Plans computer")
    machine = machines[0]["machineId"]
    accounts = {k: account_for(status, machine, k) for k in ("codex", "claude_code")}
    agents = {a["handle"]: a for a in client.call(base + "agents")["agents"]}
    for handle, setting in mapping.items():
        kind = setting["kind"]
        a = agents[handle]
        if (kind not in accounts or not machines[0]["brains"][kind] or not a["owns"]
                or a["monthlyBudgetUsd"] != 0 or a["hasCredential"] or a["audience"]["mode"] != "owner"):
            raise RuntimeError(f"Check @{handle} settings")
        path = base + "agents/" + a["id"] + "/"
        v = client.call(path + "brain")
        if v["computer"] and v["computer"]["machineId"] != machine:
            raise RuntimeError(f"Refusing to move @{handle} from a different computer")
        if v["account"] and v["account"] != accounts[kind]:
            raise RuntimeError(f"Refusing to replace the account for @{handle}")
        if apply:
            if not v["computer"]:
                client.call(path + "computer/target", {"machineId": machine}, "PUT")
            desired = {"brain": kind, "model": setting["model"], "onlyOwner": True,
                       "accountPinned": True, "speed": "standard", "account": accounts[kind]}
            v = client.call(path + "brain", desired, "PUT")
        if (not v["computer"] or v["brain"] != kind or not v["accountPinned"]
                or v["fallback"] or v["account"] != accounts[kind]):
            raise RuntimeError(f"Check the assigned plan for @{handle}")
        print(f"@{handle} {kind} {v['model']} " + ("assigned" if v["account"] else "awaiting sign-in"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    team = profiles(json.loads((ROOT / "team.json").read_text()))
    mapping = json.loads((ROOT / "plans.json").read_text())
    if set(mapping) != {row["handle"] for row in team}:
        raise ValueError("The plan mapping must match the team")
    with Client() as client:
        configure(client, mapping, args.apply)
