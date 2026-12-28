#!/usr/bin/env bash
# Consistency check of the add-ons (rules a to d). Exit != 0 on a violation.
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"

fail=0
err() {
  echo "ERROR [$1] $2" >&2
  fail=1
}

from_re='^FROM[[:space:]]+[^[:space:]@]+:([^@:[:space:]]+)@.*[[:space:]]AS[[:space:]]+upstream$'
version_re='^version:[[:space:]]*"?([^"[:space:]]+)"?[[:space:]]*$'

for cfg in */config.yaml; do
  dir=${cfg%/config.yaml}
  dockerfile="${dir}/Dockerfile"
  if [[ ! -f "${dockerfile}" ]]; then
    err a "${dockerfile}: missing"
    continue
  fi
  addon_ok=1

  # (a) version == upstream tag (without the leading v) + "-N" with integer N
  version=""
  tag=""
  while IFS= read -r line; do
    if [[ "${line}" =~ ${version_re} ]]; then version=${BASH_REMATCH[1]}; fi
  done < "${cfg}"
  while IFS= read -r line; do
    if [[ "${line}" =~ ${from_re} ]]; then tag=${BASH_REMATCH[1]#v}; fi
  done < "${dockerfile}"
  if [[ -z "${version}" || -z "${tag}" ]]; then
    err a "${cfg}: cannot read version or upstream tag in ${dockerfile}"
    addon_ok=0
  elif suffix=${version#"${tag}-"}; [[ "${version}" != "${tag}-"* || ! "${suffix}" =~ ^[0-9]+$ ]]; then
    err a "${cfg}: version '${version}' is not '${tag}-N' (upstream tag plus revision, N an integer) (${dockerfile})"
    addon_ok=0
  fi

  # (b) every FROM has a digest
  while IFS= read -r line; do
    if [[ "${line}" != *@sha256:* ]]; then
      err b "${dockerfile}: FROM without digest: ${line}"
      addon_ok=0
    fi
  done < <(grep -E '^FROM ' "${dockerfile}")

  # (d) run/finish executable in the Git index
  while read -r mode _ _ path; do
    if [[ "${mode}" != 100755 ]]; then
      err d "${path}: Git mode ${mode}, expected 100755"
      addon_ok=0
    fi
  done < <(git ls-files -s -- "${dir}/rootfs/etc/services.d" | grep -E '/(run|finish)$' || true)

  if [[ ${addon_ok} -eq 1 ]]; then
    echo "${dir}: ok (version ${version}, upstream ${tag})"
  fi
done

# (c) no shell trace and no secret patterns in the repository.
# The patterns are written so that they do not match this script itself.
trace_re='^[[:space:]]*set[[:space:]]+-[a-z]*x'
secret_re='arc_(etkn_)?[A-Za-z0-9]{16,}|ssh-ed25519 A{4}|BEGIN [A-Z ]*PRIVATE KEY'
while IFS= read -r file; do
  if grep -nIE "${trace_re}" "${file}" > /dev/null 2>&1; then
    err c "${file}: shell trace (set -x) found"
  fi
  if grep -nIE "${secret_re}" "${file}" > /dev/null 2>&1; then
    err c "${file}: token or key pattern found"
  fi
done < <(git ls-files)

exit "${fail}"
