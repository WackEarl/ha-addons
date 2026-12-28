# WackEarl Home Assistant Add-ons

[![Repository zu Home Assistant hinzufügen](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FWackEarl%2Fha-addons)

Home-Assistant-Add-on-Repository (HA nennt sie jetzt „Apps“). Die Add-ons bauen sich auf dem Gerät aus dem jeweiligen `Dockerfile`; die Upstream-Images sind per Digest gepinnt. Der Supervisor folgt dem Branch `main`.

## Add-ons

| Add-on | Zweck |
| --- | --- |
| [Arcane Agent](arcane_agent/README.md) | Arcane-Agent, verbindet ausgehend zum Arcane-Manager |
| [Beszel Agent](beszel_agent/README.md) | Beszel-Agent für den Beszel-Hub |

## Installation

1. Oben auf das Badge klicken oder in Home Assistant unter *Einstellungen → Add-ons → Add-on-Store → ⋮ → Repositories* die URL `https://github.com/WackEarl/ha-addons` eintragen.
2. Das gewünschte Add-on installieren, **Schutzmodus ausschalten** (Docker-Zugriff), Optionen ausfüllen, starten. Details in der README des Add-ons.

## Sicherheitshinweise

- Beide Add-ons brauchen den Docker-Socket. Das ist auf HAOS ein Root-Äquivalent. Nur in vertrauenswürdigen Netzen einsetzen.
- Geheimnisse (Arcane-Token, Beszel-Schlüssel) stehen nie im Repository, nur als Add-on-Option in Home Assistant. Sie landen in HA-Backups: Backups verschlüsseln.

## Automatic updates

Every Monday (or on demand) the workflow [Update add-ons](.github/workflows/update-addons.yml) looks for new stable releases of Beszel and Arcane that are at least 72 hours old. For each add-on it opens a pull request with the new version and image digest and starts CI on it. Every pull request is reviewed and merged by hand.

- Closing an update pull request without merging rejects that version; it is not proposed again.
- Start the workflow with `dry_run` to see the diff without a push or a pull request. Locally: `scripts/update_addon.py arcane_agent --dry-run`.
- The Home Assistant base image in the Dockerfiles is not covered and has to be updated by hand.
