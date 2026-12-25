from enum import StrEnum


class Language(StrEnum):
    """The languages we claim to support. Hinglish is spoken under Hindi."""

    HINDI = "hi-IN"
    ENGLISH = "en-IN"

    @property
    def spoken_name(self) -> str:
        """As Sarvam's voice agents name it, such as "Hindi"."""
        return self.name.capitalize()
