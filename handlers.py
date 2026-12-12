import time  # Библиотека для фиксации времени старта мониторинга и защиты от спама кнопками
from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

# Импортируем функции работы с базой пользователей и парсером Kufar
from storage import get_user_settings, update_user_settings, load_users
from parser import fetch_kufar_ads

# Создаём роутер для обработки всех сообщений и нажатий на кнопки
router = Router()

# Контакты разработчика и ссылка на канал портфолио для кнопок продажи
DEV_USERNAME = "@jensheny"
PORTFOLIO_CHANNEL = "https://t.me/+7NIkcum_v19mMjEy"

# Список Telegram ID владельца (для тебя — безлимит 24/7, для остальных — демо 15 минут)
# ВПИШИ СЮДА СВОЙ TELEGRAM ID ЦИФРАМИ
VIP_IDS = [636499482]

# Машина состояний (FSM) для пошагового ввода товара и максимальной цены
class SearchSetup(StatesGroup):
    waiting_for_query = State()  # Состояние: ждём название товара
    waiting_for_price = State()  # Состояние: ждём лимит цены в BYN

def get_main_keyboard(is_active: bool) -> ReplyKeyboardMarkup:
    """Формирует нижнее меню с кнопками под бизнес-демо."""
    toggle_btn = KeyboardButton(text="⏹ Остановить автопоиск" if is_active else "▶️ Запустить автопоиск")

    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🔎 Проверить свежие сейчас")],
            [toggle_btn, KeyboardButton(text="⚙️ Настроить поиск")],
            [KeyboardButton(text="📊 Мои настройки"), KeyboardButton(text="👨‍💻 Заказать такого бота")]
        ],
        resize_keyboard=True  # Делаем кнопки компактными под размер экрана телефона
    )

def get_cancel_keyboard() -> ReplyKeyboardMarkup:
    """Клавиатура с кнопкой отмены на время ввода настроек."""
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="❌ Отмена")]],
        resize_keyboard=True
    )

def format_ad_message(ad: dict) -> str:
    """Красиво оформляет карточку одного найденного объявления для отправки в Telegram."""
    # Если сработал демо-резерв (IP сервера ограничен Kufar), добавляем аккуратную пометку
    demo_note = "\n<i>⚡ Демо-режим (на сервере клиента в РБ приходят живые лоты)</i>" if ad.get("is_demo") else ""

    return (
        f"🔥 <b>{ad['title']}</b>\n"
        f"💰 Цена: <b>{ad['price']} BYN</b>\n"
        f"📍 Город: {ad['city']}\n"
        f"🔗 <a href='{ad['link']}'>Открыть объявление на Kufar</a>"
        f"{demo_note}"
    )

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    """Обработка команды /start — приветствие и показ текущих настроек демо-парсера."""
    await state.clear()
    settings = get_user_settings(message.from_user.id)
    status_text = "🟢 Включён" if settings["is_active"] else "🔴 Выключен"

    await message.answer(
        f"Привет, <b>{message.from_user.first_name}</b>! 👋\n"
        f"Это <b>демо-версия Telegram-бота для мониторинга объявлений (Kufar / Av.by)</b>.\n\n"
        f"🎯 Текущий запрос: <b>{settings['query']}</b>\n"
        f"💰 Максимальная цена: <b>до {settings['max_price']} BYN</b>\n"
        f"📡 Фоновый мониторинг: <b>{status_text}</b>\n\n"
        f"Нажмите <b>«🔎 Проверить свежие сейчас»</b> для мгновенного теста или задайте свой товар через <b>«⚙️ Настроить поиск»</b> 👇",
        reply_markup=get_main_keyboard(settings["is_active"]),
        parse_mode="HTML"
    )
@router.message(F.text == "❌ Отмена")
async def cancel_setup(message: Message, state: FSMContext):
    """Позволяет выйти из режима настройки на любом шаге."""
    await state.clear()
    settings = get_user_settings(message.from_user.id)
    await message.answer(
        "Настройка отменена. Возвращаемся в главное меню 👇",
        reply_markup=get_main_keyboard(settings["is_active"])
    )

