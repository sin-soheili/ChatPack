![ChatPack](https://raw.githubusercontent.com/sin-soheili/ChatPack/main/assets/banner.jpg)

# ChatPack

ChatPack is an open-source Python toolkit for building interactive Telegram bots with **Pyrogram 2**, **Telethon 1**, or **aiogram 3**. Await forms, menus, and other interactions from your bot’s command handlers.

## Documentation

Start on the ChatPack website for installation, runnable examples for each framework, the component reference, and troubleshooting.

**[English documentation](https://chatpack.setayesh-soheili.ir/docs/)** · **[مستندات فارسی](https://chatpack.setayesh-soheili.ir/fa/docs/)** · [ChatPack website](https://chatpack.setayesh-soheili.ir/)

## Installation

ChatPack requires Python 3.10 or later. Install the package for your framework.

| Framework | Command |
| --- | --- |
| Pyrogram | `python -m pip install chatpack-ui` |
| Telethon | `python -m pip install "chatpack-ui[telethon]"` |
| aiogram | `python -m pip install "chatpack-ui[aiogram]"` |

For changes ahead of the published release, install from a checkout with `python -m pip install .`, `python -m pip install ".[telethon]"`, or `python -m pip install ".[aiogram]"`. Follow the [framework setup instructions](https://chatpack.setayesh-soheili.ir/docs/#install) before running your bot.

## What you can build

- **Conversations:** `Form`, `BranchingForm`, `RepeatableGroup`, and `ConfirmDialog`.
- **Menus and decisions:** `SelectMenu`, `MultiSelectMenu`, `Option`, `NestedMenu`, `RankingMenu`, `RatingStars`, `QuantityStepper`, and `LanguagePicker`.
- **Input and media:** `TextInput`, `TagInput`, `ContactInput`, `LocationInput`, `PhotoCollector`, and `VoiceNoteInput`.
- **Support and messaging:** `MessagePreview`, `SupportHandoff`, `JoinChecker`, `BroadcastSender`, and `ChunkSender`.

## Source and development

From a checkout, install the test dependencies and run the offline suite.

```sh
python -m pip install -e ".[dev,telethon,aiogram]"
python -m pytest
```

[GitHub Issues](https://github.com/sin-soheili/ChatPack/issues) · [Telegram channel](https://t.me/backpack_dev) · [@thenewbiebackpack](https://t.me/thenewbiebackpack)

ChatPack is distributed under the MIT license.
