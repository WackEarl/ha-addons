# Arcane Agent

Arcane agent (v3.5.1) for Home Assistant OS. The agent connects **outbound** to the Arcane manager; it listens on no port.

## Requirements

1. Create a **one-time token** for a new environment at the Arcane manager.
2. **Firewall:** the HA system must be able to reach the manager on its port (allow the connection to the manager in the firewall).
3. After installing, **turn off protection mode of the add-on**. Otherwise `/run/docker.sock` is missing; the add-on warns in the log.

## Options

| Option | Meaning |
| --- | --- |
| `token` | One-time token from the manager (password field, required, no default). |
| `manager_url` | URL of the manager, default `http://192.168.0.233:3553`. Overrides the URL in the token. |
| `log_level` | `debug`, `info`, `warn` or `error`. |

## Notes

- The token does not leave HA. It is stored in HA backups: encrypt your backups.
- The registration is stored in `/data` and survives restarts; the token is not used up again.
- In the manager the agent is named after the container hostname; rename the environment there if needed.

## Security

The Docker socket (`docker_api: true`) is equivalent to root on HAOS. The low security rating of the add-on is therefore intentional.

## Icon and logo

Icon and logo come from the [Arcane project](https://github.com/getarcaneapp/arcane) under the BSD 3-Clause license (see `LICENSE.arcane`); they are only resized.
