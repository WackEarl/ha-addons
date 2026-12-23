#!/usr/bin/env bash
# Konsistenzprüfung der Add-ons (Regeln a bis d). Exit != 0 bei Verstoß.
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"

fail=0
err() {
  echo "FEHLER [$1] $2" >&2
  fail=1
}

from_re='^FROM[[:space:]]+[^[:space:]@]+:([^@:[:space:]]+)@.*[[:space:]]AS[[:space:]]+upstream$'
version_re='^version:[[:space:]]*"?([^"[:space:]]+)"?[[:space:]]*$'

for cfg in */config.yaml; do
  dir=${cfg%/config.yaml}
  dockerfile="${dir}/Dockerfile"
  if [[ ! -f "${dockerfile}" ]]; then
    err a "${dockerfile}: fehlt"
    continue
  fi
  addon_ok=1

  # (a) version == Upstream-Tag (ohne führendes v) + "-N" mit ganzzahligem N
  version=""
  tag=""
  while IFS= read -r line; do
    if [[ "${line}" =~ ${version_re} ]]; then version=${BASH_REMATCH[1]}; fi
  done < "${cfg}"
  while IFS= read -r line; do
    if [[ "${line}" =~ ${from_re} ]]; then tag=${BASH_REMATCH[1]#v}; fi
  done < "${dockerfile}"
  if [[ -z "${version}" || -z "${tag}" ]]; then
    err a "${cfg}: version oder Upstream-Tag in ${dockerfile} nicht lesbar"
    addon_ok=0
  elif suffix=${version#"${tag}-"}; [[ "${version}" != "${tag}-"* || ! "${suffix}" =~ ^[0-9]+$ ]]; then
    err a "${cfg}: version '${version}' ist nicht '${tag}-N' (Upstream-Tag plus Revision, N ganzzahlig) (${dockerfile})"
    addon_ok=0
  fi

  # (b) alle FROM mit Digest
  while IFS= read -r line; do
    if [[ "${line}" != *@sha256:* ]]; then
      err b "${dockerfile}: FROM ohne Digest: ${line}"
      addon_ok=0
    fi
  done < <(grep -E '^FROM ' "${dockerfile}")

  # (d) run/finish ausführbar im Git-Index
  while read -r mode _ _ path; do
    if [[ "${mode}" != 100755 ]]; then
      err d "${path}: Git-Modus ${mode}, erwartet 100755"
      addon_ok=0
    fi
  done < <(git ls-files -s -- "${dir}/rootfs/etc/services.d" | grep -E '/(run|finish)$' || true)

  if [[ ${addon_ok} -eq 1 ]]; then
    echo "${dir}: ok (version ${version}, Upstream ${tag})"
  fi
done

# (c) kein Shell-Trace und keine Geheimnismuster im Repo.
# Muster so geschrieben, dass sie dieses Skript nicht selbst treffen.
trace_re='^[[:space:]]*set[[:space:]]+-[a-z]*x'
secret_re='arc_(etkn_)?[A-Za-z0-9]{16,}|ssh-ed25519 A{4}|BEGIN [A-Z ]*PRIVATE KEY'
while IFS= read -r file; do
  if grep -nIE "${trace_re}" "${file}" > /dev/null 2>&1; then
    err c "${file}: Shell-Trace (set -x) gefunden"
  fi
  if grep -nIE "${secret_re}" "${file}" > /dev/null 2>&1; then
    err c "${file}: Token- oder Schlüsselmuster gefunden"
  fi
done < <(git ls-files)

exit "${fail}"
