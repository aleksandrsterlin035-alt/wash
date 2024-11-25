# dto.py
from dataclasses import dataclass
import datetime
from typing import List, Optional

@dataclass
class PersonDTO:
    """Класс для представления информации о человеке."""
    first_name: str  # Имя
    mid_name: str  # Отчество
    last_name: str  # Фамилия
    phone: str  # Телефон

@dataclass
class RequestDTO:
    """Класс для представления информации о заявке."""
    date: datetime.datetime  # Дата заявки
    places: List[str]  # Места (например, ГУК, УЛК и т.д.)
    persons: List[PersonDTO]  # Список лиц, связанных с заявкой
    owner: PersonDTO  # Владелец заявки

@dataclass
class ResultDTO:
    """Класс для представления результата обработки заявки."""
    number: str  # Номер заявки
    status: str  # Статус заявки
    visit_date: str  # Телефон
    creation_date: str  # Фамилия
    facility: str  # Имя
    persons: List[PersonDTO]  # Список людей, связанных с заявкой