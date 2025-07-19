#!/usr/bin/env python3
"""
Библиотека для создания inline-календаря.
Источник: grcanosa https://github.com/grcanosa.

Обновлено: кнопки дат в прошлом (до сегодняшнего дня) сделаны неактивными,
поэтому пользователь не может выбрать прошедшую дату.
"""

import calendar
import datetime

from telegram import InlineKeyboardButton, InlineKeyboardMarkup


def create_callback_data(action, year, month, day):
    """Создает callback-данные для каждой кнопки."""
    return ";".join([action, str(year), str(month), str(day)])


def separate_callback_data(data):
    """Разбивает callback-данные."""
    return data.split(";")

def create_new_calendar(year: int | None = None, month: int | None = None, selected_dates: set[str] | None = None) -> InlineKeyboardMarkup:
    """Создает inline-календарь.

    Если день в прошлом (относительно текущей даты на момент генерации),
    соответствующая кнопка будет неактивна: на неё назначается callback
    с действием ``IGNORE``.

    Args:
        year: Год календаря. По умолчанию — текущий год.
        month: Месяц календаря. По умолчанию — текущий месяц.
        selected_dates: Множество выбранных дат в формате 'YYYY-MM-DD'.

    Returns:
        InlineKeyboardMarkup: Разметка Telegram-клавиатуры с календарём.
    """
    today = datetime.date.today()
    if year is None:
        year = today.year
    if month is None:
        month = today.month

    data_ignore = create_callback_data("IGNORE", year, month, 0)
    keyboard: list[list[InlineKeyboardButton]] = []

    # Заголовок месяца
    keyboard.append([
        InlineKeyboardButton(f"{calendar.month_name[month]} {year}", callback_data=data_ignore)
    ])

    # Заголовок дней недели
    keyboard.append([
        InlineKeyboardButton(d, callback_data=data_ignore)
        for d in ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
    ])

    # Дни месяца
    for week in calendar.monthcalendar(year, month):
        row: list[InlineKeyboardButton] = []
        for day in week:
            if day == 0:
                # Пустая ячейка
                row.append(InlineKeyboardButton(" ", callback_data=data_ignore))
                continue

            current = datetime.date(year, month, day)
            if current < today:
                # Прошедшая дата — показываем число, но без действия
                row.append(InlineKeyboardButton(str(day), callback_data=data_ignore))
            else:
                label = f"✅{day}" if selected_dates and f"{year}-{month:02d}-{day:02d}" in selected_dates else str(day)
                row.append(
                    InlineKeyboardButton(
                        label, callback_data=create_callback_data("DAY", year, month, day)
                    )
                )
        keyboard.append(row)

    # Переключение месяцев
    keyboard.append([
        InlineKeyboardButton("<", callback_data=create_callback_data("PREV-MONTH", year, month, 1)),
        InlineKeyboardButton(" ", callback_data=data_ignore),
        InlineKeyboardButton(">", callback_data=create_callback_data("NEXT-MONTH", year, month, 1)),
    ])
    keyboard.append([
        InlineKeyboardButton("Готово", callback_data="calendar_done")
    ])

    return InlineKeyboardMarkup(keyboard)


def process_calendar_selection(bot, update):
    """Вспомогательный обработчик для старых реализаций."""
    query = update.callback_query
    action, year, month, day = separate_callback_data(query.data)
    year, month, day = int(year), int(month), int(day)

    if action == "IGNORE":
        bot.answer_callback_query(callback_query_id=query.id)
        return False, None

    # Блокируем выбор прошедшей даты, даже если callback сформирован вручную
    if action == "DAY" and datetime.date(year, month, day) < datetime.date.today():
        bot.answer_callback_query(callback_query_id=query.id)
        return False, None

    if action == "DAY":
        bot.answer_callback_query(callback_query_id=query.id)
        return True, datetime.date(year, month, day)

    if action == "PREV-MONTH":
        bot.answer_callback_query(callback_query_id=query.id)
        new_date = datetime.date(year, month, 1) - datetime.timedelta(days=1)
        bot.edit_message_reply_markup(
            chat_id=query.message.chat_id,
            message_id=query.message.message_id,
            reply_markup=create_new_calendar(new_date.year, new_date.month, selected_dates=None),
        )
        return False, None

    if action == "NEXT-MONTH":
        bot.answer_callback_query(callback_query_id=query.id)
        new_date = datetime.date(year, month, 1) + datetime.timedelta(days=31)
        bot.edit_message_reply_markup(
            chat_id=query.message.chat_id,
            message_id=query.message.message_id,
            reply_markup=create_new_calendar(new_date.year, new_date.month, selected_dates=None),
        )
        return False, None

    bot.answer_callback_query(callback_query_id=query.id, text="Что-то пошло не так!")
    return False, None