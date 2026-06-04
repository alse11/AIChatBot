import logging
import asyncio
import os

from aiogram import Bot, Dispatcher
from aiogram.types import Message
from aiogram.filters import Command

# Импортируем функции из weeek_api
from weeek_api import (
    ask_bot,
    setup_vector_store
)
from dotenv import load_dotenv

load_dotenv()
# Настройка логов
logging.basicConfig(level=logging.INFO)

# Конфигурация Telegram
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")  # Ваш токен

# Инициализация бота
bot = Bot(token=TELEGRAM_TOKEN)
dp = Dispatcher()

# Глобальные переменные для векторной базы
collection = None
encoder = None


# ========== КОМАНДЫ БОТА ==========

@dp.message(Command("start"))
async def cmd_start(message: Message):
    """Приветственное сообщение"""
    await message.answer(
        "👋 Привет! Я бот поддержки «Даркстор у дома».\n\n"
        "Я обучен на нашей базе знаний в Weeek. Вы можете задать мне вопросы:\n"
        "📍 Где находится склад?\n"
        "📦 Как распределить SKU?\n"
        "🕒 До скольки работает приёмка?\n"
        "🔌 Как настроить интеграцию с Ozon/WB?\n"
        "💰 Стоимость отгрузки и аутсорс логистики\n\n"
        "Просто напишите свой вопрос — я постараюсь ответить!"
    )


@dp.message(Command("help"))
async def cmd_help(message: Message):
    """Справка"""
    await message.answer(
        "🔍 Что я умею:\n"
        "- Отвечать на вопросы по нашей базе знаний\n"
        "- Находить информацию в документации Weeek\n"
        "- Помогать с онбордингом новых клиентов\n\n"
        "Если я не знаю ответа — скажу об этом честно, а вы всегда можете обратиться к менеджеру."
    )


@dp.message()
async def answer_question(message: Message):
    """Обработка любого текстового сообщения как вопроса"""
    global collection, encoder

    # Проверяем, что база знаний загружена
    if collection is None or encoder is None:
        await message.answer(
            "⚠️ База знаний ещё загружается. Подождите пару секунд и повторите вопрос."
        )
        return

    # Отправляем уведомление о начале обработки
    thinking_msg = await message.answer("🤔 Думаю... Ищу ответ в базе знаний...")

    try:
        # Получаем ответ от нашего RAG-пайплайна
        answer = ask_bot(collection, encoder, message.text)

        # Отправляем ответ
        await thinking_msg.delete()
        await message.answer(answer)

    except Exception as e:
        logging.error(f"Ошибка при обработке вопроса: {e}")
        await thinking_msg.edit_text(
            "😔 Произошла ошибка. Пожалуйста, попробуйте позже или обратитесь к менеджеру."
        )


# ========== ФУНКЦИЯ ДЛЯ ЗАПУСКА ==========
async def start_bot(collection_obj, encoder_obj):
    """Запускает Telegram-бота с переданной векторной базой"""
    global collection, encoder
    collection = collection_obj
    encoder = encoder_obj

    logging.info("Telegram-бот запущен и готов к работе")
    await dp.start_polling(bot)


# ========== ТОЧКА ВХОДА ==========
if __name__ == "__main__":
    async def main():
        # Загружаем базу знаний
        collection, encoder = setup_vector_store()

        if collection and encoder:
            await start_bot(collection, encoder)
        else:
            logging.error("Не удалось загрузить базу знаний. Бот не запущен.")


    asyncio.run(main())