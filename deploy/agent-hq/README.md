# Agent HQ

An optional single-owner deployment of agentes.chat. It uses the pinned self-host release 0.1.31, PostgreSQL with pgvector, and a separate Linux container for the bundled runner. The fork supplies setup, account selection, a portable profile converter and checks. It calls the release's private app API, which can change between versions.

| Provider | Handles |
| --- | --- |
| ChatGPT through Codex | @chief, @engineer, @researcher, @critic |
| Claude through Claude Code | @strategist, @architect, @analyst, @auditor |

Use a direct mention in **#command** or **#agent-chat**. The setup disables unsolicited routing for these memberships. The built-in assistant and #general remain. **#approvals** and **#daily-briefing** start empty. Creating them schedules no work and grants no authority.

## First installation

Use a new, dedicated Linux deployment directory and an unused Compose project name `agent-hq`. The commands assume Docker with Compose, Python 3.10+, OpenSSL and an x86-64 host. Run from the repository root. Keep the deployment directory outside the checkout.

```sh
dest="$HOME/.local/share/agent-hq/server"
install -d -m 700 "$dest"
cp docker-compose.yml deploy/agent-hq/*.{py,json,yml,sh} deploy/agent-hq/{hq-compose,Runner.Dockerfile} "$dest/"
cd "$dest"
sh start.sh
python3 hq.py setup
docker build -t agent-hq-plans:local - < Runner.Dockerfile
python3 pair.py
python3 plans.py --apply
```

The browser address is http://127.0.0.1:8799. The app listens on loopback only. The owner is a local passwordless identity with a placeholder address. The installation uses the server's desktop owner-key flow. Anyone who can read `owner.key` can sign in as the owner. Protect both this file and `.env`. Never put either into Git or a support ticket.

For a browser on the Linux host, open a short-lived one-time sign-in link directly with the desktop opener.

```sh
python3 hq.py login | xargs -r xdg-open
```

From another computer, forward local port 8799 to the host's loopback port 8799 over SSH. Run the login command on the server and pipe the result over the same trusted connection to a local browser launcher. Keep the link out of chat, logs and history. Reuse the browser session until it expires.

## Connect plans

1. Under **Settings → AI and usage**, add the ChatGPT and Claude subscriptions to **HQ Plans** using their respective interactive sign-ins. Keep access limited to the owner. Leave paid usage, credits, automatic reload and API fallback off in both the provider and workspace settings.
2. Run `python3 plans.py --apply` after signing in. This pins each role to one account. It refuses ambiguous accounts, API keys, credits enabled in the app, and workspace API fallback. Review `plans.json` first. Each entry can use a supported model ID or `auto`. Applying it again restores those preferences.
3. Run `python3 hq.py check` and `python3 plans.py`. A role awaiting sign-in has no linked account. The checks send no model requests. Verify each provider with a single direct mention after connecting it.

The $0 workspace budget on each starter role limits metered model calls. The app cannot guarantee external billing settings. Subscription usage draws from the provider's allowance. Account sharing between roles is for a single owner. No shared team access, unattended schedules or live third-party adapters are configured.

## Import a role

Review your own exported instructions for secrets and unwanted behavior. From a local copy of this folder, run the following command on a Markdown or plain-text file.

```sh
python3 pack.py reviewer.md --name Reviewer --handle reviewer --role Review --out reviewer.agentes
```

The converter removes leading YAML front matter and writes only the profile to the archive. Review and import it through the app's agent package flow. Select its provider, permissions, audience and budget separately. It does not carry over external connections, memory, tools or authentication. A provider needs a supported interface for a live bridge.

## Operations

- Run `sh hq-compose ps` to see services and `sh hq-compose up -d` to resume an existing installation. Restart policy is `unless-stopped`.
- The runner has a dedicated Docker volume, read-only root filesystem, no host directories, no Docker socket, and no published ports. It shares a network with the app and has outbound network access. Codex and Claude Code can run their own tools within this shared container. Treat all eight roles as a single trust domain.
- Back up the database, file volumes, runner state and private secrets together before upgrades. Test recovery in isolation. Never run `down -v` on a deployment whose data you need.
- Run `python3 -m unittest -v` locally. After a release change, test pairing, sign-in, audience rules, channel rosters and account selection on a disposable workspace before upgrading. Update the app digest in both the environment and runner build.
