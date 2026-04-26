import asyncio
import sqlite3
import random
import os
import logging
from datetime import datetime
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import Message, FSInputFile

BOT_TOKEN = "8411337281:AAGeQOq0hYS4d2UpkCEZDJtJrwLaTRbqh_0"
ADMIN_ID = 7520274841

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# База данных для вердов
conn = sqlite3.connect('verds.db')
cursor = conn.cursor()
cursor.execute('''CREATE TABLE IF NOT EXISTS verds
                (id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                username TEXT,
                text TEXT,
                status TEXT,
                created_at TEXT)''')
conn.commit()

# ------------- ИИ-ФРАЗЫ (бесплатный псевдо-ИИ) -------------
JOKE_LIST = [
    "А я думал, тут картошку продают! 🥔",
    "Главное — не забывать дышать. И есть борщ.",
    "Если президент молчит, значит, что-то замышляет... или спит.",
    "Политика — как рыбалка: все врут, а ты стоишь и ждёшь.",
    "Мир — это просто большая песочница. Только у нас песка побольше.",
    "Россия — это не страна, а целый мир. Со своим интернетом и мемами.",
    "Я бы пошутил про экономику, но она сама как шутка.",
    "Мой ИИ говорит, что ты крутой. А я согласен."
]

WELCOME_LIST = [
    "С возвращением, властелин! 👑",
    "О, снова ты. А я чай пил.",
    "Привет! Нажми /meme, если грустно.",
    "Новый день — новый верд."
]

# ------------- МЕМЫ -------------
MEMES_FOLDER = "memes"
os.makedirs(MEMES_FOLDER, exist_ok=True)

def get_random_meme():
    files = [f for f in os.listdir(MEMES_FOLDER) if f.endswith(('.jpg', '.jpeg', '.png', '.gif'))]
    if not files:
        return None
    return FSInputFile(os.path.join(MEMES_FOLDER, random.choice(files)))

# ------------- ИВЕНТЫ БОТА -------------
@dp.message(Command("start"))
async def start_cmd(message: Message):
    await message.answer(
        "🌍 **Кураторский бот Light Empire RP 2**\n\n"
        "📝 /verd [текст] — заявка на верд\n"
        "📋 /myverds — мои заявки\n"
        "🎭 /ask [вопрос] — спросить совета у ИИ\n"
        "📸 /meme — случайный мем\n\n"
        "**Куратор:** /queue — очередь, /answer [id] [текст] — ответ",
        parse_mode="Markdown"
    )

# ИИ-ответ на /ask
@dp.message(Command("ask"))
async def ask_ai(message: Message):
    text = message.text.replace('/ask', '', 1).strip()
    if not text:
        await message.answer("❌ Напиши вопрос после /ask, например:\n`/ask кто здесь главный?`")
        return
    answer = random.choice(JOKE_LIST)
    await message.answer(f"🤖 **ИИ:** {answer}")

# Обычные текстовые сообщения (тоже отвечает)
@dp.message(F.text & ~F.text.startswith('/'))
async def chat_fun(message: Message):
    # Игнорируем команды и пустые сообщения
    if message.text.startswith('/'):
        return
    # С вероятностью 15% отвечаем шуткой или приветствием
    if random.random() < 0.15:
        answer = random.choice(JOKE_LIST + WELCOME_LIST)
        await message.answer(f"🤖 {answer}")
    # Иногда кидаем мем (вероятность 7%)
    if random.random() < 0.07:
        meme = get_random_meme()
        if meme:
            await message.answer_photo(meme, caption="🎭 Мем дня (от нейросети)")

# Команда /meme
@dp.message(Command("meme"))
async def send_meme(message: Message):
    meme = get_random_meme()
    if meme:
        await message.answer_photo(meme, caption="🎉 Вот тебе мем!")
    else:
        await message.answer("📁 Мемов пока нет. Добавь картинки в папку memes/ (jpg/png)")

# ---------- ВСЕ СТАРЫЕ КОМАНДЫ (верды) остаются без изменений ----------
@dp.message(Command("verd"))
async def verd_cmd(message: Message):
    text = message.text.replace('/verd', '').strip()
    if not text:
        await message.answer("❌ Напиши текст после /verd")
        return
    cursor.execute('INSERT INTO verds (user_id, username, text, status, created_at) VALUES (?, ?, ?, ?, ?)',
                   (message.from_user.id, message.from_user.username, text, "pending", datetime.now().isoformat()))
    conn.commit()
    await message.answer("✅ Заявка принята. Жди решения куратора.")

@dp.message(Command("myverds"))
async def myverds_cmd(message: Message):
    cursor.execute('SELECT id, text, status FROM verds WHERE user_id = ? ORDER BY id DESC LIMIT 5', (message.from_user.id,))
    rows = cursor.fetchall()
    if not rows:
        await message.answer("📭 Заявок нет")
        return
    ans = "📋 **Твои верды:**\n"
    for r in rows:
        ans += f"#{r[0]} | {r[1][:50]}... | {r[2]}\n"
    await message.answer(ans, parse_mode="Markdown")

@dp.message(Command("queue"))
async def queue_cmd(message: Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("⛔ Только куратор")
        return
    cursor.execute('SELECT id, username, text, created_at FROM verds WHERE status = "pending" ORDER BY id ASC')
    rows = cursor.fetchall()
    if not rows:
        await message.answer("📭 Очередь пуста")
        return
    ans = "📋 **Очередь вердов:**\n"
    for r in rows:
        ans += f"`#{r[0]}` | @{r[1]} | {r[2][:50]}... | {r[3]}\n"
    await message.answer(ans[:4000])

@dp.message(Command("answer"))
async def answer_cmd(message: Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("⛔ Только куратор")
        return
    parts = message.text.split(' ', 2)
    if len(parts) < 3:
        await message.answer("❌ Формат: /answer [id] [текст верда]")
        return
    _, vid, verdict = parts
    cursor.execute('SELECT user_id, username, text FROM verds WHERE id = ?', (vid,))
    row = cursor.fetchone()
    if not row:
        await message.answer("❌ Заявка не найдена")
        return
    cursor.execute('UPDATE verds SET status = "done" WHERE id = ?', (vid,))
    conn.commit()
    await message.answer(f"🎖️ **Верд #{vid}**\n\n{verdict}", parse_mode="Markdown")
    await message.answer(f"✅ Верд #{vid} отправлен. Заявка закрыта.")

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())