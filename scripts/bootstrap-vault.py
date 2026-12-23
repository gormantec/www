#!/usr/bin/env python3
"""Maintain the docker-iot bootstrap vault (~/.config/iot/bootstrap.env, 0600).

The tenant secret store (IoT Secrets Manager) is the master for credentials;
this vault is its blank-start copy on the Docker host, read by install-iot.sh
before docker-iot can reach DocumentDB. It is non-destructive: existing values
are preserved unless .env explicitly supplies a replacement, and it never
reads credentials out of env.json (env.json holds no credentials).

Never prints values - only key names and presence.
"""
import os
import sys

KEYS = [
    "NODE_AUTH_TOKEN",
    "CLOUDFLARE_API_TOKEN",
    "CLOUDFLARE_ACCOUNT_ID",
    "READ_PACKAGES_GITHUB_PAT",
    "GITHUB_TOKEN_READONLY",
    "DOCDB_NAS_PASSWORD",
    "DOCDB_IOT_PASS",
    "DOCDB_REDIS_PASSWORD",
    "SYNOLOGY_DB_PASS",
    "GATEKEEPER_SECRET",
    "APP_STUDIO_PREVIEW_SIGNING_KEY",
]

dotenv_path = sys.argv[1] if len(sys.argv) > 1 else "/home/docker/build/docker-iot/.env"
out_path = os.path.expanduser(os.environ.get("IOT_VAULT", "~/.config/iot/bootstrap.env"))


def read_kv(path):
    result = {}
    if not os.path.exists(path):
        return result
    try:
        with open(path) as fh:
            for raw in fh:
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.removeprefix("export ").strip()
                result[key] = value.strip()
    except Exception as exc:  # noqa: BLE001 - report and continue
        print("  unreadable:", path, exc)
    return result


# Existing vault values win over nothing; .env may explicitly refresh a key.
vals = {}
if os.path.exists(out_path):
    vals.update({k: v for k, v in read_kv(out_path).items() if k in KEYS})
for key, value in read_kv(dotenv_path).items():
    if key in KEYS and value and value not in ("null", "undefined", key):
        vals[key] = value

os.makedirs(os.path.dirname(out_path), exist_ok=True)

lines = [
    "# docker-iot bootstrap credentials - blank-start copy of the tenant secret store.",
    "# mode 0600. Not in git, not on the NAS share, not inside a Docker volume.",
    "#",
    "# Read by install-iot.sh, which treats this file as authoritative for",
    "# bootstrap credentials. env.json holds no credentials.",
    "# The Cloudflare tunnel token lives in the docker-iot-cloudflared tenant stack.",
]

fd = os.open(out_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "w") as fh:
    for line in lines:
        fh.write(line + "\n")
    for key in KEYS:
        value = vals.get(key)
        if value and value not in ("null", "undefined", key):
            fh.write("%s=%s\n" % (key, value))

os.chmod(out_path, 0o600)

print("  vault written:", out_path)
for key in KEYS:
    print("    %-34s %s" % (key, "set" if vals.get(key) else "MISSING"))
