# Arcane Agent

Arcane-Agent (v3.4.2) für Home Assistant OS. Der Agent verbindet **ausgehend** zum Arcane-Manager; er hört auf keinem Port.

## Voraussetzungen

1. Am Arcane-Manager ein **Einmal-Token** für eine neue Umgebung erzeugen.
2. **Firewall:** Das HA-System muss den Manager erreichen (bei Roland: ARCANE-FW-Ausnahme für 192.168.0.35 → :3553).
3. Nach der Installation den **Schutzmodus des Add-ons ausschalten**. Ohne ihn fehlt `/run/docker.sock`; das Add-on warnt im Log.

## Optionen

| Option | Bedeutung |
| --- | --- |
| `token` | Einmal-Token vom Manager (Passwortfeld, Pflicht, kein Default). |
| `manager_url` | URL des Managers, Default `http://192.168.0.233:3553`. Überschreibt die URL im Token. |
| `log_level` | `debug`, `info`, `warn` oder `error`. |

## Hinweise

- Der Token verlässt HA nicht. Er steht in HA-Backups: Backups verschlüsseln (siehe Vikunja #308).
- Die Registrierung liegt in `/data` und überlebt Neustarts; der Token wird nicht erneut verbraucht.
- Der Agent heißt im Manager nach dem Container-Hostname; die Umgebung bei Bedarf im Manager umbenennen.

## Sicherheit

Der Docker-Socket (`docker_api: true`) ist auf HAOS ein Root-Äquivalent. Die niedrige Sicherheitsbewertung des Add-ons ist deshalb gewollt.
