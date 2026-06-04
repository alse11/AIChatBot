import os
import re
import requests
import chromadb
from pathlib import Path
from typing import List, Dict, Optional
from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv

load_dotenv()
# ========== КОНФИГУРАЦИЯ ДЛЯ OBSIDIAN ==========
OBSIDIAN_VAULT_PATH = os.getenv("OBSIDIAN_VAULT_PATH")

# Local REST API плагин
USE_REST_API = True
OBSIDIAN_API_KEY = os.getenv("OBSIDIAN_API_KEY")
OBSIDIAN_BASE_URL = os.getenv("OBSIDIAN_BASE_URL")
VAULT_NAME = "Darkstor"

# Настройки ChromaDB
CHROMA_DATA_DIR = "./chroma_obsidian_data"

# Модель для эмбеддингов
EMBEDDING_MODEL = "intfloat/multilingual-e5-large"

# Расширения файлов
SUPPORTED_EXTENSIONS = [".md", ".markdown"]
EXCLUDED_FOLDERS = [".obsidian", ".trash", "node_modules", ".git"]

# ========== НАСТРОЙКИ YANDEXGPT ==========
YANDEX_FOLDER_ID = os.getenv("YANDEX_FOLDER_ID")#b1g1r9iisfj82h05e1qa
YANDEX_API_KEY = os.getenv("YANDEX_API_KEY")#ajehukcrfqh0vsnv4vid
print(YANDEX_API_KEY)
# ==========================================

# Настройка сессии для REST API
session = requests.Session()
session.headers.update({
    "Authorization": f"Bearer {OBSIDIAN_API_KEY}",
    "Content-Type": "application/json"
})


def get_files_via_rest_api() -> List[Dict]:
    """Получает файлы через Local REST API плагина Obsidian."""
    print(f"\n📚 Загружаем файлы через REST API...")

    documents = []

    try:
        url = f"{OBSIDIAN_BASE_URL}/vault/"
        print(f"  🔗 Запрос: {url}")

        response = session.get(url)

        if response.status_code == 401:
            print("  ❌ Ошибка авторизации. Проверьте API-ключ")
            return []

        if response.status_code != 200:
            print(f"  ❌ Ошибка HTTP {response.status_code}")
            return []

        data = response.json()
        files = data.get("files", [])
        print(f"  📦 Найдено файлов: {len(files)}")

        for file_path in files:
            if not any(file_path.endswith(ext) for ext in SUPPORTED_EXTENSIONS):
                continue

            should_exclude = False
            for excluded in EXCLUDED_FOLDERS:
                if excluded in file_path.split('/') or excluded in file_path.split('\\'):
                    should_exclude = True
                    break

            if should_exclude:
                continue

            try:
                import urllib.parse
                encoded_path = urllib.parse.quote(file_path)
                content_url = f"{OBSIDIAN_BASE_URL}/vault/{encoded_path}"

                content_response = session.get(content_url, headers={"Accept": "text/plain"})

                if content_response.status_code != 200:
                    continue

                content = content_response.text

                if not content or not content.strip():
                    continue

                title = Path(file_path).stem
                print(f"  ✅ {file_path}: {len(content)} символов")

                documents.append({
                    "title": title,
                    "content": content,
                    "path": file_path
                })

            except Exception as e:
                print(f"  ❌ Ошибка загрузки {file_path}: {e}")

    except Exception as e:
        print(f"  ❌ Критическая ошибка: {e}")
        return []

    print(f"\n✅ Загружено файлов с содержимым: {len(documents)}")
    return documents


def get_all_notes_from_obsidian() -> List[Dict]:
    """Получает все заметки из Obsidian."""
    if USE_REST_API:
        return get_files_via_rest_api()
    else:
        return get_files_from_filesystem(OBSIDIAN_VAULT_PATH)


def get_files_from_filesystem(vault_path: str) -> List[Dict]:
    """Получает все Markdown-файлы из файловой системы Obsidian."""
    print(f"\n📚 Сканируем хранилище Obsidian: {vault_path}")

    documents = []
    vault_path_obj = Path(vault_path)

    for ext in SUPPORTED_EXTENSIONS:
        for file_path in vault_path_obj.glob(f"**/*{ext}"):
            should_exclude = False
            for excluded in EXCLUDED_FOLDERS:
                if excluded in str(file_path.parts):
                    should_exclude = True
                    break

            if should_exclude:
                continue

            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()

                rel_path = str(file_path.relative_to(vault_path_obj))

                if not content or not content.strip():
                    print(f"  ⚠️ Пустой файл: {rel_path}")
                    continue

                title = file_path.stem
                print(f"  📄 {rel_path}: {len(content)} символов")

                documents.append({
                    "title": title,
                    "content": content,
                    "path": rel_path
                })

            except Exception as e:
                print(f"  ❌ Ошибка чтения {file_path}: {e}")

    print(f"\n✅ Загружено файлов: {len(documents)}")
    return documents


