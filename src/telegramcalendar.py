#!/usr/bin/env python3
"""
Библиотека для создания inline‑календаря.
Источник: grcanosa https://github.com/grcanosa.
"""

import calendar
import datetime

from telegram import InlineKeyboardButton, InlineKeyboardMarkup


def create_callback_data(action, year, month, day):
    """Создает callback данные для каждой кнопки."""
    return ";".join([action, str(year), str(month), str(day)])


def separate_callback_data(data):
    """Разбивает callback данные."""
    return data.split(";")


def create_calendar(year=None, month=None):
    """
    Создает inline‑календарь для выбранного года и месяца.
    Если год или месяц не заданы, используется текущий.

    :param year: Год (int)
    :param month: Месяц (int)
    :return: InlineKeyboardMarkup с календарем.
    """
    now = datetime.datetime.now()
    if year is None:
        year = now.year
    if month is None:
        month = now.month
    data_ignore = create_callback_data("IGNORE", year, month, 0)
    keyboard = []
    # Первая строка – название месяца и год
    row = []
    row.append(InlineKeyboardButton(calendar.month_name[month] + " " + str(year), callback_data=data_ignore))
    keyboard.append(row)
    # Вторая строка – названия дней недели
    row = []
    for d in ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]:
        row.append(InlineKeyboardButton(d, callback_data=data_ignore))
    keyboard.append(row)
    # Формирование дней месяца
    month_calendar = calendar.monthcalendar(year, month)
    for week in month_calendar:
        row = []
        for day in week:
            if day == 0:
                row.append(InlineKeyboardButton(" ", callback_data=data_ignore))
            else:
                row.append(InlineKeyboardButton(str(day), callback_data=create_callback_data("DAY", year, month, day)))
        keyboard.append(row)
    # Последняя строка – переключение месяца
    row = []
    row.append(InlineKeyboardButton("<", callback_data=create_callback_data("PREV-MONTH", year, month, 1)))
    row.append(InlineKeyboardButton(" ", callback_data=data_ignore))
    row.append(InlineKeyboardButton(">", callback_data=create_callback_data("NEXT-MONTH", year, month, 1)))
    keyboard.append(row)
    return InlineKeyboardMarkup(keyboard)


def process_calendar_selection(bot, update):
    """
    Обрабатывает callback_query календаря.
    При выборе дня (action = DAY) возвращает (True, выбранная дата).
    При нажатии на кнопки переключения месяца обновляет календарь.

    :param bot: Объект бота.
    :param update: Update от CallbackQueryHandler.
    :return: Кортеж (True/False, дата/None)
    """
    query = update.callback_query
    data = query.data
    action, year, month, day = separate_callback_data(data)
    year = int(year)
    month = int(month)
    day = int(day)
    if action == "IGNORE":
        bot.answer_callback_query(callback_query_id=query.id)
        return False, None
    elif action == "DAY":
        bot.answer_callback_query(callback_query_id=query.id)
        return True, datetime.date(year, month, day)
    elif action == "PREV-MONTH":
        bot.answer_callback_query(callback_query_id=query.id)
        new_date = datetime.date(year, month, 1) - datetime.timedelta(days=1)
        bot.edit_message_reply_markup(chat_id=query.message.chat_id,
                                      message_id=query.message.message_id,
                                      reply_markup=create_calendar(new_date.year, new_date.month))
        return False, None
    elif action == "NEXT-MONTH":
        bot.answer_callback_query(callback_query_id=query.id)
        new_date = datetime.date(year, month, 1) + datetime.timedelta(days=31)
        bot.edit_message_reply_markup(chat_id=query.message.chat_id,
                                      message_id=query.message.message_id,
                                      reply_markup=create_calendar(new_date.year, new_date.month))
        return False, None
    else:
        bot.answer_callback_query(callback_query_id=query.id, text="Что-то пошло не так!")
        return False, None