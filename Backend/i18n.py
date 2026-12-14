"""
Translation of the texts the user sees. The texts are written in English in the code and wrapped in tr(); the other
languages are dictionaries English -> translation in Backend/translations/<code>.py. A text missing there stays English.
Many texts are translated where they are defined (class attributes, module constants), so the language is set once at
the start, before the app modules are imported (main.py), and a change applies after a restart.
Texts with values use named fields: tr("Width must be at least {minimum}").format(minimum=...).
Backend/translations/check.py lists the texts that have no translation yet and the translations no text uses.
"""
import importlib

LANGUAGES = {"en": "English", "de": "Deutsch"} # code: name in its own language
DEFAULT = "en"

_texts = {}
_language = DEFAULT


def set_language(code):
    global _texts, _language
    if code not in LANGUAGES:
        code = DEFAULT
    _language = code
    _texts = {} if code == DEFAULT else importlib.import_module(f"Backend.translations.{code}").TEXTS


def language():
    return _language


def tr(text):
    return _texts.get(text, text)


def N_(text):
    # marks a text that is used as a name (e.g. of a page) and translated with tr() where it is shown, so that
    # Backend/translations/check.py finds it
    return text
