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
    number: Optional[str] = "№"  # Номер заявки
    status: Optional[str] = "Статус заявки"  # Статус заявки
    phone: Optional[str] = "Телефон"  # Телефон
    surname: Optional[str] = "Фамилия"  # Фамилия
    name: Optional[str] = "Имя"  # Имя
    patronymic: Optional[str] = "Отчество"  # Отчество
    email: Optional[str] = "Email"  # Email
    organisation: Optional[str] = "Организация"  # Организация
    parsec_number: Optional[str] = "Номер в parsec"  # Номер в системе parsec