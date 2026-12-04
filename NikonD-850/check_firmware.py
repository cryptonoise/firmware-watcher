#!/usr/bin/env python3
"""Read the D850 firmware entry from Nikon's official Download Center."""
import os, re, sys, urllib.error, urllib.request
from html.parser import HTMLParser
from urllib.parse import urljoin

PRODUCT_URL = "https://downloadcenter.nikonimglib.com/en/products/359/D850.html"

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; firmware-watcher/1.0)"})
    with urllib.request.urlopen(req, timeout=30) as response:
        return response.read().decode("utf-8", "replace")

class Rows(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows, self.row = [], None
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "tr":
            self.row = {"text": [], "links": []}
        elif tag == "a" and self.row is not None and attrs.get("href"):
            self.row["links"].append(attrs["href"])
    def handle_data(self, data):
        if self.row is not None:
            self.row["text"].append(data)
    def handle_endtag(self, tag):
        if tag == "tr" and self.row is not None:
            self.row["text"] = " ".join(" ".join(self.row["text"]).split())
            self.rows.append(self.row)
            self.row = None

def output(name, value):
    path = os.environ.get("GITHUB_OUTPUT")
    if not path:
        print(f"{name}={value}")
        return
    delimiter = "FW_WATCHER_EOF"
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"{name}<<{delimiter}\n{value}\n{delimiter}\n")

def main():
    html = fetch(PRODUCT_URL)
    parser = Rows()
    parser.feed(html)
    found = None
    for row in parser.rows:
        text = row["text"]
        vm = re.search(r"D850\s+Firmware\s+C\s*:\s*Ver\.?\s*([0-9]+(?:\.[0-9]+)+)", text, re.I)
        if not vm:
            continue
        links = [urljoin(PRODUCT_URL, x) for x in row["links"] if re.search(r"/(?:en/)?download/fw/\d+\.html", x)]
        if not links:
            raise ValueError("D850 firmware row found, but its download-page link could not be parsed")
        dm = re.search(r"\b(20\d{2}[/-]\d{1,2}[/-]\d{1,2})\b", text)
        found = (vm.group(1), dm.group(1) if dm else "not listed", links[0])
        break
    if not found:
        if re.search(r"D850\s+Firmware\s+C\s*:\s*Ver\.?\s*[0-9]", html, re.I):
            raise ValueError("Nikon page layout changed; firmware version is visible but row/link parsing failed")
        raise ValueError("Could not find D850 Firmware C on Nikon's official product page")

    version, release_date, download_page = found
    page = fetch(download_page)
    plain = " ".join(re.sub(r"<[^>]+>", " ", page).split())
    fm = re.search(r"\b(D850_[0-9]{4}\.bin)\b", plain, re.I)
    if not fm:
        raise ValueError("Could not extract the D850 firmware .bin filename from Nikon's download page")
    cm = re.search(r"(Changes from [0-9.]+ to [0-9.]+.*?)(?:\s+(?:Notes|Firmware|Download|Related)|$)", plain, re.I)
    body = [
        f"Official Nikon D850 C firmware: **{version}**", "",
        f"- Released: {release_date}",
        f"- Firmware file: {fm.group(1)}",
        f"- Nikon download page: {download_page}",
        f"- Product firmware list: {PRODUCT_URL}"
    ]
    if cm:
        body += ["", "### Changes", "", cm.group(1).strip()]
    output("version", version)
    output("tag", f"nikon-d850-v{version}")
    output("title", f"Nikon D850 C firmware {version}")
    output("body", "\n".join(body))
    print(f"Nikon D850 C firmware detected: {version} ({release_date})")

if __name__ == "__main__":
    try:
        main()
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
