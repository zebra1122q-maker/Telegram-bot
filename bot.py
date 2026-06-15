import asyncio
import sqlite3
import secrets

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton
)

TOKEN = "8944707450:AAEPNwP1HLpegilAqQHpNIC22lSp8Tt7q2A"
ADMIN_ID = 7599846387

bot = Bot(TOKEN)
dp = Dispatcher()

db = sqlite3.connect("database.db")
cursor = db.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS files(
    code TEXT PRIMARY KEY,
    file_id TEXT,
    file_name TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS channels(
    username TEXT PRIMARY KEY
)
""")

db.commit()

admin_state = {}


async def check_subscriptions(user_id):
    channels = cursor.execute(
        "SELECT username FROM channels"
    ).fetchall()

    for channel in channels:
        username = channel[0]

        try:
            member = await bot.get_chat_member(
                username,
                user_id
            )

            if member.status in ["left", "kicked"]:
                return False

        except:
            return False

    return True


@dp.message(Command("start"))
async def start_cmd(message: Message):
    args = message.text.split(maxsplit=1)

    if len(args) == 1:
        await message.answer(
            "Привет!\nИспользуйте ссылку для получения файла."
        )
        return

    code = args[1]

    file_data = cursor.execute(
        "SELECT file_id,file_name FROM files WHERE code=?",
        (code,)
    ).fetchone()

    if not file_data:
        await message.answer("Файл не найден.")
        return

    if not await check_subscriptions(message.from_user.id):

        channels = cursor.execute(
            "SELECT username FROM channels"
        ).fetchall()

        buttons = []

        for ch in channels:
            buttons.append([
                InlineKeyboardButton(
                    text=ch[0],
                    url=f"https://t.me/{ch[0].replace('@','')}"
                )
            ])

        buttons.append([
            InlineKeyboardButton(
                text="Проверить",
                callback_data=f"check_{code}"
            )
        ])

        await message.answer(
            "Подпишитесь на все каналы.",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=buttons
            )
        )
        return

    await message.answer_document(file_data[0])


@dp.callback_query(F.data.startswith("check_"))
async def check_access(callback: CallbackQuery):
    code = callback.data.replace("check_", "")

    if not await check_subscriptions(
        callback.from_user.id
    ):
        await callback.answer(
            "Подписка не найдена.",
            show_alert=True
        )
        return

    file_data = cursor.execute(
        "SELECT file_id FROM files WHERE code=?",
        (code,)
    ).fetchone()

    if file_data:
        await callback.message.answer_document(
            file_data[0]
        )

    await callback.answer()


@dp.message(Command("admin"))
async def admin_cmd(message: Message):
    if message.from_user.id != ADMIN_ID:
        return

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Загрузить файл",
                    callback_data="upload_file"
                )
            ],
            [
                InlineKeyboardButton(
                    text="Удалить файл",
                    callback_data="delete_file"
                )
            ],
            [
                InlineKeyboardButton(
                    text="Добавить канал",
                    callback_data="add_channel"
                )
            ],
            [
                InlineKeyboardButton(
                    text="Удалить канал",
                    callback_data="delete_channel"
                )
            ]
        ]
    )

    await message.answer(
        "Админ панель",
        reply_markup=keyboard
    )


@dp.callback_query(F.data == "upload_file")
async def upload_file(callback: CallbackQuery):
    admin_state[callback.from_user.id] = "upload"
    await callback.message.answer(
        "Отправьте файл."
    )
    await callback.answer()


@dp.callback_query(F.data == "add_channel")
async def add_channel(callback: CallbackQuery):
    admin_state[callback.from_user.id] = "add_channel"
    await callback.message.answer(
        "Отправьте @username канала"
    )
    await callback.answer()


@dp.callback_query(F.data == "delete_channel")
async def delete_channel(callback: CallbackQuery):
    admin_state[callback.from_user.id] = "delete_channel"
    await callback.message.answer(
        "Отправьте @username канала"
    )
    await callback.answer()


@dp.callback_query(F.data == "delete_file")
async def delete_file(callback: CallbackQuery):
    files = cursor.execute(
        "SELECT code FROM files"
    ).fetchall()

    if not files:
        await callback.message.answer(
            "Файлов нет."
        )
        return

    text = "Коды файлов:\n\n"

    for file in files:
        text += f"{file[0]}\n"

    admin_state[callback.from_user.id] = "delete_file"

    await callback.message.answer(
        text + "\n\nОтправьте код файла."
    )

    await callback.answer()


@dp.message(F.document)
async def upload_document(message: Message):
    if message.from_user.id != ADMIN_ID:
        return

    if admin_state.get(message.from_user.id) != "upload":
        return

    code = secrets.token_hex(4)

    cursor.execute(
        "INSERT INTO files VALUES(?,?,?)",
        (
            code,
            message.document.file_id,
            message.document.file_name
        )
    )

    db.commit()

    me = await bot.get_me()

    link = f"https://t.me/{me.username}?start={code}"

    await message.answer(
        f"Файл сохранён.\n\n"
        f"Код: {code}\n"
        f"Ссылка:\n{link}"
    )

    admin_state.pop(message.from_user.id, None)


@dp.message()
async def text_handler(message: Message):
    if message.from_user.id != ADMIN_ID:
        return

    state = admin_state.get(message.from_user.id)

    if state == "add_channel":

        cursor.execute(
            "INSERT OR REPLACE INTO channels VALUES(?)",
            (message.text,)
        )

        db.commit()

        await message.answer(
            "Канал добавлен."
        )

        admin_state.pop(message.from_user.id, None)

    elif state == "delete_channel":

        cursor.execute(
            "DELETE FROM channels WHERE username=?",
            (message.text,)
        )

        db.commit()

        await message.answer(
            "Канал удалён."
        )

        admin_state.pop(message.from_user.id, None)

    elif state == "delete_file":

        cursor.execute(
            "DELETE FROM files WHERE code=?",
            (message.text,)
        )

        db.commit()

        await message.answer(
            "Файл удалён."
        )

        admin_state.pop(message.from_user.id, None)


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())