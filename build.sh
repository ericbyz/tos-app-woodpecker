#!/usr/bin/env bash
# ============================================================
# Build TOS deb packages for woodpecker (x86_64 + aarch64)
# ============================================================
# Usage:
#   ./build.sh              # build both platforms
#   ./build.sh x86_64       # build one platform
#   ./build.sh aarch64
#
# Flow: parse UPSTREAM pin -> verify config.ini version -> fetch & verify
# server/agent tarballs -> stage payload -> pack .deb -> unpack + verify
#
# Layout:
#   /usr/local/woodpecker/bin/{woodpecker-server, woodpecker-agent}
#   /usr/local/woodpecker/{config.ini, woodpecker.lang, images/icons/woodpecker.svg}
#   /etc/woodpecker/woodpecker.env            agent gRPC secret (generated at install)
#   /var/lib/woodpecker                       state root (sqlite, agent workspace)
#
# Ports: UI/API 18254 (registered), gRPC 127.0.0.1:9000 (loopback only)
# ============================================================
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${REPO_ROOT}"

BUILD_DIR="build"
OUTPUT_DIR="${BUILD_DIR}/output"
mkdir -p "${OUTPUT_DIR}"

# ---- parse UPSTREAM pin ----
declare -A PIN
while IFS='=' read -r key value; do
    [[ -z "${key}" || "${key}" =~ ^# ]] && continue
    PIN["${key}"]="${value}"
done < UPSTREAM

APP_ID="woodpecker"
VERSION="${PIN[UPSTREAM_VERSION]}"
TAG="${PIN[UPSTREAM_TAG]}"

# ---- keep config.ini version in lockstep with the pin ----
CONFIG_VERSION=$(python3 -c "import json; print(json.load(open('config.ini'))['version'])")
if [[ "${CONFIG_VERSION}" != "${VERSION}" ]]; then
    echo "ERROR: config.ini version (${CONFIG_VERSION}) != UPSTREAM version (${VERSION})" >&2
    echo "  update config.ini + UPSTREAM together" >&2
    exit 1
fi

# ---- fetch + verify upstream assets (server + agent, 2 arches each) ----
EVALS="$(bash scripts/fetch_upstream.sh)"
X64_FILE="$(sed -n 's/^FETCHED_X64=//p' <<< "${EVALS}")"
A64_FILE="$(sed -n 's/^FETCHED_A64=//p' <<< "${EVALS}")"
declare -A ASSET_FILE=( [x86_64]="${X64_FILE}" [aarch64]="${A64_FILE}" )

declare -A AGENT_FILE
for plat in x86_64 aarch64; do
    key="AGENT_ASSET_${plat}"; asset="${PIN[$key]}"
    key="AGENT_SHA256_${plat}"; expect="${PIN[$key]}"
    out="${REPO_ROOT}/.upstream-cache/${asset}"
    if [[ ! -f "${out}" || ! -f "${out}.verified" || "$(cat "${out}.verified")" != "${expect}" ]]; then
        url="${PIN[UPSTREAM_REPO]}/releases/download/${TAG}/${asset}"
        echo "== downloading ${url}" >&2
        curl -fsSL --retry 3 -o "${out}.incomplete" "${url}"
        mv "${out}.incomplete" "${out}"
        actual="$(python3 -c "import hashlib,sys;print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" "${out}")"
        if [[ "${actual}" != "${expect}" ]]; then
            echo "ERROR: agent sha256 mismatch for ${asset}" >&2
            exit 1
        fi
        printf '%s' "${actual}" > "${out}.verified"
    fi
    AGENT_FILE[${plat}]="${out}"
done

# platform -> dpkg architecture
platform_to_dpkg() {
    case "$1" in
        x86_64)  echo "amd64" ;;
        aarch64) echo "arm64" ;;
        *) echo "ERROR: unknown platform $1" >&2; exit 1 ;;
    esac
}

# extract the single binary from a release tarball into <dest>/<name>
extract_binary() {
    local archive="$1" binname="$2" dest="$3"
    python3 - "$archive" "$binname" "$dest" <<'ENDPY'
import sys, tarfile, os
archive, binname, dest = sys.argv[1], sys.argv[2], sys.argv[3]
tf = tarfile.open(archive)
found = []
for m in tf.getmembers():
    if m.isfile() and os.path.basename(m.name) == binname:
        with tf.extractfile(m) as f, open(os.path.join(dest, binname), "wb") as out:
            out.write(f.read())
        os.chmod(os.path.join(dest, binname), 0o755)
        found.append(m.name)
if not found:
    raise SystemExit(f"ERROR: {binname} missing from {archive}")
print(f"  extracted: {binname} (from {', '.join(found)})")
ENDPY
}

