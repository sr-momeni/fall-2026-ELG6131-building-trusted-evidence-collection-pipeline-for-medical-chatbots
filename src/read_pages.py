import re
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from htmldate import find_date


def find_title(soup):
    og = soup.find("meta", property="og:title")
    if og and og.get("content"):
        return og["content"].strip()
    if soup.h1:
        return soup.h1.get_text(strip=True)
    return soup.title.get_text(strip=True) if soup.title else None


def find_authority(soup, publisher):
    # the site's own name, else the website address
    tag = soup.find("meta", property="og:site_name")
    if tag and tag.get("content"):
        return tag["content"].strip()
    return publisher


def find_pdf_link(soup, url):
    links = soup.find_all("a", href=True)

    # usually a "download" button
    for a in links:
        if "download" in a.get_text().lower():
            return urljoin(url, a["href"])

    # otherwise any link to a .pdf file
    for a in links:
        if a["href"].lower().endswith(".pdf"):
            return urljoin(url, a["href"])

    return None


def original_url(url):
    # web.archive.org/web/20201223184347/http://www.nice.org.uk/... -> http://www.nice.org.uk/...
    m = re.search(r"web\.archive\.org/web/\d+[a-z_]*/(.+)", url)
    return m.group(1) if m else url


def read_page(html, url):
    soup = BeautifulSoup(html, "html.parser")
    return {
        "title": find_title(soup),
        "publisher": urlparse(original_url(url)).netloc.replace("www.", ""),
        "published": find_date(html, original_date=True),
        "last_updated": find_date(html, original_date=False),
        "pdf_url": find_pdf_link(soup, url),
    }