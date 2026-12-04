"""Utilidades de texto compartidas."""
import unicodedata


def normalize(text: str) -> str:
    """Minúsculas y sin tildes, para comparar texto escrito por usuarios."""
    text = unicodedata.normalize("NFD", text.lower())
    return "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
