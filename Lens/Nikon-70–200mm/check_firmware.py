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

    page_text = " ".join(value for kind, value in parser.events if kind == "text")
    lens_pattern = re.escape(LENS_NAME)
    version_patterns = (
        re.compile(
            r"(?:Firmware|Прошивка)\\s+" + lens_pattern + r"\\s+Ver\\.?\\s*([0-9]+(?:\\.[0-9]+)+)",
            re.IGNORECASE,
        ),
        re.compile(
            lens_pattern + r"\\s+(?:Firmware|Прошивка)\\s+Ver\\.?\\s*([0-9]+(?:\\.[0-9]+)+)",
            re.IGNORECASE,
        ),
    )
    version_match = next(
        (match for pattern in version_patterns if (match := pattern.search(page_text))),
        None,
    )
    if not version_match:
        raise ValueError("Could not find the Nikon lens firmware version row")

    download_page = next(
        (
            urljoin(PRODUCT_URL, value)
            for kind, value in parser.events
            if kind == "link" and re.search(r"/(?:en/)?download/fw/\\d+\\.html", value)
        ),
        None,
    )
    if not download_page:
        raise ValueError("Found the lens firmware version but could not locate its official download page")

    version = version_match.group(1)
    date_match = re.search(
        r"(?:Firmware|Прошивка)\\s+" + lens_pattern + r".{0,80}?\\b(20\\d{2}/\\d{1,2}/\\d{1,2})\\b",
        page_text,
        re.IGNORECASE,
    )
    release_date = date_match.group(1) if date_match else "not listed"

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
