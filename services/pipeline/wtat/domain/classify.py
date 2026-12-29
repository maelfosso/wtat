from dataclasses import dataclass
import re
import unicodedata
from unidecode import unidecode

def normalize(text: str | None) -> str:
    text = unicodedata.normalize("NFKC", text or "")
    return unidecode(text).lower()


@dataclass(frozen=True)
class Classification:
    is_matrimonial: bool
    post_format: str | None
    method: str = "regex_v0"
    confidence: float | None = None
    classifier_version: str = "v1"

def classify_warman(message: str) -> Classification:
    s = normalize(message)
    has_ad = "recherche ndolo" in s or bool(
        re.search(r"(?m)^\s*(djo|resse)\s*\d+", s)
    )
    if not has_ad:
        return Classification(False, None)

    is_sunday = "chaque dimanche" in s or bool(
        re.search(r"(?m)^\s*(djo|resse)\s*\d+", s)
    )
    return Classification(True, "Dimanche" if is_sunday else "Special")

def classify_cheldim(message: str) -> Classification:
    s = normalize(message)

    if re.search(r"coeur[^\n]{0,40}a\s+prendre", s):
        return Classification(True, "CoeurAPrendre")
    if "profil verifie" in s:
        return Classification(True, "ProfilVerifie")
    if "diaspora ndolo" in s:
        return Classification(True, "DiasporaNdolo")
    if re.search(r"(?m)^\s*(homme|femme)\b", s) and "ans" in s:
        return Classification(True, "ProfilStandard")

    return Classification(False, None)

def classify_ames_soeurs(message: str) -> Classification:
    s = normalize(message)
    if re.search(r"coeur[^\n]{0,40}a\s+prendre", s):
        return Classification(True, "CoeurAPrendre")

    if (
        re.search(r"(?m)^\s*(homme|femme)\b", s)
        and "ans" in s
        and any(
            k in s
            for k in ("profession", "enfant", "origine", "ville",
                      "diplome", "statut matrimonial", "religion")
        )
    ):
        return Classification(True, "ProfilStandard")

    return Classification(False, None)

PAGE_CLASSIFIERS = {
    "100064668222513": classify_warman,
    "100082876987694": classify_cheldim,
    "61569565962838": classify_ames_soeurs,
}

def classify_post(message: str, page_id: str) -> Classification:
    fn = PAGE_CLASSIFIERS.get(page_id)
    if fn is None:
        return Classification(False, None, method="unknown_page")

    return fn(message)
