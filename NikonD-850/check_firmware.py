#!/usr/bin/env python3
"""Read the D850 firmware entry from Nikon official Download Center."""
import os, re, sys, urllib.error, urllib.request
from html.parser import HTMLParser
from urllib.parse import urljoin

PRODUCT_URL = "https://downloadcenter.nikonimglib.com/en/products/359/D850.html"

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; firmware-watcher/1.0)"})
    with urllib.request.urlopen(req, timeout=30) as response:
        return response.read().decode("utf-8", "replace")

class PageEvents(HTMLParser):
    """Preserve text and links in document order; Nikon renders this section without tr rows."""
    def __init__(self):
        super().__init__()
        self.events = []
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.events.append(("link", href))
    def handle_data(self, data):
        value = " ".join(data.split())
        if value:
            self.events.append(("text", value))

def output(name, value):
    path = os.environ.get("GITHUB_OUTPUT")
    if not path:
        print(f"{name}={value}")
        return
    delimiter = "FW_WATCHER_EOF"
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"{name}<<{delimiter}\n{value}\n{delimiter}\n")

def main():
    parser = PageEvents()
    parser.feed(fetch(PRODUCT_URL))
    start = next((i for i, (kind, value) in enumerate(parser.events)
                  if kind == "text" and re.search(r"D850\\s+Firmware", value, re.I)), None)
    if start is None:
        raise ValueError("Could not find D850 Firmware entry in Nikon product-page text")
    section = parser.events[start:start + 50]
    section_text = " ".join(value for kind, value in section if kind == "text")
    vm = re.search(r"D850\\s+Firmware\\s+C\\s*:\\s*Ver\\.?\\s*([0-9]+(?:\\.[0-9]+)+)", section_text, re.I)
    if not vm:
        raise ValueError("Found D850 firmware entry but could not read C firmware version")
    download_page = None
    for kind, value in section:
        if kind == "text" and "Distortion Control Data" in value:
            break
        if kind == "link" and re.search(r"/(?:en/)?download/fw/\\d+\\.html", value):
            download_page = urljoin(PRODUCT_URL, value)
            break
    if not download_page:
        raise ValueError("Found D850 firmware version but could not locate its official download page")
    dm = re.search(r"\\b(20\\d{2}[/-]\\d{1,2}[/-]\\d{1,2})\\b", section_text)
    release_date = dm.group(1) if dm else "not listed"
    version = vm.group(1)
    page = fetch(download_page)
    plain = " ".join(re.sub(r"<[^>]+>", " ", page).split())
    fm = re.search(r"\\b(D850_[0-9]{4}\\.bin)\\b", plain, re.I)
    if not fm:
        raise ValueError("Could not extract D850 firmware .bin filename from Nikon download page")
    cm = re.search(r"(Changes from [0-9.]+ to [0-9.]+.*?)(?:\\s+(?:Notes|Firmware|Download|Related)|$)", plain, re.I)
    body = [f"Official Nikon D850 C firmware: **{version}**", "", f"- Released: {release_date}",
            f"- Firmware file: `{fm.group(1)}`", f"- Nikon download page: {download_page}",
            f"- Product firmware list: {PRODUCT_URL}"]
    if cm:
        body += ["", "### Changes", "", cm.group(1).strip()]
    output("version", version)
    output("tag", f"nikon-d850-v{version}")
    output("title", f"Nikon D850 C firmware {version}")
    output("body", "\\n".join(body))
    print(f"Nikon D850 C firmware detected: {version} ({release_date})")

if __name__ == "__main__":
    try:
        main()
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
