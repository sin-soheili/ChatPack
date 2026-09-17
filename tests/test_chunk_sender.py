"""Tests for the long-text chunker used to bypass Telegram's message limit."""

import asyncio

from conftest import CHAT_ID
from chatpack import ChunkSender

CONTENT = "\n".join(f"line {index} " + "x" * 40 for index in range(60))


def test_short_text_stays_in_a_single_chunk():
    assert ChunkSender.split_text("hello") == ["hello"]


def test_chunks_are_never_longer_than_the_limit():
    chunks = ChunkSender.split_text(CONTENT, max_chars=100)

    assert all(len(chunk) <= 100 for chunk in chunks)
    assert "\n".join(chunks) == CONTENT


def test_a_single_oversized_line_is_hard_split():
    text = "x" * 250

    chunks = ChunkSender.split_text(text, max_chars=100)

    assert [len(chunk) for chunk in chunks] == [100, 100, 50]
    assert "".join(chunks) == text


def test_long_lines_after_short_ones_still_respect_the_limit():
    text = "short\n" + "y" * 180 + "\nshort"

    chunks = ChunkSender.split_text(text, max_chars=100)

    assert all(len(chunk) <= 100 for chunk in chunks)
    assert "".join(chunks).count("y") == 180


def test_send_dispatches_every_non_empty_chunk(client):
    async def scenario():
        return await ChunkSender.send(
            client=client, chat_id=CHAT_ID, text="a\n\nb", max_chars=1, delay=0
        )

    sent = asyncio.run(scenario())

    assert len(sent) == 2  # the blank line is dropped
    assert client.all_texts() == ["a", "b"]


def test_send_forwards_extra_kwargs_to_telegram(client):
    async def scenario():
        return await ChunkSender.send(
            client=client,
            chat_id=CHAT_ID,
            text="hello",
            delay=0,
            disable_web_page_preview=True,
        )

    asyncio.run(scenario())

    assert client.sent[0]["kwargs"] == {"disable_web_page_preview": True}
