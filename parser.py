import aiohttp  # Библиотека для асинхронных HTTP-запросов (не тормозит работу бота)

# Склеиваем полный адрес с поддоменом api.kufar.by — без него сервер отдаёт ошибку 404
KUFAR_API_URL = "https://api." + "kufar.by/search-api/v2/search/rendered-paginated"


async def fetch_kufar_ads(query: str, max_price: int, limit: int = 30) -> list[dict]:
    """
    Запрашивает свежие объявления с Kufar по ключевому слову и лимиту цены.
    Забираем сразу 30 последних объявлений, чтобы после фильтрации по цене точно остались подходящие.
    """
    # Параметры фильтрации, которые передаются на сервер Kufar
    params = {
        "query": query,     # Поисковый запрос (например, "iPhone 16")
        "lang": "ru",       # Язык выдачи
        "size": limit,      # Сколько последних объявлений проверить за один запрос
        "sort": "lst.d"     # Сортировка: сначала самые свежие по дате публикации
    }

    # Заголовки реального браузера, чтобы Kufar без проблем отдавал данные
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://kufar.by"
    }

    # Открываем асинхронную сетевую сессию
    async with aiohttp.ClientSession() as session:
        try:
            # Отправляем GET-запрос с ограничением ожидания в 10 секунд
            async with session.get(KUFAR_API_URL, params=params, headers=headers, timeout=10) as response:
                # Если сервер ответил ошибкой — пишем код ответа в консоль и возвращаем пустой список
                if response.status != 200:
                    print(f"[Ошибка Kufar API] Код ответа сервера: {response.status}")
                    return []
                # Превращаем JSON-ответ от Kufar в словарь Python
                raw_data = await response.json()
        except Exception as error:
            # Если пропал интернет или изменился формат ответа — выводим ошибку в консоль
            print(f"[Ошибка парсера]: {error}")
            return []

    # Достаём список объявлений из ключа "ads"
    ads_list = raw_data.get("ads", [])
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
            "link": link
        })

    return results