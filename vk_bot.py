import logging
import os
import time
import threading
from vk_api import VkApi
from vk_api.bot_longpoll import VkBotLongPoll, VkBotEventType
from weeek_api import setup_vector_store, ask_bot
from dotenv import load_dotenv

load_dotenv()
# ========== КОНФИГУРАЦИЯ ==========
# Токен сообщества ВКонтакте (получить в настройках группы)
VK_TOKEN = os.getenv("VK_TOKEN")
# ID группы (без минуса)
GROUP_ID = os.getenv("GROUP_ID")
# ================================

# Настройка логов
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Глобальные переменные для векторной базы
collection = None
encoder = None


def init_vk():
    """Инициализирует сессию ВКонтакте"""
    vk_session = VkApi(token=VK_TOKEN)
    vk = vk_session.get_api()
    longpoll = VkBotLongPoll(vk_session, GROUP_ID)
    return vk_session, vk, longpoll


def send_message(vk, user_id: int, text: str):
    """Отправляет сообщение пользователю ВК"""
    try:
        # Обрезаем длинные сообщения (ограничение ВК ~4000 символов)
        if len(text) > 4000:
            text = text[:4000] + "..."

        vk.messages.send(
            peer_id=user_id,
            message=text,
            random_id=int(time.time() * 1000)
        )
    except Exception as e:
        logger.error(f"Ошибка отправки сообщения: {e}")


def run_vk_bot(collection_obj, encoder_obj):
    """Запускает ВК-бота с переданной векторной базой"""
    global collection, encoder
    collection = collection_obj
    encoder = encoder_obj

    logger.info("🚀 Запуск ВК-бота...")

    # Инициализация ВК
    vk_session, vk, longpoll = init_vk()
    logger.info("✅ ВК-бот запущен и готов к работе")

    # Обработка сообщений
    for event in longpoll.listen():
        if event.type == VkBotEventType.MESSAGE_NEW:
            try:
                message = event.object.message
                user_id = message['from_id']
                text = message.get('text', '').strip()

                # Игнорируем пустые сообщения
                if not text:
                    continue

                # Игнорируем сообщения от самого бота
                if user_id < 0:  # отрицательный ID у групп
                    continue

                logger.info(f"📩 Сообщение от {user_id}: {text[:50]}...")

                # Отправляем уведомление о начале обработки
                send_message(vk, user_id, "🤔 Думаю... Ищу ответ в базе знаний...")

                # Получаем ответ от RAG-пайплайна
                answer = ask_bot(collection, encoder, text)

                # Отправляем ответ
                send_message(vk, user_id, answer)

            except Exception as e:
                logger.error(f"Ошибка обработки сообщения: {e}")
                try:
                    send_message(vk, user_id, "😔 Произошла ошибка. Попробуйте позже.")
                except:
                    pass


# ========== ТОЧКА ВХОДА ДЛЯ ТЕСТА ==========
if __name__ == "__main__":
    # Загружаем базу знаний
    collection, encoder = setup_vector_store()

    if collection and encoder:
        run_vk_bot(collection, encoder)
    else:
        logger.error("Не удалось загрузить базу знаний")