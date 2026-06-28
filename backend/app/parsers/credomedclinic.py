import asyncio
import re

import httpx
from bs4 import BeautifulSoup

from app.parsers.base import BaseParser, ParsedItem


class CredoMedParser(BaseParser):
    """
    Parser for Credo Med clinic (cmclinic.kz).
    Single HTML page, one table:
    Код | Название услуги | Категории | Цена | Тег
    Price format: 7'000 (apostrophe as thousands separator)
    """

    parser_key = "credomedclinic"

    async def parse(self, url: str) -> list[ParsedItem]:
        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
            response = await client.get(
                url,
                headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"},
            )
            response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")
        table = soup.find("table")
        if not table:
            return []

        items: list[ParsedItem] = []

        for row in table.find_all("tr"):
            cols = row.find_all("td")
            if len(cols) < 4:
                continue

            name_raw = cols[1].get_text(strip=True)
            price_raw = cols[3].get_text(strip=True)

            if not name_raw or not price_raw:
                continue

            # Нормализуем название: убираем двойные пробелы и точку в конце
            name_raw = re.sub(r"\s+", " ", name_raw).strip().rstrip(".")

            # Убираем апостроф-разделитель тысяч: 7'000 → 7000
            price_clean = re.sub(r"[^\d]", "", price_raw)
            if not price_clean:
                continue

            items.append(
                ParsedItem(
                    name_raw=name_raw,
                    price_kzt=float(price_clean),
                    price_raw=price_raw,
                    duration_days=None,
                )
            )

        await asyncio.sleep(1)
        return items
