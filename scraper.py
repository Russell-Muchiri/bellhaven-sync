import json, re, time, pathlib
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

BASE = "https://analyst-assessment-production.up.railway.app"
OUT = pathlib.Path("data")


def get_html(url):
    r = requests.get(urljoin(BASE, url), timeout=30)
    r.raise_for_status()
    r.encoding = "utf-8"
    time.sleep(0.2)          
    return r.text


def community_links(soup):
    """Links like /communities/some-slug (not the bare /communities)."""
    return [a["href"] for a in soup.find_all("a", href=True)
            if a["href"].startswith("/communities/") and len(a["href"]) > len("/communities/")]


def parse_list_page(html):
    soup = BeautifulSoup(html, "html.parser")
    cards = []
    for card in soup.select("div.card"):
        link = card.select_one("h3 a")
        cards.append({
            "name": link.get_text(strip=True),
            "path": link["href"],
            "city_state": card.select_one(".city").get_text(strip=True),
        })
    next_href = None
    for a in soup.select(".pager a"):
        if "next" in a.get_text().lower():
            next_href = a["href"]
    return cards, next_href


def parse_detail_page(html):
    soup = BeautifulSoup(html, "html.parser")
    rec = {"name": soup.select_one("h1").get_text(strip=True), "warnings": []}
    fields = {}
    for dt in soup.select("dl.detail dt"):
        fields[dt.get_text(strip=True).lower()] = dt.find_next_sibling("dd")

    addr = fields.get("address")
    lines = list(addr.stripped_strings) if addr else []
    m = re.match(r"^(.*?),\s*([A-Z]{2})\s+(\d{5})(?:-\d{4})?$", lines[-1]) if lines else None
    if m:
        rec["street"] = ", ".join(lines[:-1])
        rec["city"], rec["state"], rec["zip"] = m.group(1), m.group(2), m.group(3)
    else:
        rec.update(street=None, city=None, state=None, zip=None)
        rec["warnings"].append("could not parse address")

    offer = fields.get("care offerings")
    rec["care_offerings"] = [b.get_text(strip=True) for b in offer.select(".badge")] if offer else []
    for key in ("administrator", "phone"):
        rec[key] = fields[key].get_text(strip=True) if key in fields else None
    return rec


def scrape_all():
    listed, url, pages, declared = {}, urljoin(BASE, "/communities"), 0, None
    while url and pages < 20:                       # guard against endless loops
        html = get_html(url)
        if declared is None:
            m = re.search(r"(\d+) communities listed", html)
            declared = int(m.group(1)) if m else None
        cards, nxt = parse_list_page(html)
        for c in cards:
            listed[c["path"]] = c
        url = urljoin(url, nxt) if nxt else None
        pages += 1

    home = set(community_links(BeautifulSoup(get_html("/"), "html.parser")))
    paths = list(listed) + sorted(p for p in home if p not in listed)

    records = []
    for p in paths:
        rec = parse_detail_page(get_html(p))
        rec.update(path=p, url=urljoin(BASE, p),
                   in_directory=p in listed, on_homepage=p in home)
        card = listed.get(p)
        if card and rec["city"] and card["city_state"] != f'{rec["city"]}, {rec["state"]}':
            rec["warnings"].append("list page and detail page disagree on city/state")
        records.append(rec)
    return records, declared, pages


if __name__ == "__main__":
    records, declared, pages = scrape_all()
    OUT.mkdir(exist_ok=True)
    (OUT / "website_locations.json").write_text(
        json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")

    in_dir = sum(r["in_directory"] for r in records)
    print(f"directory pages read : {pages}")
    print(f"directory says       : {declared} communities")
    print(f"directory actually   : {in_dir}")
    print(f"total locations      : {len(records)}")
    print("NOT in directory     :", [r["name"] for r in records if not r["in_directory"]])
    print("duplicate paths      :", len(records) - len({r["path"] for r in records}))
    for r in records:
        if r["warnings"]:
            print("WARNING", r["name"], r["warnings"])
    print()
    for r in records[:5] + records[-3:]:
        print(r["name"], "|", r["street"], "|", r["city"], r["state"], r["zip"],
              "|", r["care_offerings"], "|", r["phone"])
