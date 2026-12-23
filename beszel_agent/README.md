# Beszel Agent

Beszel-Agent (0.21.2) für Home Assistant OS, Ersatz für das lokale Add-on `local_beszel_agent`. Der Hub verbindet auf Port 45876.

## Migration vom lokalen Add-on

1. Den Wert von `KEY` aus dem alten Add-on kopieren.
2. `local_beszel_agent` **stoppen und deinstallieren, bevor** dieses Add-on startet (beide brauchen Port 45876).
3. Dieses Add-on installieren, **Schutzmodus ausschalten**, `KEY` eintragen, starten.
4. Der Hub-Eintrag bleibt; Host und Port ändern sich nicht.

## Optionen

| Option | Bedeutung |
| --- | --- |
| `KEY` | Öffentlicher SSH-Schlüssel des Hubs (Pflicht, kein Default). |
| `DOCKER_HOST` | Docker-Endpunkt, Default `unix:///run/docker.sock`. |

## Sicherheit

`docker_api: true` (Docker-Socket, Root-Äquivalent auf HAOS), `full_access: true` (liest `/dev`, wie das lokale Add-on) und `privileged: [PERFMON]` sind gewollt und erklären die niedrige Sicherheitsbewertung. Der Schlüssel steht in HA-Backups: Backups verschlüsseln (siehe Vikunja #308).
