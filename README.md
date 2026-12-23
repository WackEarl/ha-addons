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
