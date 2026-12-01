from pyrogram.types import Message

from chatpack.core.field import BaseField


class VoiceNoteInput(BaseField):
    """Collect a voice note with duration bounds in seconds."""

    def __init__(self, key, prompt, min_duration=0, max_duration=None, **kwargs):
        super().__init__(key, prompt, **kwargs)
        if type(min_duration) is not int or min_duration < 0:
            raise ValueError("min_duration must be a nonnegative integer.")
        if max_duration is not None and (type(max_duration) is not int or max_duration < min_duration):
            raise ValueError("max_duration must be an integer at least as large as min_duration.")
        self.min_duration, self.max_duration = min_duration, max_duration

    async def process_response(self, update, sent_message):
        if isinstance(update, Message) and update.voice is not None:
            voice = update.voice
            return {"file_id": voice.file_id, "duration": voice.duration}
        return None

    def _validate(self, value):
        duration = value["duration"]
        return (
            duration >= self.min_duration
            and (self.max_duration is None or duration <= self.max_duration)
            and super()._validate(value)
        )

