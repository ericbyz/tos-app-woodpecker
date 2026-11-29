#!/usr/bin/env python3
"""Unpack a built woodpecker .deb and verify structure without dpkg (stdlib).

Checks (per platform):
  - ar members / control.tar root / control fields
  - metadata layout usr/local/woodpecker/{config.ini, woodpecker.lang, icon}
  - BOTH binaries (server + agent) are ELF64 with the expected machine type
  - units: UI port 18254, gRPC loopback, env file, local backend
"""
import io
import json
import lzma
import re
import sys
import tarfile

ELF_MACHINE = {"x86_64": 0x3E, "aarch64": 0xB7}

REQUIRED_FILES = [
    "./usr/local/woodpecker/bin/woodpecker-server",
    "./usr/local/woodpecker/bin/woodpecker-agent",
    "./usr/local/woodpecker/config.ini",
    "./usr/local/woodpecker/woodpecker.lang",
    "./usr/local/woodpecker/images/icons/woodpecker.svg",
    "./usr/local/woodpecker/init.d/woodpecker-server.service",
    "./usr/local/woodpecker/init.d/woodpecker-agent.service",
    "./usr/local/woodpecker/LICENSE",
    "./lib/systemd/system/woodpecker-server.service",
    "./lib/systemd/system/woodpecker-agent.service",
    "./usr/share/doc/woodpecker/copyright",
    "./usr/share/doc/woodpecker/changelog.gz",
]


def err(msg):
    print(f"ERROR: {msg}")
    return 1


def main() -> int:
    deb, platform = sys.argv[1], sys.argv[2]
    version = sys.argv[3] if len(sys.argv) > 3 else None
    if platform not in ELF_MACHINE:
        return err(f"unknown platform {platform}")
    app_id = "woodpecker"

    data = open(deb, "rb").read()
    if data[:8] != b"!<arch>\n":
        return err("not an ar archive")

    members = {}
    off = 8
    while off < len(data):
        hdr = data[off:off + 60]
        if len(hdr) < 60:
            return err("truncated ar header")
        name = hdr[0:16].decode().rstrip()
        size = int(hdr[48:58].decode().strip())
        members[name] = data[off + 60:off + 60 + size]
        off += 60 + size + (size % 2)

    for m in ("debian-binary", "control.tar.gz", "data.tar.xz"):
        if m not in members:
            return err(f"missing ar member {m}")
    if members["debian-binary"] != b"2.0\n":
        return err("debian-binary != 2.0")

    with tarfile.open(fileobj=io.BytesIO(members["control.tar.gz"])) as tf:
        names = tf.getnames()
        ctl_txt = tf.extractfile("./control").read().decode()
    if "./control" not in names:
        return err(f"control.tar members not at root: {names[:5]}")
    if "DEBIAN" in "".join(names):
        return err(f"control.tar must not carry a DEBIAN/ prefix: {names}")

    want_arch = {"x86_64": "amd64", "aarch64": "arm64"}[platform]
    fields = dict(re.findall(r"^(\w[\w-]*):\s*(.*)$", ctl_txt, re.M))
    if fields.get("Package") != app_id:
        return err(f"Package != {app_id}: {fields.get('Package')}")
    if fields.get("Architecture") != want_arch:
        return err(f"Architecture != {want_arch}: {fields.get('Architecture')}")
    if version and fields.get("Version") != version:
        return err(f"Version != {version}: {fields.get('Version')}")

    with tarfile.open(fileobj=io.BytesIO(lzma.decompress(members["data.tar.xz"]))) as tf:
        payloads = {m.name: m for m in tf.getmembers()}
        for need in REQUIRED_FILES:
            if need not in payloads:
                return err(f"data.tar missing {need}")

        # both binaries: ELF64 machine + exec bit
        for path in ("./usr/local/woodpecker/bin/woodpecker-server",
                     "./usr/local/woodpecker/bin/woodpecker-agent"):
            m = payloads[path]
            if not m.isfile() or not (m.mode & 0o111):
                return err(f"{path}: not an executable regular file")
            with tf.extractfile(m) as f:
                head = f.read(20)
            if head[:4] != b"\x7fELF" or head[4] != 2:
                return err(f"{path} is not an ELF64 file")
            f_machine = int.from_bytes(head[18:20], "little")
            if f_machine != ELF_MACHINE[platform]:
                return err(f"{path} ELF machine 0x{f_machine:x} != "
                           f"0x{ELF_MACHINE[platform]:x} ({platform})")

        cfg = json.loads(tf.extractfile("./usr/local/woodpecker/config.ini").read().decode())
        if cfg.get("platform") != platform:
            return err(f"config.ini platform != {platform}: {cfg.get('platform')}")
        if "18254" not in cfg.get("path", ""):
            return err(f"config.ini path port != 18254: {cfg.get('path')}")

        # server unit needles
        unit = tf.extractfile("./lib/systemd/system/woodpecker-server.service").read().decode()
        for needle in ("Environment=WOODPECKER_SERVER_ADDR=:18254",
                       "Environment=WOODPECKER_GRPC_ADDR=127.0.0.1:9000",
                       "EnvironmentFile=/etc/woodpecker/woodpecker.env",
                       "WorkingDirectory=/var/lib/woodpecker",
                       "NoNewPrivileges=true"):
            if needle not in unit:
                return err(f"server unit missing `{needle}`")

        # agent unit needles
        unit2 = tf.extractfile("./lib/systemd/system/woodpecker-agent.service").read().decode()
        for needle in ("Environment=WOODPECKER_BACKEND=local",
                       "Environment=WOODPECKER_SERVER=127.0.0.1:9000",
                       "EnvironmentFile=/etc/woodpecker/woodpecker.env"):
            if needle not in unit2:
                return err(f"agent unit missing `{needle}`")
        if "Requires=" in unit2:
            return err("agent unit must not use Requires= (platform lifecycle rule)")

    for s in ("postinst", "prerm", "postrm"):
        if f"./{s}" not in names:
            return err(f"control.tar missing ./{s}")

    print(f"OK {deb} [{platform}]")
    print(f"  control: Package={fields.get('Package')} Version={fields.get('Version')} "
          f"Architecture={fields.get('Architecture')}")
    print(f"  payload: {len(payloads)} entries, server+agent ELF machine ok ({platform})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
