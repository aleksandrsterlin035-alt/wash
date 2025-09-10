#!/usr/bin/env python3
"""
Валидаторы для проверки данных.
Централизованная валидация входных данных.
"""

import re
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Union
from dataclasses import dataclass


@dataclass
class ValidationResult:
    """Результат валидации."""
    is_valid: bool
    errors: List[str]
    data: Any = None
    
    def add_error(self, error: str):
        """Добавляет ошибку валидации."""
        self.errors.append(error)
        self.is_valid = False


class BaseValidator:
    """Базовый класс для валидаторов."""
    
    def validate(self, data: Any) -> ValidationResult:
        """Валидирует данные."""
        result = ValidationResult(is_valid=True, errors=[], data=data)
        self._validate(data, result)
        return result
    
    def _validate(self, data: Any, result: ValidationResult):
        """Переопределяется в наследниках."""
        pass


class DateValidator(BaseValidator):
    """Валидатор дат."""
    
    def __init__(self, date_format: str = "%Y-%m-%d", min_days_ahead: int = 0, max_days_ahead: int = 365):
        self.date_format = date_format
        self.min_days_ahead = min_days_ahead
        self.max_days_ahead = max_days_ahead
    
    def _validate(self, data: Any, result: ValidationResult):
        if not isinstance(data, str):
            result.add_error("Date must be a string")
            return
        
        try:
            parsed_date = datetime.strptime(data, self.date_format).date()
            today = date.today()
            days_diff = (parsed_date - today).days
            
            if days_diff < self.min_days_ahead:
                result.add_error(f"Date must be at least {self.min_days_ahead} days in the future")
            
            if days_diff > self.max_days_ahead:
                result.add_error(f"Date must be no more than {self.max_days_ahead} days in the future")
            
            # Проверяем, что дата не в прошлом (кроме случаев, когда min_days_ahead = 0)
            if days_diff < 0 and self.min_days_ahead > 0:
                result.add_error("Date cannot be in the past")
            
            result.data = parsed_date
            
        except ValueError:
            result.add_error(f"Invalid date format. Expected: {self.date_format}")


class NameValidator(BaseValidator):
    """Валидатор имен."""
    
    def __init__(self, min_length: int = 2, max_length: int = 50, allow_numbers: bool = False):
        self.min_length = min_length
        self.max_length = max_length
        self.allow_numbers = allow_numbers
    
    def _validate(self, data: Any, result: ValidationResult):
        if not isinstance(data, str):
            result.add_error("Name must be a string")
            return
        
        data = data.strip()
        
        if len(data) < self.min_length:
            result.add_error(f"Name must be at least {self.min_length} characters long")
        
        if len(data) > self.max_length:
            result.add_error(f"Name must be no more than {self.max_length} characters long")
        
        if not self.allow_numbers and re.search(r'\d', data):
            result.add_error("Name cannot contain numbers")
        
        # Проверяем на наличие только пробелов
        if not data or data.isspace():
            result.add_error("Name cannot be empty or contain only spaces")
        
        result.data = data


class FIOValidator(BaseValidator):
    """Валидатор ФИО."""
    
    def _validate(self, data: Any, result: ValidationResult):
        if not isinstance(data, str):
            result.add_error("FIO must be a string")
            return
        
        parts = data.strip().split()
        
        if len(parts) < 2:
            result.add_error("FIO must contain at least first name and last name")
            return
        
        if len(parts) > 3:
            result.add_error("FIO must contain no more than 3 parts (last name, first name, middle name)")
            return
        
        # Валидируем каждую часть
        name_validator = NameValidator(min_length=2, max_length=30)
        for i, part in enumerate(parts):
            part_result = name_validator.validate(part)
            if not part_result.is_valid:
                result.add_error(f"Invalid {'last name' if i == 0 else 'first name' if i == 1 else 'middle name'}: {'; '.join(part_result.errors)}")
        
        if result.is_valid:
            result.data = {
                "lastname": parts[0],
                "firstname": parts[1],
                "middlename": parts[2] if len(parts) > 2 else ""
            }