def extract_frontmatter(content: str) -> tuple:
    """Извлекает YAML frontmatter из содержимого заметки."""
    metadata = {}
    clean_content = content

    if content.startswith("---"):
        lines = content.split("\n")
        end_index = -1

        for i, line in enumerate(lines[1:], start=1):
            if line.strip() == "---":
                end_index = i
                break

        if end_index != -1:
            frontmatter_lines = lines[1:end_index]
            for line in frontmatter_lines:
                if ":" in line:
                    key, value = line.split(":", 1)
                    metadata[key.strip()] = value.strip()
            clean_content = "\n".join(lines[end_index + 1:])

    return clean_content, metadata


def clean_text(text: str) -> str:
    """Очистка текста от Markdown-разметки."""
    text = re.sub(r'!\[[^\]]*\]\([^\)]+\)', '', text)
    text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)
    text = re.sub(r'<[^>]+>', '', text)
    text = re.sub(r'^#+\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
    text = re.sub(r'\*([^*]+)\*', r'\1', text)
    text = re.sub(r'__([^_]+)__', r'\1', text)
    text = re.sub(r'_([^_]+)_', r'\1', text)
    text = re.sub(r'```.*?```', '', text, flags=re.DOTALL)
    text = re.sub(r'`([^`]+)`', r'\1', text)
    text = re.sub(r'^[\-\*\+>\d+\.]+\s+', '', text, flags=re.MULTILINE)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n".join(lines)


def split_into_chunks(text: str, chunk_size: int = 1000, overlap: int = 200) -> List[str]:
    """Разбивает текст на перекрывающиеся чанки."""
    if not text:
        return []
    words = text.split()
    if len(words) <= chunk_size:
        return [text]
    chunks = []
    for i in range(0, len(words), chunk_size - overlap):
        chunk = " ".join(words[i:i + chunk_size])
        chunks.append(chunk)
    return chunks


def setup_vector_store():
    """Создаёт или обновляет векторную базу данных из Obsidian."""
    print("🚀 Запуск индексации базы знаний Obsidian...")

    documents = get_all_notes_from_obsidian()
    if not documents:
        print("❌ Нет заметок с содержимым.")
        return None, None

    try:
        chroma_client = chromadb.PersistentClient(path=CHROMA_DATA_DIR)
        try:
            chroma_client.delete_collection("obsidian_knowledge")
            print("🗑️ Старая коллекция удалена.")
        except:
            print("📁 Создаём новую коллекцию.")
        collection = chroma_client.create_collection("obsidian_knowledge")
    except Exception as e:
        print(f"❌ Ошибка при настройке ChromaDB: {e}")
        return None, None

    print(f"🔄 Загружаем модель {EMBEDDING_MODEL}...")
    try:
        encoder = SentenceTransformer(EMBEDDING_MODEL)
    except Exception as e:
        print(f"❌ Ошибка загрузки модели: {e}")
        return None, None

    print("✂️ Разбиваем документы на смысловые части...")
    all_chunks = []
    chunk_metadata = []
    chunk_ids = []

    for idx, doc in enumerate(documents):
        content, metadata = extract_frontmatter(doc['content'])
        clean_content = clean_text(content)
        chunks = split_into_chunks(clean_content)
        print(f"  - {doc['title']}: {len(chunks)} чанков")

        for chunk_idx, chunk in enumerate(chunks):
            all_chunks.append(chunk)
            chunk_metadata.append({
                "source": doc['title'],
                "path": doc.get('path', ''),
                "chunk_index": chunk_idx
            })
            chunk_ids.append(f"doc_{idx}_chunk_{chunk_idx}")

    print(f"📊 Всего чанков: {len(all_chunks)}")

    if not all_chunks:
        print("❌ Нет чанков для индексации")
        return None, None

    print("🧮 Вычисляем эмбеддинги...")
    try:
        embeddings = encoder.encode(all_chunks, show_progress_bar=True).tolist()
    except Exception as e:
        print(f"❌ Ошибка при вычислении эмбеддингов: {e}")
        return None, None

    print("💾 Сохраняем в векторную базу...")
    try:
        collection.add(
            ids=chunk_ids,
            embeddings=embeddings,
            metadatas=chunk_metadata,
            documents=all_chunks
        )
    except Exception as e:
        print(f"❌ Ошибка при сохранении в ChromaDB: {e}")
        return None, None

    print(f"✅ Готово! Векторная база содержит {collection.count()} записей.")
    return collection, encoder


def search_relevant_context(collection, encoder, query: str, top_k: int = 3) -> str:
    """Находит наиболее релевантные фрагменты документов."""
    query_embedding = encoder.encode([query]).tolist()
    results = collection.query(query_embeddings=query_embedding, n_results=top_k)

    contexts = []
    if results['documents'] and results['documents'][0]:
        for i, doc in enumerate(results['documents'][0]):
            source = results['metadatas'][0][i].get('source', 'Документ')
            contexts.append(f"📄 {source}:\n{doc}")

    return "\n\n".join(contexts)


def generate_llm_response(prompt: str) -> str:
    """Вызов YandexGPT с правильной обработкой русских символов."""
    import json

    # Проверяем, что ключи заданы
    if YANDEX_API_KEY == "AQVN..." or YANDEX_FOLDER_ID == "b1g...":
        print("⚠️ YandexGPT не настроен. Используйте заглушку.")
        return _fallback_from_context(prompt)

    url = "https://llm.api.cloud.yandex.net/foundationModels/v1/completion"
    headers = {
        "Authorization": f"Api-Key {YANDEX_API_KEY}",
        "Content-Type": "application/json; charset=utf-8"
    }

    body = {
        "modelUri": f"gpt://{YANDEX_FOLDER_ID}/yandexgpt-lite",
        "completionOptions": {
            "temperature": 0.3,
            "maxTokens": 500
        },
        "messages": [{"role": "user", "text": prompt}]
    }

    try:
        response = requests.post(
            url,
            headers=headers,
            data=json.dumps(body, ensure_ascii=False).encode('utf-8'),
            timeout=30
        )

        if response.status_code == 200:
            result = response.json()
            return result["result"]["alternatives"][0]["message"]["text"]
        else:
            print(f"⚠️ Ошибка HTTP {response.status_code}: {response.text[:200]}")
            return _fallback_from_context(prompt)

    except Exception as e:
        print(f"⚠️ Ошибка YandexGPT: {e}")
        return _fallback_from_context(prompt)


def _fallback_from_context(prompt: str) -> str:
    """Если нейросеть недоступна, показываем найденный контекст"""
    if "КОНТЕКСТ:" in prompt:
        start = prompt.find("КОНТЕКСТ:") + len("КОНТЕКСТ:")
        end = prompt.find("Вопрос пользователя:")
        context = prompt[start:end].strip()
        # Ограничиваем длину
        if len(context) > 3000:
            context = context[:3000] + "..."
        return f"📚 **Найдено в документации:**\n\n{context}\n\n⚠️ Нейросеть временно недоступна."
    return "🤖 Не удалось найти ответ в базе знаний."


def ask_bot(collection, encoder, question: str) -> str:
    """Основная функция для получения ответа на вопрос."""
    if not question or not question.strip():
        return "🤖 Пожалуйста, напишите ваш вопрос."

    if collection is None or encoder is None:
        return "🤖 База знаний ещё не загружена. Подождите несколько секунд."

    try:
        context = search_relevant_context(collection, encoder, question)

        if not context or not context.strip():
            return "🤖 Не нашёл информации по вашему вопросу в базе знаний."

        prompt = f"""Ты — бот поддержки компании «Даркстор у дома». 
Ответь на вопрос пользователя, используя ТОЛЬКО этот контекст из нашей базы знаний.
Если ответа нет в контексте — скажи, что не знаешь, не придумывай.
Отвечай на русском языке, по делу, вежливо.

КОНТЕКСТ:
{context}

Вопрос пользователя:
{question}

Ответ:"""

        return generate_llm_response(prompt)

    except Exception as e:
        print(f"❌ Ошибка в ask_bot: {e}")
        return "🤖 Произошла ошибка. Попробуйте позже."


# ========== ТОЧКА ВХОДА ДЛЯ ТЕСТА ==========
if __name__ == "__main__":
    collection, encoder = setup_vector_store()

    if collection and encoder:
        print("\n🎉 База знаний загружена!")
        print("📝 Введите 'exit' для выхода.\n")

        while True:
            user_input = input("🧑 Вы: ")
            if user_input.lower() == 'exit':
                break
            if not user_input.strip():
                continue

            response = ask_bot(collection, encoder, user_input)
            print(f"🤖 Бот: {response}\n")
    else:
        print("\n❌ Не удалось инициализировать базу знаний.")