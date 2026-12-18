# 0318. A single-owner Agent HQ deployment

Status is accepted for this fork.

Keep provider authentication inside a dedicated runner. Isolate that runner from the host filesystem and the database network. Use a pinned server release and its matching runner bundle. Preserve the upstream app and mobile clients. Provision a single workspace through its authenticated app routes so the server enforces permissions and audit rules.

A separate profile converter accepts reviewed instructions and strips provider-specific front matter. Live remote agent execution requires independent authorization, credential handling and a supported transport.

The operator must test the private app routes on release upgrades. All starter roles trust the same runner. The role budget and account pinning do not control provider-side extra usage. Interactive sign-in and provider billing checks remain necessary.
