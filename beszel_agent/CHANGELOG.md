# Changelog

## 0.21.2-3

- The add-on uses the host network, so the agent sees the real network interfaces of the host.
- New option `NICS`, default `-hassio` (the internal bridge is not counted).
- CI tests the image with the host network and the `NICS` option.

## 0.21.2-2

- Added an icon and a logo.
- Migration note: stop the old add-on `local_beszel_agent` and turn off its autostart; uninstalling it is not required.
- CI now tests the built image against a real Docker socket.

## 0.21.2-1

- First version: Beszel agent 0.21.2, upstream image pinned by digest. Replaces the local add-on `local_beszel_agent`.
