from chatpack.components._inline import InlineField


class SupportHandoff(InlineField):
    """Return a handoff request and share a summary only with explicit consent."""

    def __init__(
        self, key, prompt, summary=None, *, request_text="Request an agent",
        cancel_text="Cancel", consent_prompt="Share this summary with the agent?",
        share_text="Share summary", private_text="Continue without sharing", **kwargs,
    ):
        super().__init__(key, prompt, **kwargs)
        if summary is not None and not isinstance(summary, str):
            raise TypeError("summary must be text or None.")
        self.summary = summary if summary and summary.strip() else None
        self.request_text, self.cancel_text = request_text, cancel_text
        self.consent_prompt = consent_prompt
        self.share_text, self.private_text = share_text, private_text
        if self.summary and len(self._consent_text().encode("utf-16-le")) // 2 > 4096:
            raise ValueError("The consent prompt and summary must fit in one Telegram message.")

    def _consent_text(self):
        return f"{self.consent_prompt}\n\n{self.summary}"

    def _reset(self):
        self._asking_consent = False

    def _display(self):
        return self._consent_text() if self._asking_consent else self.prompt

    def _buttons(self):
        actions = (
            [(self.share_text, "share"), (self.private_text, "private")]
            if self._asking_consent else [(self.request_text, "request")]
        )
        return self._keyboard([actions, [(self.cancel_text, "cancel")]])

    async def process_response(self, update, sent_message):
        action = self._segments(update, sent_message)
        if action == ["request"] and not self._asking_consent:
            await update.answer()
            if self.summary:
                self._asking_consent = True
                await self._refresh(sent_message)
                return None
            await self._finish(sent_message)
            return {"requested": True, "summary": None}
        if action == ["cancel"] or (self._asking_consent and action in (["share"], ["private"])):
            await update.answer()
            await self._finish(sent_message)
            return {
                "requested": action != ["cancel"],
                "summary": self.summary if action == ["share"] else None,
            }
        return None

