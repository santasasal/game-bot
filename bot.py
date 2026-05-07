"""
=============================================================
  Телеграм-бот для военно-политической игры
  — Анкеты на страны (игроки → админам в личку)
  — Ивенты публикуются в тему супергруппы с форумом
  Технологии: Python 3.10+, aiogram 3.x
=============================================================
"""

import asyncio
import logging
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

# ─────────────────────────────────────────────
#  ЧТО НУЖНО ЗАПОЛНИТЬ (подробнее — в инструкции)
# ─────────────────────────────────────────────

BOT_TOKEN  = "СЮДА_ВСТАВЬ_ТОКЕН_БОТА"

# ID супергруппы с темами (со знаком минус, например -1009876543210)
GROUP_ID   = -1009876543210

# ID темы (топика), куда бот будет писать ивенты
# Как узнать — см. инструкцию ниже
TOPIC_ID   = 123

# Telegram ID администраторов (кто получает анкеты)
ADMIN_IDS  = [123456789, 987654321]

# ─────────────────────────────────────────────

logging.basicConfig(level=logging.INFO)

bot = Bot(token=BOT_TOKEN)
dp  = Dispatcher(storage=MemoryStorage())


# ══════════════════════════════════════════════
#  СОСТОЯНИЯ (FSM)
# ══════════════════════════════════════════════

class NewsForm(StatesGroup):
    """Шаги при создании ивента (только для админов)"""
    waiting_title   = State()
    waiting_content = State()

class AnketaForm(StatesGroup):
    """Шаги при заполнении анкеты игроком"""
    waiting_name       = State()   # ник / имя персонажа
    waiting_country    = State()   # страна, на которую претендует
    waiting_experience = State()   # опыт / обоснование
    waiting_contacts   = State()   # как связаться


# ══════════════════════════════════════════════
#  ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ══════════════════════════════════════════════

def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS

def admin_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Принять",   callback_data="accept_anketa"),
            InlineKeyboardButton(text="❌ Отклонить", callback_data="reject_anketa"),
        ]
    ])


# ══════════════════════════════════════════════
#  ОБЩИЕ КОМАНДЫ
# ══════════════════════════════════════════════

@dp.message(Command("start"))
async def cmd_start(message: Message):
    text = (
        "👋 Привет! Это бот военно-политической игры.\n\n"
        "📋 Команды:\n"
        "/anketa — подать анкету на страну\n"
        "/help   — справка\n\n"
        "🛡 Для администраторов:\n"
        "/news   — опубликовать ивент в игровой чат"
    )
    await message.answer(text)


@dp.message(Command("help"))
async def cmd_help(message: Message):
    text = (
        "ℹ️ <b>Справка</b>\n\n"
        "<b>/anketa</b> — заполнить анкету, чтобы занять страну.\n"
        "Анкета уходит администраторам на рассмотрение.\n\n"
        "<b>/news</b> — (только для админов) опубликовать ивент "
        "в тему игрового чата.\n\n"
        "По вопросам — пиши администраторам."
    )
    await message.answer(text, parse_mode="HTML")


# ══════════════════════════════════════════════
#  АНКЕТА НА СТРАНУ
# ══════════════════════════════════════════════

@dp.message(Command("anketa"))
async def cmd_anketa(message: Message, state: FSMContext):
    await state.set_state(AnketaForm.waiting_name)
    await message.answer(
        "📝 <b>Анкета на страну</b>\n\n"
        "Шаг 1/4 — Введи своё имя персонажа или ник:",
        parse_mode="HTML"
    )

@dp.message(AnketaForm.waiting_name)
async def anketa_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text)
    await state.set_state(AnketaForm.waiting_country)
    await message.answer("Шаг 2/4 — Какую страну хочешь занять?")

@dp.message(AnketaForm.waiting_country)
async def anketa_country(message: Message, state: FSMContext):
    await state.update_data(country=message.text)
    await state.set_state(AnketaForm.waiting_experience)
    await message.answer("Шаг 3/4 — Расскажи об опыте в играх и почему именно эта страна:")

@dp.message(AnketaForm.waiting_experience)
async def anketa_experience(message: Message, state: FSMContext):
    await state.update_data(experience=message.text)
    await state.set_state(AnketaForm.waiting_contacts)
    await message.answer("Шаг 4/4 — Как с тобой связаться? (например, @username):")

@dp.message(AnketaForm.waiting_contacts)
async def anketa_contacts(message: Message, state: FSMContext):
    await state.update_data(contacts=message.text)
    data = await state.get_data()
    await state.clear()

    await message.answer(
        "✅ Анкета отправлена на рассмотрение!\n"
        "Администраторы скоро свяжутся с тобой."
    )

    anketa_text = (
        f"📬 <b>Новая анкета на страну!</b>\n\n"
        f"👤 Ник/имя: {data['name']}\n"
        f"🌍 Страна: {data['country']}\n"
        f"📖 Опыт: {data['experience']}\n"
        f"📞 Контакт: {data['contacts']}\n"
        f"🆔 ID игрока: <code>{message.from_user.id}</code>"
    )

    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(
                admin_id,
                anketa_text,
                parse_mode="HTML",
                reply_markup=admin_keyboard()
            )
        except Exception as e:
            logging.warning(f"Не удалось отправить анкету админу {admin_id}: {e}")


# ══════════════════════════════════════════════
#  КНОПКИ ПРИНЯТЬ / ОТКЛОНИТЬ (для админов)
# ══════════════════════════════════════════════

@dp.callback_query(F.data == "accept_anketa")
async def accept_anketa(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ Нет прав.", show_alert=True)
        return
    await callback.message.edit_text(
        callback.message.text + "\n\n✅ <b>ПРИНЯТА</b>",
        parse_mode="HTML"
    )
    await callback.answer("Анкета принята!")

@dp.callback_query(F.data == "reject_anketa")
async def reject_anketa(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ Нет прав.", show_alert=True)
        return
    await callback.message.edit_text(
        callback.message.text + "\n\n❌ <b>ОТКЛОНЕНА</b>",
        parse_mode="HTML"
    )
    await callback.answer("Анкета отклонена.")


# ══════════════════════════════════════════════
#  ПУБЛИКАЦИЯ ИВЕНТОВ В ТЕМУ ГРУППЫ
# ══════════════════════════════════════════════

@dp.message(Command("news"))
async def cmd_news(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Эта команда только для администраторов.")
        return
    await state.set_state(NewsForm.waiting_title)
    await message.answer("📰 Введи заголовок ивента/события:")

@dp.message(NewsForm.waiting_title)
async def news_title(message: Message, state: FSMContext):
    await state.update_data(title=message.text)
    await state.set_state(NewsForm.waiting_content)
    await message.answer("Теперь введи текст ивента/события:")

@dp.message(NewsForm.waiting_content)
async def news_content(message: Message, state: FSMContext):
    await state.update_data(content=message.text)
    data = await state.get_data()
    await state.clear()

    post_text = (
        f"⚔️ <b>{data['title']}</b>\n\n"
        f"{data['content']}"
    )

    try:
        # message_thread_id — это ID темы в супергруппе с форумом
        await bot.send_message(
            chat_id=GROUP_ID,
            text=post_text,
            message_thread_id=TOPIC_ID,
            parse_mode="HTML"
        )
        await message.answer("✅ Ивент опубликован в теме чата!")
    except Exception as e:
        await message.answer(f"❌ Ошибка при публикации: {e}")


# ══════════════════════════════════════════════
#  ЗАПУСК
# ══════════════════════════════════════════════

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
