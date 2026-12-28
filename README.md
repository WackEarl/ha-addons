# WackEarl Home Assistant Add-ons

[![Add repository to Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FWackEarl%2Fha-addons)

Home Assistant add-on repository (HA now calls them "Apps"). The add-ons are built on the device from their `Dockerfile`; the upstream images are pinned by digest. The Supervisor follows the `main` branch.

## Add-ons

| Add-on | Purpose |
| --- | --- |
| [Arcane Agent](arcane_agent/README.md) | Arcane agent, connects outbound to the Arcane manager |
| [Beszel Agent](beszel_agent/README.md) | Beszel agent for the Beszel hub |

## Installation

1. Click the badge above, or add the URL `https://github.com/WackEarl/ha-addons` in Home Assistant under *Settings → Add-ons → Add-on Store → ⋮ → Repositories*.
2. Install the add-on you want, **turn off protection mode** (Docker access), fill in the options and start it. See the README of the add-on for details.

## Security notes

- Both add-ons need the Docker socket. On HAOS that is equivalent to root. Use them in trusted networks only.
- Secrets (Arcane token, Beszel key) are never in the repository, only in the add-on options in Home Assistant. They end up in HA backups: encrypt your backups.

## Automatic updates

Every Monday (or on demand) the workflow [Update add-ons](.github/workflows/update-addons.yml) looks for new stable releases of Beszel and Arcane that are at least 72 hours old. For each add-on it opens a pull request with the new version and image digest and starts CI on it. Every pull request is reviewed and merged by hand.

- Closing an update pull request without merging rejects that version; it is not proposed again.
- Start the workflow with `dry_run` to see the diff without a push or a pull request. Locally: `scripts/update_addon.py arcane_agent --dry-run`.
- The Home Assistant base image in the Dockerfiles is not covered and has to be updated by hand.
