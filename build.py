import datetime
import html
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

SOURCE = "https://shevdesk.com/tstore/yml/d0fc956c4204a3746388cc2319214c2a.yml"
SKIP = re.compile(r"ОУТЛЕТ|Б/У|предзаказ", re.I)


def fetch(url, attempts=4):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(request, timeout=40) as response:
                return response.read()
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            if attempt == attempts:
                raise
            delay = 5 * 2 ** attempt
            print(f"attempt {attempt} failed: {error}, retrying in {delay} s", file=sys.stderr)
            time.sleep(delay)


def plain(text):
    text = re.sub(r"<br\s*/?>", "\n", html.unescape(text))
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    return re.sub(r"\s+", " ", text).strip()[:4900]


def main(target):
    root = ET.fromstring(fetch(SOURCE))
    items = []
    for offer in root.iter("offer"):
        get = lambda tag: (offer.findtext(tag) or "").strip()
        title = get("name") or get("model")
        pictures = [p.text.strip() for p in offer.findall("picture") if p.text]
        if SKIP.search(title) or not pictures:
            continue
        price = float(get("price"))
        old_price = float(get("oldprice") or 0)
        is_sale = old_price > price
        count = get("count")
        fields = [
            ("g:id", offer.get("id")),
            ("g:title", title[:150]),
            ("g:description", plain(get("description")) or title),
            ("g:link", get("url")),
            ("g:image_link", pictures[0]),
            *[("g:additional_image_link", p) for p in pictures[1:10]],
            ("g:availability", "out_of_stock" if count == "0" else "in_stock"),
            ("g:price", f"{old_price if is_sale else price:.2f} BYN"),
            *([("g:sale_price", f"{price:.2f} BYN")] if is_sale else []),
            ("g:brand", "Shev Desk"),
            ("g:condition", "new"),
            ("g:identifier_exists", "no"),
        ]
        items.append("<item>" + "".join(f"<{k}>{escape(v)}</{k}>" for k, v in fields) + "</item>")
        print(f"{price:7.2f}  {count:>4}  {title}")
    if len(items) < 10:
        sys.exit(f"only {len(items)} items, feed not written")
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:g="http://base.google.com/ns/1.0"><channel>'
        "<title>Shev Desk</title><link>https://www.shevdesk.com</link>"
        f"<description>Shev Desk</description><lastBuildDate>{datetime.date.today()}</lastBuildDate>\n" + "\n".join(items) + "\n</channel></rss>\n"
    )
    ET.fromstring(xml)
    with open(target, "w", encoding="utf-8") as file:
        file.write(xml)
    print(len(items), "items")


main(sys.argv[1])
