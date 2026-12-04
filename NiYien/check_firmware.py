#!/usr/bin/env python3
"""Check the official NiYien A1 firmware manifest and expose GitHub Actions outputs."""
import json, os, re, sys, urllib.error, urllib.request
from urllib.parse import urljoin

MANIFEST_URL = "https://www.niyien.com/Update/update.json"
FIRMWARE_BASE = "https://www.niyien.com/Update/firmware/A1/"

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "firmware-watcher/1.0"})
    with urllib.request.urlopen(req, timeout=30) as response:
        return response.read()

def find_a1(data):
    if not isinstance(data, dict):
        raise ValueError("Unexpected manifest format: top-level JSON is not an object")
    fw = data.get("firmware")
    if isinstance(fw, dict) and isinstance(fw.get("A1"), dict):
        return fw["A1"]
    for key in ("firmware/A1", "A1", "firmware_A1"):
        if isinstance(data.get(key), dict):
            return data[key]
    raise ValueError("Could not locate firmware/A1 object in the official manifest")

def output(name, value):
    path = os.environ.get("GITHUB_OUTPUT")
    if not path:
        print(f"{name}={value}")
        return
    delimiter = "FW_WATCHER_EOF"
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"{name}<<{delimiter}\n{value}\n{delimiter}\n")

def main():
    data = json.loads(fetch(MANIFEST_URL).decode("utf-8-sig"))
    record = find_a1(data)
    version = str(record.get("version", "")).strip().lstrip("Vv")
    if not re.fullmatch(r"\d+(?:\.\d+){1,3}", version):
        raise ValueError(f"Missing or invalid A1 firmware version: {version!r}")
    filename = str(record.get("file", "")).strip()
    if not filename:
        raise ValueError("The A1 manifest record has no firmware file field")
    firmware_url = urljoin(FIRMWARE_BASE, filename)
    checksum = str(record.get("md5", "")).strip()
    info = str(record.get("info_en", "") or record.get("info_zh", "")).strip()
    body = [
        f"Official NiYien Senseflow A1 firmware: **{version}**", "",
        f"- Firmware file: [{filename}]({firmware_url})",
        f"- MD5: {checksum or 'not supplied by manifest'}",
        f"- Official manifest: {MANIFEST_URL}"
    ]
    if info:
        body += ["", "### Release notes", "", info]
    output("version", version)
    output("tag", f"niyien-a1-v{version}")
    output("title", f"NiYien Senseflow A1 firmware {version}")
    output("body", "\n".join(body))
    print(f"NiYien A1 firmware detected: {version}")

if __name__ == "__main__":
    try:
        main()
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError, KeyError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
