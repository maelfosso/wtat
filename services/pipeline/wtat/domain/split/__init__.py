from .ames_soeurs import split_ames_soeurs
from .types import Ad

SPLITTERS = {
    ("61569565962838", "CoeurAPrendre"): split_ames_soeurs,
    ("61569565962838", "ProfilStandard"): split_ames_soeurs
}

def split_post(post: str, page_id: str, post_format: str) -> list[Ad]:
    fn = SPLITTERS.get((page_id, post_format))
    if not post or not fn:
        return []
    return fn(post) if post else []
