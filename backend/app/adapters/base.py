from abc import ABC, abstractmethod
from datetime import datetime

from app.schemas import Item


class SourceAdapter(ABC):
    name: str

    @abstractmethod
    def fetch(self, since: datetime | None) -> list[Item]:
        ...