class CorpsValidator(BaseValidator):
    """Валидатор корпусов."""
    
    def __init__(self, valid_corps: Dict[str, str]):
        self.valid_corps = valid_corps
    
    def _validate(self, data: Any, result: ValidationResult):
        if not isinstance(data, list):
            result.add_error("Corps must be a list")
            return
        
        if not data:
            result.add_error("At least one corps must be selected")
            return
        
        valid_corps = []
        for corp in data:
            if corp not in self.valid_corps:
                result.add_error(f"Invalid corps: {corp}")
            else:
                valid_corps.append(corp)
        
        if valid_corps:
            result.data = valid_corps


class RequestNumberValidator(BaseValidator):
    """Валидатор номера заявки."""
    
    def _validate(self, data: Any, result: ValidationResult):
        if not isinstance(data, str):
            result.add_error("Request number must be a string")
            return
        
        data = data.strip()
        
        if not data:
            result.add_error("Request number cannot be empty")
            return
        
        # Проверяем формат номера заявки (обычно числовой)
        if not re.match(r'^\d+$', data):
            result.add_error("Request number must contain only digits")
        
        result.data = data


class UserIDValidator(BaseValidator):
    """Валидатор ID пользователя."""
    
    def _validate(self, data: Any, result: ValidationResult):
        if not isinstance(data, int):
            result.add_error("User ID must be an integer")
            return
        
        if data <= 0:
            result.add_error("User ID must be positive")
            return
        
        result.data = data


class RequestDataValidator(BaseValidator):
    """Валидатор данных заявки."""
    
    def __init__(self, valid_corps: Dict[str, str]):
        self.valid_corps = valid_corps
    
    def _validate(self, data: Any, result: ValidationResult):
        if not isinstance(data, dict):
            result.add_error("Request data must be a dictionary")
            return
        
        # Валидируем дату
        if "visit_date" in data:
            date_validator = DateValidator()
            date_result = date_validator.validate(data["visit_date"])
            if not date_result.is_valid:
                result.add_error(f"Invalid visit date: {'; '.join(date_result.errors)}")
        
        # Валидируем корпуса
        if "corps" in data:
            corps_validator = CorpsValidator(self.valid_corps)
            corps_result = corps_validator.validate(data["corps"])
            if not corps_result.is_valid:
                result.add_error(f"Invalid corps: {'; '.join(corps_result.errors)}")
        
        # Валидируем посетителей
        if "visitors" in data:
            if not isinstance(data["visitors"], list):
                result.add_error("Visitors must be a list")
            else:
                fio_validator = FIOValidator()
                for i, visitor in enumerate(data["visitors"]):
                    visitor_result = fio_validator.validate(visitor)
                    if not visitor_result.is_valid:
                        result.add_error(f"Invalid visitor {i+1}: {'; '.join(visitor_result.errors)}")
        
        if result.is_valid:
            result.data = data


def validate_telegram_callback_data(data: str) -> ValidationResult:
    """Валидирует данные callback query."""
    result = ValidationResult(is_valid=True, errors=[], data=data)
    
    if not isinstance(data, str):
        result.add_error("Callback data must be a string")
        return result
    
    if len(data) > 64:  # Telegram limit
        result.add_error("Callback data too long (max 64 characters)")
    
    if not data.strip():
        result.add_error("Callback data cannot be empty")
    
    return result


def validate_message_text(text: str, max_length: int = 4096) -> ValidationResult:
    """Валидирует текст сообщения."""
    result = ValidationResult(is_valid=True, errors=[], data=text)
    
    if not isinstance(text, str):
        result.add_error("Message text must be a string")
        return result
    
    if len(text) > max_length:
        result.add_error(f"Message text too long (max {max_length} characters)")
    
    return result


# Готовые валидаторы для использования
date_validator = DateValidator()
fio_validator = FIOValidator()
request_number_validator = RequestNumberValidator()
user_id_validator = UserIDValidator()
