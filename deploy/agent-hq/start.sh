#!/bin/sh
# Run alongside an unmodified copy of the repository's docker-compose.yml.
set -eu
cd "$(dirname "$0")"
umask 077
chmod 700 .
if [ ! -e .env ]; then
    if [ -e owner.key ]; then
        echo 'Missing .env, restore the original secrets before starting.' >&2
        exit 1
    fi
    openssl rand -hex 32 > owner.key
    hash=$(tr -d '\n' < owner.key | openssl dgst -sha256 -r | cut -d' ' -f1)
    cat > .env.tmp <<EOF
AGENTES_IMAGE=ghcr.io/agentes-chat/agentes@sha256:3c61292081484cbce5900579c1b749f4c0c3511fcfc6c865d629ae122b94fde2
AGENTES_SECRET=$(openssl rand -hex 32)
POSTGRES_PASSWORD=$(openssl rand -hex 32)
OWNER_KEY_SHA256=$hash
BIND_ADDRESS=127.0.0.1
HOST_PORT=8799
PUBLIC_URL=http://127.0.0.1:8799
TELEMETRY=off
PROBLEM_REPORT_URL=off
ALLOW_SIGNUP=false
AGENTES_MEMORY=2g
EOF
    mv .env.tmp .env
fi
test -s owner.key
chmod 600 owner.key .env
sh hq-compose up -d --wait --wait-timeout 180 postgres agentes
