from .types import Ad

def split_ames_soeurs(message: str) -> list[Ad]:
    text = message.strip()

    return [Ad(index=0, text=text)] if text else []
