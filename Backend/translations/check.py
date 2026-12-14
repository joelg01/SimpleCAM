"""
Checks the translations against the texts of the app:
    .venv\\Scripts\\python.exe -m Backend.translations.check [--missing]
It reads every tr("...") and N_("...") with a written text in main.py, Backend and Frontend and lists per language the
texts without a translation (where they are), the translations no text uses any more (the English text was changed or
removed), and translations whose {fields} differ from the English text (format() would fail or lose a value).
--missing prints the missing texts as dictionary entries to copy into the language file and translate.
Exits with 1 if it found a problem.
"""
import ast
import glob
import importlib
import os
import re
import string
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)

from Backend.i18n import DEFAULT, LANGUAGES # noqa: E402 (after the path)

MARKERS = ("tr", "N_")


def source_files():
    files = [os.path.join(ROOT, "main.py")]
    for folder in ("Backend", "Frontend"):
        files += glob.glob(os.path.join(ROOT, folder, "**", "*.py"), recursive=True)
    return [f for f in files if os.sep + "translations" + os.sep not in f]


def texts():
    # text: first place it is used ("file:line")
    found = {}
    for path in source_files():
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read(), path)
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in MARKERS
                    and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
                found.setdefault(node.args[0].value, f"{os.path.relpath(path, ROOT)}:{node.lineno}")
    return found


def fields(text):
    return sorted(name for _, name, _, _ in string.Formatter().parse(text) if name)


def check(language, used, show_missing):
    translations = importlib.import_module(f"Backend.translations.{language}").TEXTS
    missing = [text for text in used if text not in translations]
    unused = [text for text in translations if text not in used]
    wrong = [text for text in used if text in translations and fields(text) != fields(translations[text])]
    print(f"{LANGUAGES[language]} ({language}): {len(used) - len(missing)} of {len(used)} texts translated")
    for text in missing:
        print(f"  missing  {used[text]}: {short(text)}")
    for text in unused:
        print(f"  unused   {short(text)}")
    for text in wrong:
        print(f"  fields   {used[text]}: {fields(text)} in English, {fields(translations[text])} translated: {short(text)}")
    if show_missing and missing:
        print("\n# missing, translate and add to TEXTS:")
        for text in missing:
            print(f"    {text!r}:\n        {text!r},")
    return not (missing or unused or wrong)


def short(text):
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= 100 else text[:97] + "..."


def main():
    used = texts()
    ok = all([check(language, used, "--missing" in sys.argv) for language in LANGUAGES if language != DEFAULT])
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
