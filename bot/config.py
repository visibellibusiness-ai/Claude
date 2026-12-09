"""Impostazioni di base. Stile, argomenti e formato li decide Claude e li
affina in base alle prestazioni (vedi posts/strategy.md)."""

PAGE_NAME = "You Did Not Know"
PAGE_HANDLE = "@you.didnot.know"

NICHE = (
    "surprising, verified facts about science, the human body, animals, history, "
    "space, psychology and the world, for an international English-speaking audience aged 18-45"
)

# Solo spunti iniziali: Claude è libero di uscirne se i dati lo suggeriscono
STARTING_IDEAS = [
    "human body",
    "animals",
    "space",
    "history",
    "psychology",
    "everyday science",
    "geography and strange places",
    "food",
    "technology",
    "oceans",
]

MODEL = "claude-opus-5-5"

# Grafica carosello (formato 4:5 consigliato da Instagram per il feed)
WIDTH, HEIGHT = 1080, 1350
# Stile di marca (bot/style.py): "mystery", in coppia con la musica.
# Claude sceglie solo la palette (5 varianti) dentro lo stile.
BRAND_STYLE = "mystery"
# Generi musicali dei Reel (bot/music.py): ogni Reel ne usa uno diverso dagli ultimi due (vedi main.pick_music)
# Esperimento sui Reel (9/11/2026): tre versioni a rotazione per capire cosa abbassa il tasso di salto.
# Il Trial Reel non è disponibile (Instagram: "Trial Reel Not Enough Followers"), quindi escono come Reel normali.
# Per spegnere l'esperimento basta mettere VARIANT_EXPERIMENT = False.
import json as _json
from pathlib import Path as _Path

# Account che il bot può taggare: solo quelli di questa lista, verificati a mano sulla pagina pubblica
# di Instagram il 09/11/2026 (con Instagram Login l'API non permette di verificarli: il campo business_discovery non esiste).
TAG_ACCOUNTS: dict = _json.loads((_Path(__file__).parent / "tag_accounts.json").read_text())
TAGS_ENABLED = True  # tag di account verificati (9/11/2026); False per spegnerli
MAX_HASHTAGS = 5  # limite dell'app Instagram, regola di Andrea del 9/11/2026
VARIANT_EXPERIMENT = True
VARIANTS = ["short", "answer", "direct"]


# Formato "risposta lampo" (bot/flash.py), scelto da Andrea il 26/11/2026: un Reel sì e uno no,
# alternato alle versioni a schede, per confrontare il tasso di salto. False per spegnerlo.
FLASH_EVERY_OTHER = True


# Un post di fatti su CAROUSEL_EVERY è un carosello, gli altri sono Reel (ordine di Andrea del 9/12/2026:
# «Yes, bring them back», un carosello ogni 6 post). Dal 9/11 il codice forzava solo Reel. 0 per spegnerlo.
CAROUSEL_EVERY = 6


def next_variant(history: list) -> str:
    """La versione che tocca al prossimo post di fatti: "carousel" ogni CAROUSEL_EVERY post, altrimenti
    con FLASH_EVERY_OTHER un Reel su due è "flash" e gli altri ruotano tra le versioni a schede già usate
    (campo "variant" nello storico). Le rubriche news non contano."""
    posts = [h for h in history if h.get("format") in ("reel", "carousel") and h.get("series", "facts") != "news"]
    since = 0
    for h in reversed(posts):
        if h["format"] == "carousel":
            break
        since += 1
    if CAROUSEL_EVERY and since >= CAROUSEL_EVERY - 1:
        return "carousel"
    reels = [h for h in history if h.get("format") == "reel" and h.get("series", "facts") != "news"]
    if FLASH_EVERY_OTHER and (not reels or reels[-1].get("variant") != "flash"):
        return "flash"
    used = sum(1 for h in history if h.get("variant") in VARIANTS)
    return VARIANTS[used % len(VARIANTS)]


MUSIC_PRESETS = ["mystery", "lofi", "documentary"]  # curious_pop e chill_house esistono in music.py ma Andrea li ha bocciati (30/10/2026)
# Immagine di copertina generata con un modello open source (bot/imagegen.py)
COVER_ART = True

# Ogni quanti giorni Claude rivede la strategia in base ai risultati
REFLECT_EVERY_DAYS = 7
# Dopo quante ore dalla pubblicazione le statistiche sono abbastanza stabili
INSIGHTS_MIN_AGE_HOURS = 48
