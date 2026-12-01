import asyncio
import os

from dotenv import load_dotenv
from telethon import TelegramClient, events

from chatpack import Form, SelectMenu, TextInput
from chatpack.adapters.telethon import TelethonAdapter

load_dotenv()
client = TelegramClient(
    "chatpack_bot",
    int(os.environ["API_ID"]),
    os.environ["API_HASH"],
)
chatpack = TelethonAdapter(client)


@client.on(events.NewMessage(
    incoming=True, pattern=r"^/start(?:@\w+)?(?:\s|$)",
    func=lambda event: event.is_private,
))
async def start(event):
    form = Form([
        TextInput(key="name", prompt="What is your name?"),
        SelectMenu(key="topic", prompt="What are you building?",
                   options={"support": "Support", "community": "Community"}),
    ], timeout_per_field=60, cleanup=True)
    data = await form.run(chatpack, event.chat_id)
    if data is None:
        await event.reply("The form ended. Send /start to try again.")
        return
    await event.reply(f"Thanks, {data['name']}. Topic: {data['topic']}.")


async def main():
    await client.start(bot_token=os.environ["BOT_TOKEN"])
    try:
        await client.run_until_disconnected()
    finally:
        await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