@router.message(F.text == "👨‍💻 Заказать такого бота")
async def order_bot_info(message: Message):
    """Бизнес-блок для заказчиков: рассказывает о возможностях парсера и даёт контакты."""
    inline_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💬 Написать разработчику", url="https://t.me/jensheny")],
        [InlineKeyboardButton(text="📸 Другие боты в портфолио", url=PORTFOLIO_CHANNEL)]
    ])

    await message.answer(
        "🚀 <b>Нужен бот-парсер под ваши задачи?</b>\n\n"
        "Доработаю и запущу бота под ключ за 1–2 дня для:\n"
        "• <b>Автоперекупов (Av.by, Kufar Авто)</b> — фильтр по марке, году, пробегу и цене ниже рынка.\n"
        "• <b>Товарного бизнеса (Kufar, Onliner)</b> — мгновенный перехват выгодных лотов.\n"
        "• <b>Мониторинга конкурентов</b> — отслеживание цен и новых позиций на любых сайтах.\n\n"
        f"По всем вопросам пишите: {DEV_USERNAME} 👇",
        reply_markup=inline_kb,
        parse_mode="HTML"
    )

@router.message(F.text == "📊 Мои настройки")
async def show_settings(message: Message):
    """Показывает актуальные параметры поиска пользователя."""
    settings = get_user_settings(message.from_user.id)
    status_text = "🟢 Включён" if settings["is_active"] else "🔴 Выключен"

    await message.answer(
        f"📋 <b>Ваши параметры мониторинга:</b>\n\n"
        f"• Ищем товар: <b>{settings['query']}</b>\n"
        f"• Бюджет: <b>до {settings['max_price']} BYN</b>\n"
        f"• Автопоиск 24/7: <b>{status_text}</b>",
        parse_mode="HTML"
    )

@router.message(F.text == "🔎 Проверить свежие сейчас")
async def check_now(message: Message):
    """Мгновенная проверка с защитой от спама кнопкой (не чаще 1 раза в 10 секунд для не-VIP)."""
    user_id = message.from_user.id
    settings = get_user_settings(user_id)
    last_check = settings.get("last_check", 0)

    # Защита от частых кликов: обычные пользователи могут жать кнопку раз в 10 секунд
    if user_id not in VIP_IDS and (time.time() - last_check < 10):
        wait_sec = int(10 - (time.time() - last_check))
        await message.answer(f"⏳ Подождите {wait_sec} сек. перед следующим запросом (защита от перегрузки).")
        return

    # Запоминаем время текущего нажатия
    update_user_settings(user_id, last_check=time.time())

    await message.answer(
        f"⏳ Ищу свежие объявления по запросу <b>«{settings['query']}»</b> до {settings['max_price']} BYN...",
        parse_mode="HTML"
    )

    # Запрашиваем 30 последних объявлений и фильтруем по цене
    ads = await fetch_kufar_ads(query=settings["query"], max_price=settings["max_price"], limit=30)

    if not ads:
        await message.answer(
            "😔 Свежих объявлений по этим параметрам не найдено.\n"
            "Попробуйте увеличить максимальную цену или изменить запрос через <b>«⚙️ Настроить поиск»</b>.",
            parse_mode="HTML"
        )
        return

    # Выводим первые 3 подходящих объявления
    for ad in ads[:3]:
        await message.answer(
            format_ad_message(ad),
            parse_mode="HTML",
            disable_web_page_preview=False
        )
