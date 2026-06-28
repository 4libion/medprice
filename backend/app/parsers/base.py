from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class ParsedItem:
    name_raw: str
    price_kzt: float | None
    price_raw: str | None = None
    duration_days: int | None = None


class BaseParser(ABC):
    """
    Каждый парсер реализует только логику извлечения данных со своего сайта.
    Сохранение в БД — через ParserService, не здесь.
    """

    parser_key: str  # "kdl", "invitro", "helix"

    @abstractmethod
    async def parse(self, url: str) -> list[ParsedItem]:
        """Принимает URL источника, возвращает список спарсенных позиций."""
        ...
