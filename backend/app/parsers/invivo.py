import asyncio
import re

import httpx
from bs4 import BeautifulSoup

from app.parsers.base import BaseParser, ParsedItem

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "X-Requested-With": "XMLHttpRequest",
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "Referer": "https://invivo.kz/ru/almaty/analyzes/",
}

# Города: slug → (region_id, city_slug_in_url)
CITY_CONFIG = {
    "almaty": (1, "almaty"),
    "astana": (28, "astana"),
    "shymkent": (46, "shymkent"),
    "atyrau": (6, "atyrau"),
}

API_URL = "https://invivo.kz/ru/ajax/{city}/a-and-c-search-with-panels/"


class InVivoParser(BaseParser):
    """
    Parser for InVivo laboratory (invivo.kz).

    Uses internal AJAX API that returns JSON with HTML inside 'data' field.
    Supports pagination via 'showed' parameter.
    City selection is done via session cookie set by /ru/region/set/{id}.

    Returns ~1166 services for Almaty.
    """

    parser_key = "invivo"

    async def parse(self, url: str) -> list[ParsedItem]:
        """
        url format: https://invivo.kz/ru/almaty/analyzes/
        We extract city from url and use the AJAX API.
        """
        # Извлекаем город из URL
        city_match = re.search(r"/ru/(\w+)/analyzes/", url)
        city_slug = city_match.group(1) if city_match else "almaty"

        city_info = CITY_CONFIG.get(city_slug, (1, "almaty"))
        region_id, api_city = city_info

        items: list[ParsedItem] = []

        async with httpx.AsyncClient(
            headers=HEADERS,
            timeout=30,
            follow_redirects=True,
            verify=False,
        ) as client:
            # Устанавливаем сессию для города
            await client.get(
                f"https://invivo.kz/ru/region/set/{region_id}",
                params={"next": f"/ru/{api_city}/analyzes/"},
            )
            await asyncio.sleep(0.5)

            # Пагинация: собираем все страницы
            showed: list[int] = []
            page = 0

            while True:
                params = {
                    "service_type": "res",
                    "categories": "[]",
                    "showed": str(showed).replace(" ", ""),
                    "all": "true",
                    "_": "1782589873479",
                }

                response = await client.get(
                    API_URL.format(city=api_city),
                    params=params,
                )
                response.raise_for_status()
                data = response.json()

                html = data.get("data", "")
                for_show = data.get("for_show", [])
                is_last = data.get("last", True)

                # Парсим HTML
                new_items = self._parse_html(html)
                items.extend(new_items)

                page += 1
                print(f"    Страница {page}: +{len(new_items)} услуг (всего {len(items)})")

                if is_last or not for_show:
                    break

                # Добавляем индексы показанных элементов
                showed.extend(for_show)
                await asyncio.sleep(0.3)

        return items

    def _parse_html(self, html: str) -> list[ParsedItem]:
        """Парсит HTML из поля data."""
        soup = BeautifulSoup(html, "html.parser")
        items = []

        for block in soup.select(".results-analyzes-item"):
            # Название
            name_tag = block.select_one(".results-analyzes-name")
            if not name_tag:
                continue
            name_raw = name_tag.get_text(strip=True)
            if not name_raw:
                continue

            # Цена: "8 100 ₸" → убираем неразрывные пробелы и ₸
            price_tag = block.select_one(".results-analyzes-price p")
            if not price_tag:
                continue
            price_raw = price_tag.get_text(strip=True)
            price_clean = re.sub(r"[^\d]", "", price_raw)
            if not price_clean:
                continue
            price_kzt = float(price_clean)

            # Срок выполнения из span внутри .results-analyzes-about
            duration_days = None
            about = block.select_one(".results-analyzes-about")
            if about:
                for span in about.find_all("span"):
                    text = span.get_text(strip=True)
                    m = re.search(r"Срок:\s*(\d+)", text)
                    if m:
                        duration_days = int(m.group(1))
                        break

            items.append(
                ParsedItem(
                    name_raw=name_raw,
                    price_kzt=price_kzt,
                    price_raw=price_raw,
                    duration_days=duration_days,
                )
            )

        return items
