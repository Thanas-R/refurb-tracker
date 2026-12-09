import html
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(errors="replace")

ROOT = Path(__file__).parent
WATCHLIST = ROOT / "products.json"
RESEND_URL = "https://api.resend.com/emails"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "en-US,en;q=0.9",
}


def fetch(url: str) -> str:
    last_error = None
    for attempt in range(3):
        try:
            response = requests.get(url, headers=HEADERS, timeout=30)
            response.raise_for_status()
            return response.text
        except requests.RequestException as exc:
            last_error = exc
            if attempt < 2:
                time.sleep(2**attempt)
    raise RuntimeError(f"fetch failed: {last_error}")


def product_offers(page: str):
    pattern = r'<script[^>]+type="application/ld\+json"[^>]*>(.*?)</script>'
    for raw in re.findall(pattern, page, re.S):
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue

        items = data if isinstance(data, list) else [data]
        for item in items:
            if not isinstance(item, dict) or "offers" not in item:
                continue

            offers = item["offers"]
            if isinstance(offers, dict):
                offers = [offers]
            for offer in offers:
                if isinstance(offer, dict):
                    yield item, offer


def check_product(product: dict) -> dict:
    page = fetch(product["url"])
    name = product.get("name") or "Apple refurbished product"
    color = product.get("color")
    sku = product.get("sku")
    price = None
    in_stock = None

    for item, offer in product_offers(page):
        name = (item.get("name") or name).replace("\u2011", "-")
        if color is None:
            color = item.get("color")
        if sku is None:
            sku = offer.get("sku")
        if price is None and offer.get("price") is not None:
            try:
                price = float(offer["price"])
            except (TypeError, ValueError):
                pass

        availability = str(offer.get("availability", "")).rstrip("/").rsplit("/", 1)[-1].lower()
        if availability in {"instock", "limitedavailability"}:
            in_stock = True
            break
        if availability in {"outofstock", "soldout"}:
            in_stock = False

    return {
        "name": name,
        "color": (color or "Unknown").replace("\u2011", "-"),
        "sku": sku or "Unknown",
        "url": product["url"],
        "price": price,
        "in_stock": in_stock,
    }


def send_email(items: list[dict], api_key: str, to_addr: str, from_addr: str) -> None:
    checked_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    if len(items) == 1:
        item = items[0]
        price = f"${item['price']:,.2f}" if item["price"] is not None else "price unknown"
        subject = f"Apple refurb in stock: {item['color']}, {price}"
    else:
        subject = f"Apple refurb in stock ({len(items)} items)"

    text_lines = []
    html_items = []
    for item in items:
        price = f"${item['price']:,.2f}" if item["price"] is not None else "Price not listed"
        color = item["color"]
        sku = item["sku"]
        text_lines.append(
            f"{item['name']}\nColor: {color}\nPrice: {price}\nSKU: {sku}\n{item['url']}"
        )
        html_items.append(
            "<li>"
            f"<strong>{html.escape(item['name'])}</strong><br>"
            f"Color: {html.escape(color)}<br>"
            f"Price: {html.escape(price)}<br>"
            f"SKU: {html.escape(sku)}<br>"
            f'<a href="{html.escape(item["url"], quote=True)}">Open Apple product page</a>'
            "</li>"
        )

    text = "\n\n".join(text_lines) + f"\n\nChecked {checked_at}."
    body = (
        "<h2>Apple refurbished stock alert</h2>"
        f"<ul>{''.join(html_items)}</ul>"
        f"<p>Checked {html.escape(checked_at)}.</p>"
    )

    response = requests.post(
        RESEND_URL,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "from": from_addr,
            "to": [to_addr],
            "subject": subject,
            "text": text,
            "html": body,
        },
        timeout=30,
    )

    if response.status_code not in {200, 201}:
        raise RuntimeError(f"Resend error {response.status_code}: {response.text}")

    print(f"Email sent: {response.json().get('id', 'unknown id')}", flush=True)


def main() -> int:
    products = json.loads(WATCHLIST.read_text(encoding="utf-8"))
    if not isinstance(products, list) or not products:
        raise SystemExit("products.json must be a non-empty list")

    in_stock = []
    failures = 0

    for product in products:
        try:
            item = check_product(product)
        except Exception as exc:
            failures += 1
            print(f"ERROR {product.get('url')}: {exc}", file=sys.stderr, flush=True)
            continue

        state = "IN STOCK" if item["in_stock"] else "not in stock"
        if item["in_stock"] is None:
            state = "unknown availability"
        print(f"{state}: {item['name']}", flush=True)

        if item["in_stock"]:
            in_stock.append(item)

    if in_stock:
        if os.environ.get("DRY_RUN") == "1":
            print(json.dumps(in_stock, indent=2), flush=True)
            print("DRY_RUN is set, email not sent", flush=True)
        else:
            api_key = os.environ.get("RESEND_API_KEY")
            to_addr = os.environ.get("ALERT_TO")
            from_addr = os.environ.get("ALERT_FROM", "onboarding@resend.dev")

            if not api_key or not to_addr:
                print("Missing RESEND_API_KEY or ALERT_TO", file=sys.stderr, flush=True)
                return 1

            send_email(in_stock, api_key, to_addr, from_addr)

    if failures == len(products):
        print("All product checks failed", file=sys.stderr, flush=True)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
