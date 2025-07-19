#!/bin/bash

echo "Останавливаем и удаляем контейнеры и volume..."
docker compose down -v

echo "Собираем и запускаем контейнеры в фоне..."
docker compose up -d --build

echo "Выполняем скрипт создания таблиц..."
docker compose exec bot python3 src/create_tables.py

