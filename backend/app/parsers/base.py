from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class ParsedItem:
    name_raw: str
    price_kzt: float | None
    price_raw: str | None = None
    duration_days: int | None = None


class BaseParser(ABC):
    parser_key: str

    @abstractmethod
    async def parse(self, url: str) -> list[ParsedItem]:
        ...
