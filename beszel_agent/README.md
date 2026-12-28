# Beszel Agent

Beszel agent (0.21.2) for Home Assistant OS, replacing the local add-on `local_beszel_agent`. The hub connects on port 45876.

## Migrating from the local add-on

1. Copy the value of `KEY` from the old add-on.
2. **Stop** `local_beszel_agent` and turn off its autostart **before** this add-on starts (both need port 45876). There is no need to uninstall it: it is your way back until the new one runs.
3. Install this add-on, **turn off protection mode**, enter `KEY` and start it.
4. The hub entry stays; host and port do not change.

## Options

| Option | Meaning |
| --- | --- |
| `KEY` | Public SSH key of the hub (required, no default). |
| `DOCKER_HOST` | Docker endpoint, default `unix:///run/docker.sock`. |
| `NICS` | Network interfaces to monitor, comma-separated; a leading `-` excludes them, `*` is a wildcard. Default `-hassio`, empty means the automatic selection of the agent. |

The add-on uses `host_network`: the agent listens directly on port 45876 of the host, so the port mapping in Home Assistant has no effect anymore. Host and port in the hub stay the same.

## Security

`docker_api: true` (Docker socket, root equivalent on HAOS), `full_access: true` (reads `/dev`, like the local add-on) and `privileged: [PERFMON]` are intentional and explain the low security rating. The key is stored in HA backups: encrypt your backups.
