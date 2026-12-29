from dataclasses import dataclass

@dataclass(frozen=True)
class Ad:
    index: int
    text: str
