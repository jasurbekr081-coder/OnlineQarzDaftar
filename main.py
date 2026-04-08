import sqlite3
import logging
from datetime import datetime
from aiogram import Bot, Dispatcher, types
from aiogram.types import ReplyKeyboardMarkup
from aiogram.utils import executor

API_TOKEN = "8480372679:AAGA-TuDOprRArWVlGLni-1aFByBk8P_kXA"

logging.basicConfig(level=logging.INFO)

bot = Bot(token=API_TOKEN)
dp = Dispatcher(bot)
# ===== DATABASE =====

user_state = {}

conn = sqlite3.connect("bot.db")
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS debts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    name TEXT,
    amount INTEGER,
    date TEXT
)
""")
conn.commit()

# ===== MENU =====
menu = ReplyKeyboardMarkup(resize_keyboard=True)
menu.add("➕ Qarz qo‘shish", "📋 Qarzlar")
menu.add("💸 To'lash", "🗑 O‘chirish")
menu.add("📊 Statistika", "🏆 TOP qarzdorlar")
menu.add("🔔 Eslatma")

# ===== START =====
@dp.message_handler(commands=['start'])
async def start(message: types.Message):
    user_state[message.from_user.id] = None
    await message.answer("💰 Qarz botiga xush kelibsiz!", reply_markup=menu)

# ===== QARZ QO‘SHISH =====
@dp.message_handler(lambda m: m.text == "➕ Qarz qo‘shish")
async def ask_debt(message: types.Message):
    user_state[message.from_user.id] = "add"
    await message.answer("Ism va summa kiriting:\nAli 50000")

# ===== TO‘LASH =====
@dp.message_handler(lambda m: m.text == "💸 To'lash")
async def ask_pay(message: types.Message):
    user_state[message.from_user.id] = "pay"
    await message.answer("Ism va summa kiriting:\nAli 20000")

# ===== DELETE =====
@dp.message_handler(lambda m: m.text == "🗑 O‘chirish")
async def delete_info(message: types.Message):
    user_state[message.from_user.id] = "delete"
    await message.answer("ID kiriting:")

# ===== UNIVERSAL (FAKAT STATE UCHUN) =====
@dp.message_handler(
    lambda m: user_state.get(m.from_user.id) is not None
    and m.text not in [
        "📋 Qarzlar",
        "📊 Statistika",
        "🏆 TOP qarzdorlar",
        "🔔 Eslatma",
        "➕ Qarz qo‘shish",
        "💸 To'lash",
        "🗑 O‘chirish"
    ]
)
async def handle_text(message: types.Message):
    user_id = message.from_user.id
    text = message.text

    # ADD
    if user_state[user_id] == "add":
        if len(text.split()) != 2 or not text.split()[1].isdigit():
            return await message.answer("❌ Format xato")

        name, amount = text.split()
        amount = int(amount)

        cursor.execute(
            "INSERT INTO debts (user_id, name, amount, date) VALUES (?, ?, ?, ?)",
            (user_id, name, amount, datetime.now().strftime("%Y-%m-%d"))
        )
        conn.commit()

        user_state[user_id] = None
        return await message.answer("✅ Qo‘shildi")

    # PAY
    elif user_state[user_id] == "pay":
        if len(text.split()) != 2 or not text.split()[1].isdigit():
            return await message.answer("❌ Format xato")

        name, amount = text.split()
        amount = int(amount)

        cursor.execute(
            "SELECT SUM(amount) FROM debts WHERE name=? AND user_id=?",
            (name, user_id)
        )
        total = cursor.fetchone()[0]

        if not total:
            return await message.answer("❌ Topilmadi")

        new_total = total - amount

        cursor.execute("DELETE FROM debts WHERE name=? AND user_id=?", (name, user_id))

        if new_total > 0:
            cursor.execute(
                "INSERT INTO debts (user_id, name, amount, date) VALUES (?, ?, ?, ?)",
                (user_id, name, new_total, datetime.now().strftime("%Y-%m-%d"))
            )

        conn.commit()
        user_state[user_id] = None

        return await message.answer(f"💸 Qoldiq: {max(new_total, 0)} so‘m")

    # DELETE
    elif user_state[user_id] == "delete":
        if not text.isdigit():
            return await message.answer("❌ ID noto‘g‘ri")

        index = int(text)

        cursor.execute("SELECT id FROM debts WHERE user_id=?", (user_id,))
        ids = [i[0] for i in cursor.fetchall()]

        if index < 1 or index > len(ids):
            return await message.answer("❌ Bunday ID yo‘q")

        real_id = ids[index - 1]

        cursor.execute("DELETE FROM debts WHERE id=?", (real_id,))
        conn.commit()

        user_state[user_id] = None
        return await message.answer("🗑 O‘chirildi")

# ===== QARZLAR =====
@dp.message_handler(lambda m: m.text == "📋 Qarzlar")
async def list_debts(message: types.Message):
    user_state[message.from_user.id] = None

    user_id = message.from_user.id
    cursor.execute("SELECT name, amount FROM debts WHERE user_id=?", (user_id,))
    data = cursor.fetchall()

    if not data:
        return await message.answer("📭 Yo‘q")

    text = "📋 Qarzlar:\n\n"
    for i, (name, amount) in enumerate(data, start=1):
        text += f"{i}. {name} - {amount} so‘m\n"

    await message.answer(text)

# ===== STAT =====
@dp.message_handler(lambda m: m.text == "📊 Statistika")
async def stats(message: types.Message):
    user_state[message.from_user.id] = None

    user_id = message.from_user.id
    cursor.execute("SELECT SUM(amount) FROM debts WHERE user_id=?", (user_id,))
    total = cursor.fetchone()[0] or 0

    await message.answer(f"💰 Umumiy qarz: {total} so‘m")

# ===== TOP =====
@dp.message_handler(lambda m: m.text == "🏆 TOP qarzdorlar")
async def top5(message: types.Message):
    user_state[message.from_user.id] = None

    user_id = message.from_user.id
    cursor.execute("""
    SELECT name, SUM(amount) FROM debts
    WHERE user_id=?
    GROUP BY name
    ORDER BY SUM(amount) DESC
    LIMIT 5
    """, (user_id,))

    data = cursor.fetchall()

    if not data:
        return await message.answer("📭 Yo‘q")

    text = "🏆 TOP qarzdorlar:\n\n"
    for i, (name, total) in enumerate(data, 1):
        text += f"{i}. {name} - {total} so‘m\n"

    await message.answer(text)

# ===== ESLATMA =====
@dp.message_handler(lambda m: m.text == "🔔 Eslatma")
async def reminder(message: types.Message):
    user_state[message.from_user.id] = None

    user_id = message.from_user.id
    cursor.execute("SELECT name, amount, date FROM debts WHERE user_id=?", (user_id,))
    data = cursor.fetchall()

    if not data:
        return await message.answer("📭 Yo‘q")

    today = datetime.now()
    text = "🔔 Eslatmalar:\n\n"

    for name, amount, date in data:
        days = (today - datetime.strptime(date, "%Y-%m-%d")).days

        if days <= 3:
            icon = "🟢"
        elif days <= 7:
            icon = "🟡"
        elif days <= 15:
            icon = "🟠"
        else:
            icon = "🔴"

        text += f"{icon} {name} - {amount} ({days} kun)\n"

    await message.answer(text)

# ===== RUN =====
if __name__ == '__main__':
    executor.start_polling(dp, skip_updates=True)