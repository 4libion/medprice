import asyncio
from dataclasses import dataclass
from urllib.parse import urlencode

import httpx

from app.parsers.base import BaseParser, ParsedItem

CITY_IDS = {
    "almaty": 1913,
    "astana": 15789613,
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.103.kz/",
    "Origin": "https://www.103.kz",
}

# Рубрики 103.kz → название услуги
RUBRICS = {
    10182623: "Общий анализ крови",
    10182633: "Биохимический анализ крови",
    10182643: "Анализ мочи общий",
    10182653: "УЗИ брюшной полости",
    10182663: "МРТ головного мозга",
    10182673: "ЭКГ",
}


@dataclass
class PlaceInfo:
    place_id: int
    title: str
    lat: float
    lon: float


class Med103Parser(BaseParser):
    parser_key = "med103"

    async def get_place_ids(
        self, client: httpx.AsyncClient, rubric_id: int, city_id: int
    ) -> list[PlaceInfo]:
        """Шаг 1: получаем все клиники для рубрики через place.getForMap."""
        response = await client.post(
            "https://api2.103.kz/batch",
            data={
                "requests[0][url]": "https://api2.103.kz",
                "requests[0][method]": "GET",
                "requests[0][params][v]": "2.0",
                "requests[0][params][method]": "place.getForMap",
                "requests[0][params][rubricId]": rubric_id,
                "requests[0][params][cityId]": city_id,
                "requests[0][params][types][0]": "default",
                "requests[0][params][types][1]": "without_ps",
            },
        )
        response.raise_for_status()
        data = response.json()

        places = []
        content = data["response"][0]["content"]["response"]
        for item in content:
            places.append(
                PlaceInfo(
                    place_id=item["id"],
                    title=item["title"],
                    lat=item.get("lat", 0),
                    lon=item.get("lon", 0),
                )
            )
        return places

    async def get_prices_for_places(
        self,
        client: httpx.AsyncClient,
        place_ids: list[int],
        rubric_id: int,
        city_id: int,
        template_id: int,
    ) -> list[dict]:
        # httpx принимает повторяющиеся ключи через список туплов в content=

        form_data = [
            ("cityId", str(city_id)),
            ("rubricId", str(rubric_id)),
            ("templateId", str(template_id)),
            ("searchInNearestCities", "0"),
            ("limit", str(len(place_ids))),
        ]
        for pid in place_ids:
            form_data.append(("placesIds[]", str(pid)))

        response = await client.post(
            "https://gate-web.103.kz/aggregate/v1/catalog/places/data/",
            content=urlencode(form_data).encode(),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        response.raise_for_status()
        return response.json()["data"]["prices"]["data"]

    async def parse(self, url: str) -> list[ParsedItem]:
        """
        url формат: "almaty:10182623:10183683"
        (город:rubricId:templateId)
        """
        city_slug, rubric_id_str, template_id_str = url.split(":")
        rubric_id = int(rubric_id_str)
        template_id = int(template_id_str)
        city_id = CITY_IDS.get(city_slug, 1913)

        async with httpx.AsyncClient(headers=HEADERS, timeout=30) as client:
            # Шаг 1 — все клиники
            places = await self.get_place_ids(client, rubric_id, city_id)
            await asyncio.sleep(1)

            items = []
            # Шаг 2 — цены батчами по 20
            batch_size = 20
            for i in range(0, len(places), batch_size):
                batch = places[i : i + batch_size]
                place_ids = [p.place_id for p in batch]

                prices = await self.get_prices_for_places(
                    client, place_ids, rubric_id, city_id, template_id
                )

                for price_item in prices:
                    price_value = price_item.get("price", {}).get("data", {}).get("value")
                    if not price_value:
                        continue

                    items.append(
                        ParsedItem(
                            name_raw=price_item["title"],
                            price_kzt=float(price_value),
                            price_raw=f"{price_value} тенге",
                        )
                    )

                await asyncio.sleep(0.5)

        return items
