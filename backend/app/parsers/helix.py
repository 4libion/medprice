import asyncio
import re

import httpx
from bs4 import BeautifulSoup

from app.parsers.base import BaseParser, ParsedItem

CITY_URLS = {
    "almaty": "https://helix.ru/almaty/catalog/190-vse-analizy",
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}


class HelixParser(BaseParser):
    parser_key = "helix"

    async def parse(self, url: str) -> list[ParsedItem]:
        async with httpx.AsyncClient(headers=HEADERS, timeout=30) as client:
            response = await client.get(url)
            response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")
        items = []

        # Структура: <a href="/catalog/item/...">Тип Код Название Цена ₸ ... В корзину</a>
        for link in soup.select("a[href*='/catalog/item/']"):
            text = link.get_text(" ", strip=True)
            text = text.replace("В корзину", "").strip()

            # Цена: число перед ₸ (дублируется — берём первое)
            price_matches = re.findall(r"([\d\s]+)\s*₸", text)
            if not price_matches:
                continue

            price_raw = price_matches[0].strip() + " ₸"
            price_kzt = float(re.sub(r"\s+", "", price_matches[0]))

            # Убираем цены из текста
            text_clean = re.sub(r"[\d\s]+₸", "", text).strip()

            # Срок выполнения
            duration_days = None
            duration_match = re.search(r"До\s+(\d+)\s*(?:суток|дн|часов)", text_clean)
            if duration_match:
                duration_days = int(duration_match.group(1))

            # Убираем "До X суток...", "Анализ", "Комплекс", код типа "02-001"
            name_raw = re.sub(r"До\s+[\d:]+[^.]*\.?", "", text_clean)
            name_raw = re.sub(r"^(Анализ|Комплекс)\s+", "", name_raw)
            name_raw = re.sub(r"^\d{2}-\d{3}\s+", "", name_raw)
            name_raw = re.sub(r"Указанный срок.*", "", name_raw)
            name_raw = name_raw.strip()

            if name_raw and price_kzt > 0:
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
