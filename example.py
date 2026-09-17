import os
from dotenv import load_dotenv
from pyrogram import Client, filters
from pyrogram.types import CallbackQuery, Message
from chatpack import (
    BranchingForm,
    BroadcastSender,
    ChunkSender,
    ConfirmDialog,
    Form,
    JoinChecker,
    MultiSelectMenu,
    NestedMenu,
    Option,
    PhotoCollector,
    RatingStars,
    SelectMenu,
    TextInput,
)
from chatpack.utils.listener import listener_manager

load_dotenv()

API_ID = int(os.getenv("API_ID"))
API_HASH = os.getenv("API_HASH")
BOT_TOKEN = os.getenv("BOT_TOKEN")

app = Client(
    "chatpack_production_bot",
    api_id=API_ID,
    api_hash=API_HASH,
    bot_token=BOT_TOKEN,
)


@app.on_message(filters.private, group=-1)
async def chatpack_message_interceptor(client: Client, message: Message):
    if message.text == "/cancel":
        future = listener_manager._listeners.get(message.chat.id)
        if future and not future.done():
            future.set_result(message)
            message.stop_propagation()
            return

    if listener_manager.resolve(message.chat.id, message):
        message.stop_propagation()


@app.on_callback_query(group=-1)
async def chatpack_callback_interceptor(
    client: Client, callback_query: CallbackQuery
):
    chat_id = callback_query.message.chat.id
    if listener_manager.resolve(chat_id, callback_query):
        callback_query.stop_propagation()


@app.on_message(filters.command("start") & filters.private)
async def start_handler(client: Client, message: Message):
    guide_text = (
        "🤖 **Welcome to ChatPack Framework Demo Bot!**\n\n"
        "Here is the available list of interactive components:\n"
        "📝 /survey - Multi-step stateful interactive form\n"
        "🔀 /estate - Branching conditional real estate flow\n"
        "🏠 /add_property - MultiSelectMenu demonstration\n"
        "❌ /delete_account - Standalone binary confirmation dialog\n"
        "🔒 /lock - Channel membership verification gate\n"
        "⭐️ /rate - Live interactive star rating dashboard\n"
        "📂 /menu - Multi-level tree navigation nested menu\n"
        "🚀 /broadcast - Admin tool to safely broadcast any media type\n"
        "📸 /add_photos - Photo collection demonstration\n"
        "📝 /logs - Chunk sender utility for massive raw log text data\n\n"
        "💡 You can send `/cancel` at any point during any active flow."
    )
    await message.reply(guide_text)


@app.on_message(filters.command("survey") & filters.private)
async def survey_handler(client: Client, message: Message):
    form = Form(
        [
            TextInput(
                key="name",
                prompt="What is your name?",
                validators=[lambda value: len(value.strip()) >= 2],
                error_message="Please enter at least 2 characters.",
            ),
            SelectMenu(
                key="gender",
                prompt="Please select your gender:",
                options={
                    "male": "🙋‍♂️ Male",
                    "female": "🙋‍♀️ Female",
                    "other": "Prefer not to say",
                },
            ),
            SelectMenu(
                key="os",
                prompt="What is your favorite operating system?",
                options=["Ubuntu/Linux", "macOS", "Windows"],
            ),
        ],
        timeout_per_field=60,
        cleanup=True,
    )

    data = await form.run(client, message.chat.id)

    if data is None:
        await client.send_message(
            message.chat.id, "❌ Survey cancelled or timed out."
        )
        return

    summary = (
        "📊 **Survey Results:**\n\n"
        f"👤 Name: {data['name']}\n"
        f"⚥ Gender: {data['gender']}\n"
        f"💻 OS: {data['os']}"
    )
    await client.send_message(message.chat.id, summary)


