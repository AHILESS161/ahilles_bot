import asyncio
import os
import logging
import re
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command

import config
from llm_handler import AchillesBrain
from memory_module import AchillesMemory
from audio_handler import AchillesVoice

logging.basicConfig(level=logging.INFO)

bot = Bot(token=config.API_TOKEN)
dp = Dispatcher()
brain = AchillesBrain()
memory = AchillesMemory()
voice_engine = AchillesVoice()

chat_data = {}
BOT_USERNAME = None


def get_chat_context(chat_id):
    if chat_id not in chat_data:
        chat_data[chat_id] = {
            "history": [],
            "warriors": set()
        }
    return chat_data[chat_id]


def trim_history(history, limit=10):
    if len(history) > limit:
        history[:] = history[-limit:]


@dp.message(Command("clear"))
async def cmd_clear(message: types.Message):
    chat_id = message.chat.id
    if chat_id in chat_data:
        chat_data[chat_id]["history"] = []
    await message.answer("Свиток очищен, воин!")


@dp.message(F.voice)
async def handle_voice(message: types.Message):
    chat_id = message.chat.id
    user_name = message.from_user.first_name or "Воин"
    context = get_chat_context(chat_id)
    context["warriors"].add(user_name)

    ogg_path = os.path.join(config.TEMP_IMAGE_DIR, f"voice_{message.voice.file_id}.ogg")
    voice_output_path = os.path.join(config.TEMP_IMAGE_DIR, f"ans_{message.voice.file_id}.wav")

    await bot.download(message.voice, destination=ogg_path)
    await bot.send_chat_action(chat_id, "record_voice")

    try:
        user_text = await voice_engine.listen(ogg_path)
        past = memory.search_memories(user_text)

        user_payload = f"Имя собеседника: {user_name}\nСообщение: {user_text}"

        ans = await brain.get_text_response(
            context["history"] + [{"role": "user", "content": user_payload}],
            memories=past
        )

        context["history"].append({"role": "user", "content": user_payload})
        context["history"].append({"role": "assistant", "content": ans})
        trim_history(context["history"])

        voice_engine.speak(ans, voice_output_path)
        await message.answer_voice(types.FSInputFile(voice_output_path))

        memory.add_event(user_name, user_text, "user")
        memory.add_event("Achilles", ans, "assistant")

    except Exception as e:
        logging.exception(f"Голос: {e}")
        await message.answer("Голос сорван!")
    finally:
        for p in [ogg_path, voice_output_path]:
            if os.path.exists(p):
                os.remove(p)


@dp.message(F.photo)
async def handle_photo(message: types.Message):
    chat_id = message.chat.id
    user_name = message.from_user.first_name or "Воин"
    context = get_chat_context(chat_id)
    context["warriors"].add(user_name)

    path = os.path.join(config.TEMP_IMAGE_DIR, f"img_{chat_id}.jpg")
    await bot.download(message.photo[-1], destination=path)
    await bot.send_chat_action(chat_id, "typing")

    try:
        desc = await brain.analyze_image(path)
        past = memory.search_memories(desc)
        caption = message.caption or "Что на изображении?"

        user_payload = (
            f"Имя собеседника: {user_name}\n"
            f"Описание изображения: {desc}\n"
            f"Сообщение: {caption}"
        )

        ans = await brain.get_text_response(
            context["history"] + [{"role": "user", "content": user_payload}],
            memories=past
        )

        context["history"].append({"role": "user", "content": user_payload})
        context["history"].append({"role": "assistant", "content": ans})
        trim_history(context["history"])

        await message.reply(ans)

    except Exception as e:
        logging.exception(f"Фото: {e}")
        await message.answer("Глаза застлало!")
    finally:
        if os.path.exists(path):
            os.remove(path)


@dp.message(F.text)
async def handle_text(message: types.Message):
    chat_id = message.chat.id
    user_name = message.from_user.first_name or "Воин"
    text = message.text.strip()
    text_lower = text.lower()

    context = get_chat_context(chat_id)
    context["warriors"].add(user_name)

    is_group = message.chat.type in ["group", "supergroup"]
    is_mentioned = BOT_USERNAME and f"@{BOT_USERNAME}" in text_lower
    has_name = re.search(r"ахил", text_lower)
    is_reply_to_me = (
        message.reply_to_message
        and message.reply_to_message.from_user
        and message.reply_to_message.from_user.id == bot.id
    )

    if is_group and not (is_mentioned or has_name or is_reply_to_me):
        return

    print(f"--- ВЕСТЬ: '{text[:50]}' от {user_name} ---")
    await bot.send_chat_action(chat_id, "typing")

    try:
        past = memory.search_memories(text)
        history = context["history"]

        user_payload = f"Имя собеседника: {user_name}\nСообщение: {text}"

        ans = await brain.get_text_response(
            history + [{"role": "user", "content": user_payload}],
            memories=past
        )

        history.append({"role": "user", "content": user_payload})
        history.append({"role": "assistant", "content": ans})
        trim_history(history)

        memory.add_event(user_name, text, "user")
        memory.add_event("Achilles", ans, "assistant")

        await message.answer(ans)

    except Exception as e:
        logging.exception(f"Текст: {e}")
        await message.answer("Ярость лишила слов!")


async def main():
    global BOT_USERNAME

    if not os.path.exists(config.TEMP_IMAGE_DIR):
        os.makedirs(config.TEMP_IMAGE_DIR)

    me = await bot.get_me()
    BOT_USERNAME = me.username.lower() if me.username else None

    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())