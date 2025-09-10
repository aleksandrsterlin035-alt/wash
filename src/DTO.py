# dto.py
from dataclasses import dataclass
from typing import List


@dataclass
class PersonDTO:
    """Класс для представления информации о человеке."""

    first_name: str  # Имя
    mid_name: str  # Отчество
    last_name: str  # Фамилия


@dataclass
class ApplicationFromTableDTO:
    """Класс для представления информации о заявке из общей таблицы заявок."""

    number: str
    status: str
    visit_date: str
    people_num: str
    people: str
    unit: str
    purpose: str
    creation_date: str


@dataclass
class ApplicationInfoDTO:
    """Класс для представления подробной информации об отдельной заявке."""

    number: str
    status: str
    visit_date: str
    creation_date: str
    facility: str
    persons: List[PersonDTO]
    creator: str
    purpose: str
    sent_for_approval: str
    processed_by: str
    note: str
    uuid: str = ""  # UUID заявки для операций