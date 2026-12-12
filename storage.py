import json  # Встроенная библиотека для чтения и записи JSON-файлов
import os    # Библиотека для проверки, существует ли файл на диске

# Имя файла, где бот будет хранить настройки поиска каждого пользователя
DATA_FILE = "users_data.json"


def load_users() -> dict:
    """Загружает данные всех пользователей из JSON-файла."""
    # Если файл ещё не создан (самый первый запуск) — возвращаем пустой словарь
    if not os.path.exists(DATA_FILE):
        return {}
    # Открываем файл на чтение ("r") в кодировке UTF-8 для поддержки русских букв
    with open(DATA_FILE, "r", encoding="utf-8") as file:
        try:
            # Превращаем содержимое файла в словарь Python
            return json.load(file)
        except json.JSONDecodeError:
            # Если файл пустой или повреждён — возвращаем пустой словарь
            return {}


def save_users(data: dict) -> None:
    """Сохраняет словарь с данными пользователей обратно в JSON-файл."""
    # Открываем файл на перезапись ("w")
    with open(DATA_FILE, "w", encoding="utf-8") as file:
        # ensure_ascii=False оставляет кириллицу читаемой, indent=4 делает аккуратные отступы
        json.dump(data, file, ensure_ascii=False, indent=4)


def get_user_settings(user_id: int) -> dict:
    """Возвращает настройки конкретного пользователя (или создаёт стартовые по умолчанию)."""
    data = load_users()
    # В JSON ключи словаря всегда являются строками, переводим ID в текст
    uid = str(user_id)

    # Если пользователь зашёл в бота впервые — задаём ему готовый пример для быстрого теста
    if uid not in data:
        data[uid] = {
            "query": "iPhone 13",   # Что ищем по умолчанию
            "max_price": 1500,      # Максимальная цена в BYN
            "is_active": False,     # Фоновый автопоиск изначально выключен
            "seen_ids": []          # Список ID объявлений, которые бот уже присылал
        }
        save_users(data)

    return data[uid]


def update_user_settings(user_id: int, **kwargs) -> None:
    """Обновляет указанные настройки пользователя (например: query='BMW', max_price=15000)."""
    data = load_users()
    uid = str(user_id)

    # Если профиля ещё нет в базе — сначала создаём его
    if uid not in data:
        get_user_settings(user_id)
        data = load_users()

    # Обновляем переданные ключи новыми значениями
    for key, value in kwargs.items():
        data[uid][key] = value

    # Записываем обновлённую базу на диск
    save_users(data)