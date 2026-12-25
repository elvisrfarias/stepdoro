"""Idioma da interface. Os textos do código são em português; en.py tem a tradução.

Para acrescentar um idioma: crie um arquivo como en.py e inclua-o em LANGUAGES.
"""
from gi.repository import GLib

from . import en

LANGUAGES = {"pt": {}, "en": en.TEXTS}
current = "pt"


def system_language():
    """O do computador, se houver tradução; senão, inglês."""
    code = GLib.get_language_names()[0][:2].lower()
    return code if code in LANGUAGES else "en"


def set_language(choice):
    """choice é 'auto' ou uma chave de LANGUAGES. Devolve True se o idioma mudou."""
    global current
    before, current = current, system_language() if choice == "auto" else choice
    return current != before


def _(text, **values):
    """Texto no idioma atual, com os valores no lugar de {nome}."""
    text = LANGUAGES[current].get(text, text)
    return text.format(**values) if values else text


def decimal(text):
    """'2.5' vira '2,5' em português."""
    return text.replace(".", ",") if current == "pt" else text
