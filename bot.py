import asyncio  # Библиотека для асинхронной работы и фоновых задач
import os       # Библиотека для чтения переменных окружения (.env или настройки хостинга)
import time     # Библиотека для работы со временем (нужна для таймера 15 минут в демо-режиме)
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher

# Импортируем роутер с кнопками, базу пользователей и парсер
from handlers import router, format_ad_message
from storage import load_users, update_user_settings
from parser import fetch_kufar_ads

# Загружаем переменные из файла .env (если запускаем локально на ПК)
load_dotenv()

# Берём токен бота из переменных окружения
BOT_TOKEN = os.getenv("TOKEN") or os.getenv("BOT_TOKEN")

# Список Telegram ID владельца (для тебя бот работает 24/7 без ограничений, для остальных — демо 15 минут)
# ВПИШИ СЮДА СВОЙ TELEGRAM ID ЦИФРАМИ (узнать можно через @userinfobot)
VIP_IDS = [636499482]


async def background_monitor(bot: Bot):
    """
    Фоновая задача с защитой от блокировки IP:
    проверяет пользователей плавно, делая паузу 2 секунды между запросами к Kufar.
    """
    while True:
        # Основная пауза цикла — 45 секунд (оптимально для демо-сервера)
        await asyncio.sleep(45)

        users = load_users()

        for uid_str, settings in users.items():
            if not settings.get("is_active"):
                continue

            user_id = int(uid_str)
            started_at = settings.get("started_at", 0)

            # Отключаем демо-режим через 15 минут (900 сек) для всех, кроме VIP
            if user_id not in VIP_IDS and (time.time() - started_at > 900):
                update_user_settings(user_id, is_active=False)
                try:
                    await bot.send_message(
                        chat_id=user_id,
                        text=(
                            "⏳ <b>Демо-сессия мониторинга (15 минут) завершена.</b>\n\n"
                            "Чтобы получить личного бота с работой <b>24/7 без ограничений</b>, "
                            "напишите разработчику: @jensheny"
                        ),
                        parse_mode="HTML"
                    )
                except Exception:
                    pass
                continue

            seen_ids = settings.get("seen_ids", [])

            # Запрашиваем свежие объявления
            ads = await fetch_kufar_ads(
                query=settings["query"],
                max_price=settings["max_price"],
                limit=30
            )

            new_ads_found = False
            for ad in reversed(ads):
                if ad["id"] not in seen_ids:
                    seen_ids.append(ad["id"])
                    new_ads_found = True
                    try:
                        await bot.send_message(
                            chat_id=user_id,
                            text=f"⚡ <b>НОВОЕ ОБЪЯВЛЕНИЕ!</b>\n\n{format_ad_message(ad)}",
                            parse_mode="HTML"
                        )
                    except Exception as error:
                        print(f"Ошибка отправки {user_id}: {error}")

            if new_ads_found:
                update_user_settings(user_id, seen_ids=seen_ids[-100:])

            # ЗАЩИТА ОТ БЛОКИРОВКИ IP: делаем паузу 2 секунды перед проверкой следующего пользователя
            await asyncio.sleep(2)


async def main():
    """Главная функция запуска бота."""
    if not BOT_TOKEN:
        raise ValueError("Ошибка: не найден токен бота! Укажите TOKEN в файле .env или в настройках хостинга.")

    # Инициализируем объект бота и диспетчер
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()

    # Подключаем наш роутер с кнопками из handlers.py
    dp.include_router(router)

    # Запускаем фоновый мониторинг как отдельную параллельную задачу
    asyncio.create_task(background_monitor(bot))

    print("Демо-бот парсер Kufar успешно запущен!")
    # Удаляем старые накопившиеся сообщения за время выключения и запускаем поллинг
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    # Запускаем главный асинхронный цикл программы
    asyncio.run(main())