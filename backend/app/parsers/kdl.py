import asyncio
import re

import httpx
from bs4 import BeautifulSoup

from app.parsers.base import BaseParser, ParsedItem

CITY_URLS = {
    "astana": "https://www.kdlolymp.kz/pricelist/astana",
    "almaty": "https://www.kdlolymp.kz/pricelist/almaty",
    "shymkent": "https://www.kdlolymp.kz/pricelist/shymkent",
    "atyrau": "https://www.kdlolymp.kz/pricelist/atyrau",
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}

CATEGORIES = [
    "Гематология",
    "Профили",
    "Биохимия",
    "Гормоны",
    "Иммунология",
    "Инфекции",
    "Онкомаркеры",
    "Аллергология",
    "Генетика",
    "Микробиология",
    "Цитология",
    "Гистология",
    "Коагулология",
    "Урология",
    "Паразитология",
]


class KDLParser(BaseParser):
    parser_key = "kdl"

    async def parse(self, url: str) -> list[ParsedItem]:
        async with httpx.AsyncClient(headers=HEADERS, timeout=30, follow_redirects=True) as client:
            response = await client.get(url)
            response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")
        items = []

        for link in soup.select("a[href*='/services/']"):
            text = link.get_text(" ", strip=True)

            text = text.replace("В корзину", "").strip()

            price_match = re.search(r"([\d\s]+)\s*₸", text)
            if not price_match:
                continue

            price_raw = price_match.group(0).strip()
            price_kzt = float(re.sub(r"\s+", "", price_match.group(1)))

            text_without_price = text[: price_match.start()].strip()

            duration_days = None
            duration_match = re.search(r"(\d+)(?:-\d+)?\s*д(?:ень|ня|ней)", text_without_price)
            if duration_match:
                duration_days = int(duration_match.group(1))
                text_without_price = text_without_price[: duration_match.start()].strip()

            name_raw = _extract_name(text_without_price)

            if name_raw:
                items.append(
                    ParsedItem(
                        name_raw=name_raw,
                        price_kzt=price_kzt,
                        price_raw=price_raw,
                        duration_days=duration_days,
                    )
                )

        await asyncio.sleep(1)
        return items


def _extract_name(text: str) -> str:
    for category in CATEGORIES:
        if category in text:
            text = text.replace(category, "").strip()
    return text.strip()
