from chatpack.components.select import SelectMenu


class LanguagePicker(SelectMenu):
    """Return a locale code from an app-provided mapping of codes to labels."""

    def __init__(self, key, prompt, languages, **kwargs):
        if not isinstance(languages, dict) or not languages:
            raise ValueError("Pass at least one locale code and label as a dictionary.")
        super().__init__(key, prompt, dict(languages), **kwargs)

    def _get_kwargs(self, is_retry=False):
        return {"reply_markup": self._build_keyboard()}

