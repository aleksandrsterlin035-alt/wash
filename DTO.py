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
    number: str | None = None
    status: str | None = None
    visit_date: str | None = None
    people_num: str | None = None
    people: str | None = None
    unit: str | None = None
    purpose: str | None = None
    creation_date: str | None = None

@dataclass
class ResultDTO:
    """Класс для представления результата обработки заявки."""
    number: str | None = None
    status: str | None = None
    visit_date: str | None = None
    creation_date: str | None = None
    facility: str | None = None
    persons: List[PersonDTO] | None = None
    creator: str | None = None
    purpose: str | None = None
    sent_for_approval: str | None = None
    processed_by: str | None = None
    note: str | None = None