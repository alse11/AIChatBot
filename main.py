#!/usr/bin/env python3
"""
Точка входа в приложение.
Поддерживает Telegram и ВКонтакте.
"""

import asyncio
import logging
import sys
import os

from weeek_api import setup_vector_store
# Выбор платформы через переменную окружения
# PLATFORM=telegram python main.py
# PLATFORM=vk python main.py
PLATFORM = "vk"



# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    """Главная функция"""
    logger.info(f"🚀 Запуск системы Даркстор Бот (платформа: {PLATFORM})...")

    # Шаг 1: Загружаем базу знаний из Obsidian
    logger.info("📚 Загрузка базы знаний из Obsidian...")
    collection, encoder = setup_vector_store()

    if not collection or not encoder:
        logger.error("❌ Не удалось загрузить базу знаний")
        return

    logger.info("✅ База знаний успешно загружена")

    # Шаг 2: Запускаем бота на выбранной платформе
    if PLATFORM == "telegram":
        logger.info("🤖 Запуск Telegram-бота...")
        from bot import start_bot
        asyncio.run(start_bot(collection, encoder))

    elif PLATFORM == "vk":
        logger.info("🤖 Запуск ВК-бота...")
        from vk_bot import run_vk_bot
        run_vk_bot(collection, encoder)

    else:
        logger.error(f"❌ Неизвестная платформа: {PLATFORM}")
        logger.info("Используйте: PLATFORM=telegram или PLATFORM=vk")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        logger.info("👋 Программа остановлена пользователем")
    except Exception as e:
        logger.exception(f"❌ Непредвиденная ошибка: {e}")
        sys.exit(1)