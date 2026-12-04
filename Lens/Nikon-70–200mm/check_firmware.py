#!/usr/bin/env python3
"""Read the official Nikon lens firmware entry and expose GitHub Actions outputs."""
import os
import re
import sys
import urllib.error
import urllib.request
from html.parser import HTMLParser
from urllib.parse import urljoin

PRODUCT_URL = "https://downloadcenter.nikonimglib.com/en/products/350/AF-S_NIKKOR_70-200mm_f_28E_FL_ED_VR.html"
LENS_NAME = "AF-S NIKKOR 70-200mm f/2.8E FL ED VR"


def fetch(url):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; firmware-watcher/1.0)"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8", "replace")


class PageEvents(HTMLParser):
    """Preserve text and links in document order."""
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
    with open(path, "a", encoding="utf-8") as file:
        file.write(f"{name}<<{delimiter}\n{value}\n{delimiter}\n")


def main():
    parser = PageEvents()
    parser.feed(fetch(PRODUCT_URL))

    start = next(
        (
            index
            for index, (kind, value) in enumerate(parser.events)
            if kind == "text"
            and LENS_NAME.casefold() in value.casefold()
            and "firmware" in value.casefold()
        ),
        None,
    )
    if start is None:
        raise ValueError(f"Could not find the {LENS_NAME} firmware entry on Nikon's product page")

    section = parser.events[start:start + 35]
    section_text = " ".join(value for kind, value in section if kind == "text")

    version_match = re.search(
        r"(?:Firmware\\s*)?Ver\\.?\\s*([0-9]+(?:\\.[0-9]+)+)",
        section_text,
        re.IGNORECASE,
    )
    if not version_match:
        raise ValueError("Found the Nikon lens entry but could not read its firmware version")

    download_page = None
    for kind, value in section:
        if kind == "link" and re.search(r"/(?:en/)?download/fw/\\d+\\.html", value):
            download_page = urljoin(PRODUCT_URL, value)
            break
    if not download_page:
        raise ValueError("Found the lens firmware version but could not locate its official download page")

    date_match = re.search(r"\\b(20\\d{2}/\\d{1,2}/\\d{1,2})\\b", section_text)
    release_date = date_match.group(1) if date_match else "not listed"
    version = version_match.group(1)

    body = [
        f"Official Nikon {LENS_NAME} lens firmware: **{version}**",
        "",
        f"- Released: {release_date}",
        f"- Nikon download page: {download_page}",
        f"- Nikon product firmware list: {PRODUCT_URL}",
        "",
        "The lens firmware is updated through a compatible Nikon camera. Nikon lists the D850 as compatible.",
    ]

    output("version", version)
    output("tag", f"nikon-70-200mm-v{version}")
    output("title", f"Nikon 70-200mm lens firmware {version}")
    output("body", "\n".join(body))
    print(f"Nikon {LENS_NAME} firmware detected: {version} ({release_date})")


if __name__ == "__main__":
    try:
        main()
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
