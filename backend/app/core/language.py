from typing import Literal

# Adding a language: extend this type, the names below and the e-mail texts, then add a frontend locale file.
Language = Literal["en", "pl"]

DEFAULT_LANGUAGE: Language = "en"

LANGUAGE_NAMES: dict[str, str] = {"en": "English", "pl": "Polish"}