@app.on_message(filters.command("estate") & filters.private)
async def estate_handler(client: Client, message: Message):
    fields = [
        SelectMenu(
            key="request_type",
            prompt="🏠 **Real Estate Portal**\n\nPlease select your operation type:",
            options={"buy": "🔍 Buy Property", "sell": "🏷 Sell Property"},
        ),
        TextInput(
            key="buy_budget",
            prompt="💰 What is your maximum target budget for buying?",
        ),
        TextInput(
            key="sell_price",
            prompt="💵 What is your asking listing price for sale?",
        ),
        TextInput(
            key="phone",
            prompt="📱 Please enter your contact phone number to finalize:",
            validators=[lambda value: value.replace(" ", "").isdigit()],
            error_message="Please send a valid phone number.",
        ),
    ]

    def route_request_type(current_value: str, all_results: dict) -> str:
        if current_value == "buy":
            return "buy_budget"
        return "sell_price"

    routes = {
        "request_type": route_request_type,
        "buy_budget": "phone",
        "sell_price": "phone",
        "phone": None,
    }

    form = BranchingForm(
        fields=fields,
        routes=routes,
        start_key="request_type",
        timeout_per_field=120,
        cleanup=True,
    )

    data = await form.run(client, message.chat.id)

    if data is None:
        await client.send_message(
            message.chat.id, "❌ Real estate request cancelled or timed out."
        )
        return

    summary = (
        "🏢 **Real Estate Request Submitted:**\n\n"
        f"📋 Type: {data.get('request_type')}\n"
        f"💰 Budget/Price: {data.get('buy_budget') or data.get('sell_price')}\n"
        f"📱 Contact: {data.get('phone')}"
    )
    await client.send_message(message.chat.id, summary)


@app.on_message(filters.command("delete_account") & filters.private)
async def delete_handler(client: Client, message: Message):
    dialog = ConfirmDialog(
        "Are you absolutely sure you want to delete your account?"
    )
    confirmed = await dialog.ask_value(client, message.chat.id, timeout=30)

    if confirmed:
        await message.reply("Your account has been deleted.")
    else:
        await message.reply("Action cancelled.")


@app.on_message(filters.command("lock") & filters.private)
async def lock_handler(client: Client, message: Message):
    checker = JoinChecker(
        key="force_join",
        prompt=(
            "🔒 **Access Restricted**\n\n"
            "To unlock the premium features of this bot, you must first join our channels:"
        ),
        channels=["@backpack_dev"],
        mode="all",
        button_text="Verify Membership 🔄",
        channel_button_format="Join Channel {i} 📢",
        success_message_format="{prompt}\n\n✅ Membership verified successfully! Access granted.",
        not_joined_alert=(
            "🛑 Verification failed! Please join all listed channels first and click verify again."
        ),
        timeout_message="⏱ Session expired. Please try unlocking again using /lock.",
    )

    is_allowed = await checker.ask_value(client, message.chat.id, timeout=180)

    if is_allowed:
        await client.send_message(
            message.chat.id,
            "🎉 Welcome back! All premium features have been completely unlocked for you.",
        )


@app.on_message(filters.command("rate") & filters.private)
async def rate_handler(client: Client, message: Message):
    rating_component = RatingStars(
        key="support_rating",
        prompt=(
            "⭐️ **Support Quality Survey**\n\n"
            "Please tap the stars below to rate your interaction experience with our support team:"
        ),
        max_stars=5,
        submit_button_text="Submit Rating 📤",
        success_message_format=(
            "✨ **Rating Submitted!**\n\n"
            "Thank you for your valuable feedback. You gave: {stars} Stars"
        ),
        timeout_message="⏱ Rating session timed out due to inactivity.",
    )

    stars_given = await rating_component.ask_value(
        client, message.chat.id, timeout=60
    )

    if stars_given is not None:
        print(f"User submitted rating: {stars_given} stars.")


@app.on_message(filters.command("menu") & filters.private)
async def menu_handler(client: Client, message: Message):
    course_catalog = {
        "💻 Software Engineering": {
            "🐍 Python Stack": {
                "FastAPI (Backend)": "course_fastapi",
                "Django (Fullstack)": "course_django",
                "Pyrogram (Automation)": "course_pyrogram",
            },
            "🌐 Frontend Web": {"React": "course_react", "Vue.js": "course_vue"},
        },
        "🔒 Cybersecurity": {
            "Offensive Security (Red Teaming)": "course_redteam",
            "Web Security (OWASP)": "course_owasp",
        },
        "🐧 Linux & DevOps": "course_linux",
    }

    menu_component = NestedMenu(
        key="catalog_selection",
        prompt=(
            "📂 **Course Catalog Hub**\n\n"
            "Explore our structured learning tracks using the tree navigation buttons below:"
        ),
        menu_data=course_catalog,
        back_button_text="🔙 Back",
        main_menu_button_text="🏠 Main Menu",
        success_message_format=(
            "📥 **Selection Confirmed!**\n\n"
            "You have successfully locked in your seat for: *{selection}*"
        ),
    )

    selected_course_id, _ = await menu_component.ask(
        client, message.chat.id, timeout=120
    )

    if selected_course_id:
        print(f"User locked database course ID target: {selected_course_id}")


