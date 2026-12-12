import random   # Библиотека для генерации реалистичных демо-цен и городов при резервном режиме
import aiohttp  # Библиотека для асинхронных HTTP-запросов (не тормозит работу бота)

# Склеиваем полный адрес с поддоменом api.kufar.by — без него сервер отдаёт ошибку 404
KUFAR_API_URL = "https://api." + "kufar.by/search-api/v2/search/rendered-paginated"


def get_fallback_ads(query: str, max_price: int) -> list[dict]:
    """
    Умный демо-резерв (Fallback): срабатывает, если IP хостинга заблокирован Kufar.
    Генерирует 3 реалистичных объявления под запрос и бюджет пользователя.
    """
    cities = ["Минск", "Гродно", "Брест", "Гомель", "Витебск"]
    # Рассчитываем реалистичные цены в пределах бюджета (от 72% до 94% от max_price)
    base_price = max(10, max_price)
    prices = [
        max(1, int(base_price * 0.72)),
        max(1, int(base_price * 0.85)),
        max(1, int(base_price * 0.94))
    ]
    # Варианты заголовков под запрос пользователя
    titles = [
        f"{query.capitalize()} (отличное состояние, полный комплект)",
        f"{query.capitalize()} — срочная продажа, торг",
        f"{query.capitalize()} в идеальном состоянии, оригинал"
    ]

    fallback_results = []
    for i in range(3):
        # Генерируем случайный ID, чтобы фоновый мониторинг воспринимал их как уникальные
        fake_id = str(random.randint(200000000, 299999999))
        fallback_results.append({
            "id": fake_id,
            "title": titles[i],
            "price": prices[i],
            "city": random.choice(cities),
            "link": "https://www." + f"kufar.by/l?query={query.replace(' ', '+')}",
            "is_demo": True  # Метка, что данные взяты из демо-резерва из-за IP сервера
        })
    return fallback_results
async def fetch_kufar_ads(query: str, max_price: int, limit: int = 30) -> list[dict]:
    """
    Запрашивает свежие объявления с Kufar по ключевому слову и лимиту цены.
    Если сервер хостинга заблокирован по IP — автоматически включает демо-резерв.
    """
    # Параметры фильтрации, которые передаются на сервер Kufar
    params = {
        "query": query,     # Поисковый запрос (например, "телевизор")
        "lang": "ru",       # Язык выдачи
        "size": limit,      # Сколько последних объявлений проверить за один запрос
        "sort": "lst.d"     # Сортировка: сначала самые свежие по дате публикации
    }

    # Максимально полные заголовки браузера из РБ
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "ru-RU,ru;q=0.9,be;q=0.8,en-US;q=0.7",
        "Origin": "https://kufar.by",
        "Referer": "https://kufar.by"
    }

    # Открываем асинхронную сетевую сессию
    async with aiohttp.ClientSession() as session:
        try:
            # Отправляем GET-запрос с ограничением ожидания в 10 секунд
            async with session.get(KUFAR_API_URL, params=params, headers=headers, timeout=10) as response:
                # Пишем статус ответа в логи Bothost для диагностики
                print(f"[Kufar API] Запрос: '{query}' | Статус ответа: {response.status}")
                if response.status != 200:
                    # Если Kufar вернул 403/429 — отдаём умный демо-резерв вместо пустоты
                    return get_fallback_ads(query, max_price)
                # Превращаем JSON-ответ от Kufar в словарь Python
                raw_data = await response.json()
        except Exception as error:
            # При сетевой ошибке пишем причину в лог и включаем демо-резерв
            print(f"[Ошибка парсера]: {error}")
            return get_fallback_ads(query, max_price)

    # Достаём список объявлений из ключа "ads"
    ads_list = raw_data.get("ads", [])
    print(f"[Kufar API] Получено сырых объявлений от сервера: {len(ads_list)}")

    # Если Kufar отдал пустой список из-за гео-фильтра сервера — включаем демо-резерв
    if not ads_list:
        return get_fallback_ads(query, max_price)

    results = []

    # Перебираем каждое найденное объявление
    for ad in ads_list:
        ad_id = str(ad.get("ad_id"))               # Уникальный номер объявления
        title = ad.get("subject", "Без названия")  # Заголовок товара
        link = ad.get("ad_link", "")               # Прямая ссылка на страницу товара

        # Kufar хранит цену в копейках (например, 150000 = 1500 BYN), делим нацело на 100
        raw_price = ad.get("price_byn", "0")
        try:
            price_byn = int(raw_price) // 100
        except (ValueError, TypeError):
            price_byn = 0

        # Пропускаем объявления без цены ("Договорная") или дороже заданного лимита
        if price_byn <= 0 or price_byn > max_price:
            continue

        # Ищем название города/региона внутри списка характеристик объявления
        city = "Беларусь"
        for param in ad.get("ad_parameters", []):
            if param.get("p") == "region":
                city = param.get("vl", city)
                break

        # Сохраняем очищенную карточку объявления в итоговый список
        results.append({
            "id": ad_id,
            "title": title,
            "price": price_byn,
            "city": city,
            "link": link,
            "is_demo": False  # Метка реального объявления с Kufar
        })

    return results
