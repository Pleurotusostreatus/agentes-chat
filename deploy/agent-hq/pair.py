"""Authorize only a runner we start locally, with the workspace owner's session."""
import re
import subprocess

from hq import Client, ROOT

COMPOSE = ["sh", str(ROOT / "hq-compose")]
RUN = COMPOSE + ["run", "--rm", "--no-deps", "-T", "plans"]


def pair(client):
    orgs = client.login()["organizations"]
    if len(orgs) != 1 or orgs[0]["name"] != "Agent HQ":
        raise RuntimeError("Expected the dedicated Agent HQ workspace")
    base = "app/organizations/" + orgs[0]["id"] + "/machines"
    if client.call(base)["machines"]:
        raise RuntimeError("Already paired. Review existing computers in Settings.")
    with subprocess.Popen(
        RUN + ["pair", "--no-exec", "--server", "http://agentes:3000", "--name", "HQ Plans"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    ) as proc:
        try:
            for line in proc.stdout:
                match = re.search(r"code ([A-Z0-9]{3})[·-]?([A-Z0-9]{3}):", line)
                if match:
                    client.call(base + "/device/" + "".join(match.groups()) + "/confirm", {"name": "HQ Plans"})
                    break
            else:
                raise RuntimeError("No device request from the local runner")
            proc.communicate(timeout=40)
            if proc.returncode:
                raise RuntimeError("Could not save the pairing")
        finally:
            if proc.poll() is None:
                proc.terminate()
    for tool in ("codex", "claude"):
        subprocess.run(RUN + ["tools", "enable", tool], check=True)
    subprocess.run(COMPOSE + ["up", "-d", "plans"], check=True)


if __name__ == "__main__":
    with Client() as client:
        pair(client)
