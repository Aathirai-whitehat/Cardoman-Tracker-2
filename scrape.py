"""Fetch cardamom auction prices from Spices Board pages and update data.json."""
import html, json, re, sys
import datetime as dt
from pathlib import Path
import requests

URLS = [
    "https://indianspices.com/trade/trade-notifications.html",
    "https://indianspices.com/trade/marketing-circulars.html",
]
DATA = Path(__file__).resolve().parent.parent / "data.json"
HEADERS = {"User-Agent": "Mozilla/5.0 (cardamom-tracker student project)"}

SMALL = re.compile(
    r"Date of Auction:\s*(\d{2}-[A-Za-z]{3}-\d{4}),\s*Auctioneer:\s*(.+?),\s*No\.of lots:\s*(\d+),"
    r"\s*Qty Arrived \(Kgs\):\s*([\d.]+),\s*Qty Sold \(Kgs\):\s*([\d.]+),"
    r"\s*Max Price \(Rs\./Kg\):\s*([\d.]+),\s*Avg\. Price \(Rs\./Kg\):\s*([\d.]+)")
LARGE = re.compile(
    r"Date:\s*(\d{2}-[A-Za-z]{3}-\d{4}),\s*Market:\s*(\w+),\s*Type:\s*(\w+),\s*Price \(Rs\./Kg\):\s*([\d.]+)")


def clean(page):
    t = re.sub(r"<(script|style).*?</\1>", " ", page, flags=re.S | re.I)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    return re.sub(r"\s+", " ", t)


def iso(d):
    return dt.datetime.strptime(d, "%d-%b-%Y").date().isoformat()


def parse(text):
    small = [dict(date=iso(m[0]), auctioneer=m[1].strip(), lots=int(m[2]), arrived=float(m[3]),
                  sold=float(m[4]), max=float(m[5]), avg=float(m[6])) for m in SMALL.findall(text)]
    large = [dict(date=iso(m[0]), market=m[1], type=m[2], price=float(m[3])) for m in LARGE.findall(text)]
    return small, large


def merge(old, new, key, keep):
    rows = {key(r): r for r in old}
    rows.update({key(r): r for r in new})
    return sorted(rows.values(), key=lambda r: r["date"], reverse=True)[:keep]


def main():
    small, large = [], []
    for url in URLS:
        try:
            r = requests.get(url, headers=HEADERS, timeout=30)
            r.raise_for_status()
            s, l = parse(clean(r.text))
            print(f"{url}: {len(s)} small, {len(l)} large rows")
            small += s
            large += l
        except Exception as e:
            print(f"WARNING {url}: {e}")
    if not small and not large:
        print("No prices found - the page layout may have changed.")
        sys.exit(1)
    data = json.loads(DATA.read_text()) if DATA.exists() else {"small": [], "large": []}
    data["small"] = merge(data["small"], small, lambda r: (r["date"], r["auctioneer"]), 300)
    data["large"] = merge(data["large"], large, lambda r: (r["date"], r["market"], r["type"]), 90)
    data["updated"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")
    DATA.write_text(json.dumps(data, indent=1))
    print("data.json updated")


if __name__ == "__main__":
    main()
