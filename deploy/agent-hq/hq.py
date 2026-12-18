#!/usr/bin/env python3
"""Private, local setup for a single self-hosted Agent HQ workspace."""
import argparse
import json
import re
import sys
import time
import unicodedata
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, HTTPCookieProcessor, ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parent
BASE = "http://127.0.0.1:8799"
ROOMS = {
    "command": "Assign work by mentioning an agent.",
    "agent-chat": "Ask agents for different perspectives by name.",
    "approvals": "Record decisions and approvals here.",
    "daily-briefing": "Summaries and open questions.",
}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Client:
    def __init__(self):
        self.http = build_opener(ProxyHandler({}), NoRedirect(), HTTPCookieProcessor(CookieJar()))

        self.signed_in = False

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        if self.signed_in:
            self.call("app/device-accounts/sign-out", {})

    def call(self, path, data=None, method=None, retry=True):
        body = json.dumps(data).encode() if data is not None else None
        req = Request(BASE + "/api/" + path, body, {"Content-Type": "application/json", "Origin": BASE}, method=method)
        try:
            with self.http.open(req, timeout=20) as resp:
                return json.loads(resp.read() or b"{}")
        except HTTPError as err:
            if err.code == 429 and retry and path == "auth/owner-key":
                print("Waiting for the owner sign-in limit to reset...", file=sys.stderr)
                time.sleep(61)
                return self.call(path, data, method, retry=False)
            try:
                code = json.loads(err.read()).get("code", "")
            except (ValueError, AttributeError):
                code = ""
            raise RuntimeError(f"{req.get_method()} {path}: HTTP {err.code} {code}") from None

    def token(self, create=False):
        key = ROOT / "owner.key"
        if key.stat().st_mode & 0o077:
            raise RuntimeError("owner.key must be private")
        data = {"key": key.read_text().strip()}
        if create:
            data.update(name="Owner", email="owner@example.com")
        return self.call("auth/owner-key", data)["token"]

    def login(self, create=False):
        self.call("auth/sign-in/one-time-token", {"token": self.token(create)})
        self.signed_in = True
        return self.call("app/me")


def profiles(manifest):
    """Only declarative, text-only profiles can cross the import boundary."""
    if not isinstance(manifest, dict) or manifest.get("version") != 1 or set(manifest) != {"name", "agents", "version"}:
        raise ValueError("Expected a v1 team")
    items = manifest["agents"]
    if not isinstance(items, list) or not 1 <= len(items) <= 20:
        raise ValueError("Expected 1 to 20 agents")
    seen = set()
    for row in items:
        limits = {"name": 80, "handle": 32, "instructions": 50000, "role": 200}
        if not isinstance(row, dict) or set(row) != set(limits):
            raise ValueError("Only name, handle, role and instructions are supported")
        for field, limit in limits.items():
            if not isinstance(row[field], str) or not row[field].strip() or len(row[field]) > limit:
                raise ValueError(f"Invalid {field}")
        if any(unicodedata.category(c) in ("Cc", "Cf") for c in row["name"] + row["role"]):
            raise ValueError("Control characters in profile")
        if "\x00" in row["instructions"]:
            raise ValueError("Invalid instructions")
        handle = row["handle"]
        if not re.fullmatch("[a-z0-9][a-z0-9_-]{1,31}", handle) or handle in seen:
            raise ValueError("Invalid or duplicate handle")
        seen.add(handle)
    return items


def provision(client, team, apply=False):
    me = client.login(apply)
    orgs = me["organizations"]
    if not orgs and apply:
        orgs = [client.call("app/organizations", {
            "name": "Agent HQ", "timezone": "America/Los_Angeles", "finished": True, "mode": "team",
        })["organization"]]
    if len(orgs) != 1 or orgs[0]["name"] != "Agent HQ":
        raise RuntimeError("Expected one dedicated Agent HQ workspace")
    base = "app/organizations/" + orgs[0]["id"] + "/"
    agents = {a["handle"]: a for a in client.call(base + "agents")["agents"]}
    channels = {c["name"]: c for c in client.call(base + "channels")["channels"]}
    for row in team:
        handle = row["handle"]
        if handle not in agents and apply:
            agents[handle] = client.call(base + "agents", {
                **row, "autonomy": "always", "monthlyBudgetUsd": 0,
                "audience": {"mode": "owner", "userIds": [], "consultable": False},
            })
        a = agents.get(handle)
        if (not a or a["name"] != row["name"] or not a["owns"] or a["hasCredential"]
                or a["monthlyBudgetUsd"] != 0 or a["audience"]["mode"] != "owner"
                or a["audience"].get("consultable") is not False):
            raise RuntimeError(f"Missing or conflicting agent @{handle}. Review manually.")
    for name, topic in ROOMS.items():
        if name not in channels and apply:
            channels[name] = client.call(base + "channels", {"name": name, "topic": topic, "visibility": "private"})
        if name not in channels or channels[name]["visibility"] != "private":
            raise RuntimeError(f"Missing or public channel #{name}")
        if name not in ("command", "agent-chat"):
            continue
        room = base + "channels/" + channels[name]["id"]
        roster = {m["id"]: m for m in client.call(room + "/roster")["members"] if m["type"] == "agent"}
        for row in team:
            agent_id = agents[row["handle"]]["id"]
            if agent_id in roster and roster[agent_id]["autoReply"] is not False:
                raise RuntimeError(f"Unprompted replies enabled for @{row['handle']} in #{name}")
            if agent_id not in roster:
                if not apply:
                    raise RuntimeError(f"Missing @{row['handle']} in #{name}")
                client.call(room + "/members", {"agentId": agent_id, "autoReply": False})
    print(f"Agent HQ: {len(team)} profiles, {len(ROOMS)} private channels")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["setup", "check", "login"])
    p.add_argument("--team", type=Path, default=ROOT / "team.json")
    args = p.parse_args()
    client = Client()
    if args.action == "login":
        if sys.stdout.isatty():
            raise RuntimeError("Pipe the one-time URL directly to a browser launcher")
        print(BASE + "/desktop/handover#token=" + quote(client.token(), safe=""))
        return
    team = profiles(json.loads(args.team.read_text()))
    with client:
        provision(client, team, args.action == "setup")


if __name__ == "__main__":
    main()