build_platform() {
    local platform="$1"
    local dpkg_arch
    dpkg_arch="$(platform_to_dpkg "${platform}")"
    local staging="${BUILD_DIR}/${platform}/staging"

    echo "=== Building ${APP_ID} v${VERSION} for ${platform} (${dpkg_arch}) ==="
    rm -rf "${BUILD_DIR}/${platform}"
    mkdir -p "${staging}/usr/local/${APP_ID}/bin" \
             "${staging}/usr/local/${APP_ID}/images/icons" \
             "${staging}/usr/local/${APP_ID}/init.d" \
             "${staging}/lib/systemd/system" \
             "${staging}/usr/share/doc/${APP_ID}" \
             "${staging}/DEBIAN"

    # application payload
    extract_binary "${ASSET_FILE[${platform}]}" "woodpecker-server" "${staging}/usr/local/${APP_ID}/bin"
    extract_binary "${AGENT_FILE[${platform}]}"  "woodpecker-agent"  "${staging}/usr/local/${APP_ID}/bin"
    install -m 644 LICENSE "${staging}/usr/local/${APP_ID}/LICENSE"
    install -m 644 config.ini "${staging}/usr/local/${APP_ID}/config.ini"
    install -m 644 woodpecker.lang "${staging}/usr/local/${APP_ID}/woodpecker.lang"
    install -m 644 images/icons/woodpecker.svg "${staging}/usr/local/${APP_ID}/images/icons/woodpecker.svg"
    install -m 644 init.d/woodpecker-server.service "${staging}/usr/local/${APP_ID}/init.d/woodpecker-server.service"
    install -m 644 init.d/woodpecker-agent.service "${staging}/usr/local/${APP_ID}/init.d/woodpecker-agent.service"

    # systemd units (live paths)
    install -m 644 init.d/woodpecker-server.service "${staging}/lib/systemd/system/woodpecker-server.service"
    install -m 644 init.d/woodpecker-agent.service "${staging}/lib/systemd/system/woodpecker-agent.service"

    # Debian doc files
    cat > "${staging}/usr/share/doc/${APP_ID}/copyright" <<EOF
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: woodpecker
Upstream-Homepage: ${PIN[UPSTREAM_REPO]}
Source: ${PIN[UPSTREAM_REPO]}

Files: *
Copyright: $(date +%Y) Woodpecker CI contributors
License: Apache-2.0
 The complete Apache-2.0 text ships in /usr/local/woodpecker/LICENSE and in
 the packaging repository (LICENSE).
EOF
    {
        echo "woodpecker (${VERSION}) upstream; urgency=low"
        echo
        echo "  * Built from upstream ${PIN[UPSTREAM_REPO]} ${TAG} release tarballs"
        echo "    for TOS (static binaries, unmodified). Binary sha256 pinned in"
        echo "    the UPSTREAM file of the packaging repository."
        echo
        echo " -- ericbyz <ericbyz@users.noreply.github.com>  $(date -R)"
    } | gzip -9 > "${staging}/usr/share/doc/${APP_ID}/changelog.gz"

    # ---- DEBIAN control + per-platform config.ini ----
    install -m 644 DEBIAN/control "${staging}/DEBIAN/control"
    python3 - "$staging" "${dpkg_arch}" "${platform}" <<'PYEOF'
import json, sys
staging, dpkg_arch, platform = sys.argv[1], sys.argv[2], sys.argv[3]
app_root = f"{staging}/usr/local/woodpecker"
cfg = json.load(open(f"{app_root}/config.ini", encoding="utf-8"))
cfg["platform"] = platform
with open(f"{app_root}/config.ini", "w", encoding="utf-8", newline="\n") as f:
    json.dump(cfg, f, ensure_ascii=False, indent=2)
    f.write("\n")
ctl = open(f"{staging}/DEBIAN/control", encoding="utf-8").read()
import re
ctl = re.sub(r"^Architecture:.*$", f"Architecture: {dpkg_arch}", ctl, flags=re.M)
with open(f"{staging}/DEBIAN/control", "w", encoding="utf-8", newline="\n") as f:
    f.write(ctl)
print(f"  config.ini platform={platform}, control Architecture={dpkg_arch}")
PYEOF

    # maintainer scripts
    for s in postinst prerm postrm; do
        install -m 755 "DEBIAN/${s}" "${staging}/DEBIAN/${s}"
    done

    # ---- pack ----
    local out="${OUTPUT_DIR}/${APP_ID}_${platform}.deb"
    if command -v dpkg-deb >/dev/null 2>&1; then
        dpkg-deb --build --root-owner-group "${staging}" "${out}"
    else
        python3 scripts/build_deb.py --staging "${staging}" --output "${out}"
    fi
    (cd "${OUTPUT_DIR}" && sha256sum "$(basename "${out}")" > "$(basename "${out}").sha256")

    # ---- unpack + verify ----
    python3 scripts/unpack_check.py "${out}" "${platform}" "${VERSION}"
    echo "=== done: ${out}"
}

PLATFORMS=("$@")
[[ ${#PLATFORMS[@]} -eq 0 ]] && PLATFORMS=(x86_64 aarch64)
for p in "${PLATFORMS[@]}"; do
    build_platform "${p}"
done

echo
echo "=== Artifacts ==="
ls -lh "${OUTPUT_DIR}"
