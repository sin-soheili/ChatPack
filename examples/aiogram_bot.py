import asyncio
import os

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from dotenv import load_dotenv

from chatpack import Form, SelectMenu, TextInput
from chatpack.adapters.aiogram import AiogramAdapter


async def main():
    load_dotenv()
    async with Bot(os.environ["BOT_TOKEN"]) as bot:
        dp = Dispatcher()
        chatpack = AiogramAdapter(bot, dp)

        @dp.message(CommandStart(), F.chat.type == "private")
        async def start(message):
            form = Form([
                TextInput(key="name", prompt="What is your name?"),
                SelectMenu(key="topic", prompt="What are you building?",
                           options={"support": "Support", "community": "Community"}),
            ], timeout_per_field=60, cleanup=True)
            data = await form.run(chatpack, message.chat.id)
            if data is None:
                await message.answer("The form ended. Send /start to try again.")
                return
            await message.answer(f"Thanks, {data['name']}. Topic: {data['topic']}.")

        await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