@app.on_message(filters.command("broadcast") & filters.private)
async def broadcast_handler(client: Client, message: Message):
    target_users = [message.chat.id]

    sender = BroadcastSender(
        user_ids=target_users,
        prompt=(
            "🚀 **Admin Panel: Broadcast Distribution**\n\n"
            "Send or forward the exact payload item (text message, media asset, file document) you"
            " want to replicate to all users:"
        ),
    )

    stats, _ = await sender.ask(client, message.chat.id, timeout=300)

    if stats:
        print(f"Broadcast transaction finalized. Report: {stats}")


@app.on_message(filters.command("logs") & filters.private)
async def logs_handler(client: Client, message: Message):
    very_long_text = "📝 Raw transaction log record file line...\n" * 300

    await message.reply_text(
        "⏳ Compiling and dispatching structural logs in secure byte chunks..."
    )

    await ChunkSender.send(
        client=client,
        chat_id=message.chat.id,
        text=very_long_text,
        max_chars=4000,
        delay=0.2,
    )

AMENITIES_OPTIONS = [
    Option(key="elevator", label="Elevator", icon="🛗"),
    Option(key="parking", label="Parking", icon="🅿️"),
    Option(key="storage", label="Storage Unit", icon="📦"),
    Option(key="balcony", label="Balcony", icon="🏙"),
    Option(key="pool", label="Swimming Pool", icon="🏊"),
    Option(key="air_conditioner", label="Air Conditioner", icon="❄️"),
    Option(key="security", label="24/7 Security", icon="🛡"),
]


@app.on_message(filters.command("add_property") & filters.private)
async def handle_add_property(client: Client, message: Message):
    amenities_field = MultiSelectMenu(
        key="amenities",
        prompt="🏠 **Select Property Amenities:**",
        options=AMENITIES_OPTIONS,
        min_selections=1,
        max_selections=4,
        columns=2,
        confirm_text="☑️ Save Amenities",
        select_alert_text="Added to selection!",
        deselect_alert_text="Removed from selection!",
        max_selections_alert_text="Maximum limit reached! You can only pick {max} options.",
        min_selections_alert_text="Please select at least {min} option before continuing.",
        confirm_alert_text="Saved successfully!",
    )

    title_field = TextInput(
        key="title",
        prompt="Enter property title:",
    )

    routes = {
        "amenities": "title",
        "title": None,
    }

    form = BranchingForm(
        fields=[amenities_field, title_field],
        routes=routes,
        start_key="amenities",
        cleanup=True,
    )

    results = await form.run(client, message.chat.id)

    if results:
        selected_amenities = ", ".join(results.get("amenities", []))
        property_title = results.get("title")

        summary_text = (
            f"✅ **Property Registered!**\n\n"
            f"📌 **Title:** {property_title}\n"
            f"🛠 **Amenities:** {selected_amenities}"
        )
        await client.send_message(message.chat.id, summary_text)


@app.on_message(filters.command("add_photos") & filters.private)
async def handle_add_photos(client: Client, message: Message):
    title_field = TextInput(
        key="title",
        prompt="📌 Enter property title:",
    )

    photos_field = PhotoCollector(
        key="photos",
        prompt="📸 **Send property photos one by one.**\n\nPress the button below when finished:",
        min_photos=1,
        max_photos=5,
        confirm_text="☑️ Finish & Submit Photos",
        min_photos_alert="Please send at least {min} photo before proceeding.",
        max_photos_alert="You can upload a maximum of {max} photos.",
    )

    form = Form(
        fields=[title_field, photos_field],
        cleanup=True,
    )

    results = await form.run(client, message.chat.id)

    if results:
        title = results.get("title")
        photo_ids = results.get("photos", [])

        await client.send_message(
            message.chat.id,
            f"✅ **Property '{title}' created with {len(photo_ids)} photo(s)!**",
        )

if __name__ == "__main__":
    print(
        "🤖 ChatPack production test bot is active... Send /start in private chat."
    )
    app.run()
