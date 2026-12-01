# ChatPack documentation

ChatPack provides awaitable forms, menus, and interaction primitives for Telegram bots. Use a native Pyrogram 2 client or an adapter for Telethon 1 or aiogram 3.

## Installation

Use Python 3.10 or later. Run the command for your framework from the root of a ChatPack 1.2 source checkout.

| Framework | Command | Client passed to ChatPack |
| --- | --- | --- |
| Pyrogram 2 | `python -m pip install .` | `pyrogram.Client` |
| Telethon 1 | `python -m pip install ".[telethon]"` | `TelethonAdapter(client)` |
| aiogram 3 | `python -m pip install ".[aiogram]"` | `AiogramAdapter(bot, dispatcher)` |

For development, install `python -m pip install -e ".[dev,telethon,aiogram]"` then run `python -m pytest`. Add the `speedups` extra if you want TgCrypto for Pyrogram. The default installation retains Pyrogram for compatibility with the component API.

## Credentials and quickstarts

Create a bot with [BotFather](https://t.me/BotFather). Pyrogram and Telethon also need an API ID and hash from [my.telegram.org](https://my.telegram.org/). Add the values to an untracked `.env` in the repository root.

```dotenv
API_ID=123456
API_HASH=your_api_hash
BOT_TOKEN=your_bot_token
```

aiogram only reads `BOT_TOKEN`. Protect the token and any generated Telegram session files as credentials.

- [Pyrogram example](../examples/pyrogram_bot.py). Run `python examples/pyrogram_bot.py`. Register the private-message and callback interceptors in an early handler group. Pass the native client to `form.run`. Keep at least two workers so intercepted updates can be delivered while the command awaits an answer.
- [Telethon example](../examples/telethon_bot.py). Run `python examples/telethon_bot.py`. Construct `TelethonAdapter(client)` before registering your handlers and start the client as a bot. Keep `sequential_updates=False` so updates can arrive while a command awaits the form.
- [aiogram example](../examples/aiogram_bot.py). Run `python examples/aiogram_bot.py`. Construct `AiogramAdapter(bot, dispatcher)` before polling and pass the adapter to ChatPack. The adapter installs outer middleware on the dispatcher or on the supplied router. Register on a common parent router if commands and replies pass through multiple routers. For polling, keep concurrent update handling enabled. Webhook runners must also dispatch updates concurrently.

Open a private chat with the bot you are running. Send `/start`, answer the name prompt, and select a topic. Send `/cancel` during a form to stop it. Run only one poller per bot token.

## Run a conversation

`await Form(fields, timeout_per_field=120, cleanup=False).run(client, chat_id)` runs the fields in order. Each field key becomes a key in the result. A form scope ends on timeout or cancellation and returns `None`. Check for `None` before using the answers.

`BranchingForm(fields, routes=None, start_key=None, timeout_per_field=120, cleanup=False)` selects a next field by key. Each route is a field key, a callable that takes `(value, answers)`, or `None` to finish. With no start key, the first declared field starts the flow.

```python
from chatpack import BranchingForm, SelectMenu, TextInput

form = BranchingForm(
    fields=[
        SelectMenu(key="topic", prompt="Pick a topic",
                   options={"support": "Support", "community": "Community"}),
        TextInput(key="ticket", prompt="What is your ticket number?"),
        TextInput(key="name", prompt="What name should we use?"),
    ],
    routes={
        "topic": lambda value, answers: "ticket" if value == "support" else "name",
        "ticket": "name",
        "name": None,
    },
    cleanup=True,
)
answers = await form.run(client, chat_id)
```

Use one active flow per private chat and create fresh field instances for each run. Stateful fields keep intermediate selections or photos. Each adapter scopes its listener to its bot. Create one adapter per native client.

## Field API

- `await field.ask(client, chat_id, timeout=120)` returns `(value, tracked_message_ids)`.
- `await field.ask_value(client, chat_id, timeout=120)` returns just the field value.
- Standalone field calls raise `TimeoutError` on inactivity and `asyncio.CancelledError` on `/cancel`. The form runners handle both and return `None`.
- Field keyword arguments include `validators` (synchronous predicates applied to the result), `error_message`, and `timeout_message`. Use `TextInput` validators to check free text.
- A form with `cleanup=True` schedules deletion of tracked prompts and user replies on completion, timeout, or cancellation. Telegram permissions and deletion windows apply. The timeout notice and your bot’s final reply are sent separately.

| Component | Configuration and result |
| --- | --- |
| `TextInput(key, prompt, **kwargs)` | Takes plain text. Returns a string. |
| `SelectMenu(key, prompt, options, **kwargs)` | Takes labels or a mapping of keys to labels. Returns the selected key. |
| `MultiSelectMenu(key, prompt, options, min_selections=0, max_selections=None, **kwargs)` | Takes `Option(key, label, icon="")` entries. Returns selected keys in declaration order. `columns` controls button layout. |
| `NestedMenu(key, prompt, menu_data, **kwargs)` | Takes a nested dictionary. Returns the selected leaf value. Labels for Back and Home and the success message are configurable. |
| `RatingStars(key, prompt, max_stars=5, **kwargs)` | Returns the confirmed integer rating. Set `submit_button_text` and `success_message_format` to localize it. |
| `ConfirmDialog(prompt, yes_text=…, no_text=…, **kwargs)` | Returns `True` for Yes and `False` for No. The field key is `confirm`. |
| `JoinChecker(key, prompt, channels, mode="all", **kwargs)` | Takes channel IDs or handles. Returns `True` after verification. Use `mode="any"` to require one channel. Named channels get join links. |
| `PhotoCollector(key, prompt, min_photos=1, max_photos=None, **kwargs)` | Returns a list of photo file IDs after the user presses Done. Treat IDs as specific to the receiving bot and backend. |
| `BroadcastSender(user_ids, prompt=…, **kwargs)` | Copies the next accepted message to recipients and returns `{"success": ..., "failed": ..., "total": ...}`. The field key is `broadcast`. Put this component behind your bot’s admin authorization. |
| `ChunkSender.send(client, chat_id, text, max_chars=4000, delay=0.1, **kwargs)` | Sends long output as multiple messages and returns them in order. Extra arguments are native send options. Adapter message results expose the SDK object as `.native`. |

## Components added in 1.2

| Component | Result and behavior |
| --- | --- |
| `ContactInput(key, prompt, *, share_text=…, close_text=…, **kwargs)` | Accepts a shared contact or a typed phone number. Returns 7–15 ASCII digits with an optional leading +. Treat the number as user-provided data. |
| `LocationInput(key, prompt, *, share_text=…, close_text=…, **kwargs)` | Returns latitude and longitude for a shared location, or an address string under the address key when typed. |
| `VoiceNoteInput(key, prompt, min_duration=0, max_duration=None, **kwargs)` | Accepts a voice note within the configured duration in seconds. Returns file_id and duration. |
| `QuantityStepper(key, prompt, minimum=0, maximum=100, initial=None, step=1, **kwargs)` | Lets users increment or decrement an integer within bounds and returns it after confirmation. The default initial value is minimum. |
| `RankingMenu(key, prompt, options, count=None, **kwargs)` | Accepts a list of labels or a mapping of keys to labels. Users can undo the last pick. Returns keys in ranked order, after count selections or after ranking all options by default. |
| `TagInput(key, prompt, min_tags=0, max_tags=10, **kwargs)` | Adds one tag per text message, rejects case-insensitive duplicates, and lets the user remove tags. Returns tags in order after Done. |
| `RepeatableGroup(key, fields_factory, *, min_entries=1, max_entries=10, **kwargs)` | Calls a factory for fresh fields for each entry, then offers Add entry or Done once the minimum is met. Returns a list of answer dictionaries. |
| `MessagePreview(key, prompt, draft, *, max_length=3000, **kwargs)` | Shows a plain-text draft and accepts a replacement. Returns action and text. Discard returns text=None. The calling bot sends approved drafts. |
| `LanguagePicker(key, prompt, languages, **kwargs)` | Displays a mapping of locale codes to labels and returns the selected code. The calling bot applies the locale. |
| `SupportHandoff(key, prompt, summary=None, **kwargs)` | Returns requested and summary. The summary is returned only after explicit consent. Connect the result to your bot’s own support workflow. |


Contact and location sharing buttons are for private chats. Users can type a phone number or address instead. These fields send a short message to remove their keyboard when they end. Set `share_text` and `close_text` to localize those labels. Voice note duration is in seconds and media identifiers are specific to the bot and backend that received them.

```python
from chatpack import Form, LanguagePicker, QuantityStepper, RepeatableGroup, TextInput

form = Form([
    LanguagePicker("language", "Choose a language", {"en": "English", "fa": "فارسی"}),
    RepeatableGroup("guests", lambda: [
        TextInput("name", "Guest name?"),
        QuantityStepper("tickets", "How many tickets?", minimum=1, maximum=6),
    ], max_entries=6),
], cleanup=True)

answers = await form.run(client, chat_id)
```

The example returns a locale code and a list of guests with their selected ticket quantities. Apply localization and store answers inside your own bot. Limit retention of personal data such as locations, phone numbers, and voice notes.

## Routing and troubleshooting

- **Buttons spin or prompt hangs.** For Telethon and aiogram, pass the adapter to ChatPack and register it before running your bot. If using Pyrogram install the early interceptors. A sequential dispatcher cannot handle answers while the start handler is waiting.
- **Callback reaches another handler.** ChatPack handles namespaced `cp:` callbacks. The adapters accept only callbacks from the currently active private-chat prompt. Stale and unrelated callbacks remain available to application handlers. Use short unique field keys without colons and keep the full callback within Telegram’s 64-byte limit.
- **Membership stays unverified.** Give the bot permission to inspect channel membership and check the channel identifiers. Telegram can restrict membership queries unless the bot is an administrator. A missing, banned, or nonmember restricted account counts as unjoined.
- **Messages remain after cleanup.** Telegram limits which messages a bot can delete and for how long. Verify that the bot has permission to remove incoming messages.
- **Photo IDs or broadcast differ across backends.** File identifiers and copyable media depend on Telegram and the SDK. Broadcasting requires a reachable destination and only accepts message types the backend can copy. Use the same backend when reusing photo file IDs.
- **Formatting differs.** Set the native client's parse mode to suit the messages you send. Keep untrusted user input out of formatted markup or escape it for the selected parse mode.

Explore the tutorials and component examples on the website. The [full Pyrogram demo](../example.py) remains available as a runnable example. [English website](https://chatpack.setayesh-soheili.ir/docs/) · [مستندات فارسی](https://chatpack.setayesh-soheili.ir/fa/docs/)