@router.message(F.text == "▶️ Запустить автопоиск")
async def start_monitoring(message: Message):
    """Включает фоновый мониторинг с ограничением до 5 одновременных демо-сессий."""
    user_id = message.from_user.id

    # Проверяем количество активных демо-сессий (VIP-владелец не занимает демо-слот)
    if user_id not in VIP_IDS:
        all_users = load_users()
        active_demos = sum(
            1 for uid, udata in all_users.items()
            if udata.get("is_active") and int(uid) not in VIP_IDS
        )
        if active_demos >= 5:
            await message.answer(
                "⏳ <b>Все 5 слотов фонового демо-мониторинга сейчас заняты.</b>\n"
                "Попробуйте запустить автопоиск через пару минут или воспользуйтесь кнопкой "
                "<b>«🔎 Проверить свежие сейчас»</b>!",
                parse_mode="HTML"
            )
            return

    settings = get_user_settings(user_id)
    # Запоминаем текущие объявления, чтобы дальше присылать только реально НОВЫЕ
    current_ads = await fetch_kufar_ads(query=settings["query"], max_price=settings["max_price"], limit=30)
    seen_ids = [ad["id"] for ad in current_ads]

    # Включаем автопоиск и фиксируем текущее время старта (started_at)
    update_user_settings(
        user_id,
        is_active=True,
        seen_ids=seen_ids,
        started_at=time.time()
    )

    # Формируем разный ответ для владельца и для заказчика
    if user_id in VIP_IDS:
        msg_text = (
            f"✅ <b>Безлимитный мониторинг 24/7 запущен!</b>\n"
            f"Бот проверяет Kufar по запросу «{settings['query']}» до {settings['max_price']} BYN."
        )
    else:
        msg_text = (
            f"✅ <b>Демо-мониторинг запущен на 15 минут!</b>\n"
            f"Бот проверяет Kufar по запросу «{settings['query']}» до {settings['max_price']} BYN.\n\n"
            f"💡 <i>В полной версии под заказ бот работает 24/7 без ограничений и отслеживает до 10 товаров сразу.</i>"
        )

    await message.answer(
        msg_text,
        reply_markup=get_main_keyboard(is_active=True),
        parse_mode="HTML"
    )

@router.message(F.text == "⏹ Остановить автопоиск")
async def stop_monitoring(message: Message):
    """Выключает фоновый мониторинг."""
    update_user_settings(message.from_user.id, is_active=False)
    await message.answer(
        "⏹ <b>Автопоиск остановлен.</b> Вы всегда можете включить его снова.",
        reply_markup=get_main_keyboard(is_active=False),
        parse_mode="HTML"
    )

# --- ПОШАГОВАЯ НАСТРОЙКА ПОИСКА (FSM) ---

@router.message(F.text == "⚙️ Настроить поиск")
async def setup_query_start(message: Message, state: FSMContext):
    """Шаг 1: спрашиваем у пользователя, какой товар искать."""
    await state.set_state(SearchSetup.waiting_for_query)
    await message.answer(
        "✏️ Введите название товара для поиска на Kufar\n"
        "<i>(например: iPhone 15, PlayStation 5, диван, BMW)</i>:",
        reply_markup=get_cancel_keyboard(),
        parse_mode="HTML"
    )

@router.message(SearchSetup.waiting_for_query)
async def setup_query_received(message: Message, state: FSMContext):
    """Шаг 2: сохраняем запрос и просим ввести максимальную цену в BYN."""
    query_text = message.text.strip()
    await state.update_data(query=query_text)
    await state.set_state(SearchSetup.waiting_for_price)

    await message.answer(
        f"Отлично, ищем: <b>{query_text}</b>.\n"
        f"Теперь введите <b>максимальную цену в BYN</b> (только число, например: <code>2500</code>):",
        reply_markup=get_cancel_keyboard(),
        parse_mode="HTML"
    )

@router.message(SearchSetup.waiting_for_price)
async def setup_price_received(message: Message, state: FSMContext):
    """Шаг 3: проверяем, что введено число, сохраняем настройки и завершаем диалог."""
    raw_price = message.text.strip()
    if not raw_price.isdigit() or int(raw_price) <= 0:
        await message.answer(
            "⚠️ Пожалуйста, введите корректную цену цифрами (например: <code>2500</code>):",
            parse_mode="HTML"
        )
        return

    max_price = int(raw_price)
    user_data = await state.get_data()
    query_text = user_data["query"]

    # Сохраняем новые настройки в базу и сбрасываем историю просмотренных ID
    update_user_settings(
        message.from_user.id,
        query=query_text,
        max_price=max_price,
        seen_ids=[]
    )
    await state.clear()

    settings = get_user_settings(message.from_user.id)
    await message.answer(
        f"✅ <b>Настройки обновлены!</b>\n"
        f"• Товар: <b>{query_text}</b>\n"
        f"• Цена: <b>до {max_price} BYN</b>\n\n"
        f"Нажмите <b>«🔎 Проверить свежие сейчас»</b>, чтобы сразу увидеть результаты!",
        reply_markup=get_main_keyboard(settings["is_active"]),
        parse_mode="HTML"
    )