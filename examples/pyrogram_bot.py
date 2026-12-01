import os

from dotenv import load_dotenv
from pyrogram import Client, filters

from chatpack import Form, SelectMenu, TextInput
from chatpack.utils.listener import listener_manager

load_dotenv()
app = Client(
    "chatpack_bot",
    api_id=int(os.environ["API_ID"]),
    api_hash=os.environ["API_HASH"],
    bot_token=os.environ["BOT_TOKEN"],
    workers=4,
)


@app.on_message(filters.private, group=-1)
async def route_messages(client, message):
    if listener_manager.resolve(message.chat.id, message):
        message.stop_propagation()


@app.on_callback_query(group=-1)
async def route_buttons(client, query):
    if query.message and listener_manager.resolve(query.message.chat.id, query):
        query.stop_propagation()


@app.on_message(filters.command("start") & filters.private)
async def start(client, message):
    form = Form([
        TextInput(key="name", prompt="What is your name?"),
        SelectMenu(key="topic", prompt="What are you building?",
                   options={"support": "Support", "community": "Community"}),
    ], timeout_per_field=60, cleanup=True)
    data = await form.run(client, message.chat.id)
    if data is None:
        await message.reply("The form ended. Send /start to try again.")
        return
    await message.reply(f"Thanks, {data['name']}. Topic: {data['topic']}.")


if __name__ == "__main__":
    app.run()
