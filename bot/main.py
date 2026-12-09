"""Ciclo completo: genera → disegna → pubblica → registra nello storico.

Uso:
    python -m bot.main learn     # aggiorna statistiche e, se è ora, la strategia
    python -m bot.main create    # genera e disegna, salva posts/pending.json
    python -m bot.main publish   # pubblica il post in pending.json (richiede i secret)
    aggiungi --series news per la rubrica news quotidiana
"""

import argparse
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from bot import config
from bot.generate import generate_post
from bot.reel import render_reel
from bot.render import render_post, render_story, render_with_templates

ROOT = Path(__file__).resolve().parent.parent
HISTORY = ROOT / "posts" / "history.json"
PENDING = ROOT / "posts" / "pending.json"
QUEUE = ROOT / "posts" / "queue"
STRATEGY = ROOT / "posts" / "strategy.md"
STATE = ROOT / "posts" / "state.json"
REPORT = ROOT / "posts" / "report.md"


def load_history() -> list[dict]:
    return json.loads(HISTORY.read_text()) if HISTORY.exists() else []


def load_state() -> dict:
    return json.loads(STATE.read_text()) if STATE.exists() else {"followers_log": []}


def learn() -> None:
    from bot.learn import reflect, should_reflect, update_account_log, update_metrics

    history, state = load_history(), load_state()
    snapshot = update_metrics(history)
    state["followers_log"].append(snapshot)
    HISTORY.write_text(json.dumps(history, ensure_ascii=False, indent=2))
    print(f"Statistiche aggiornate. Follower: {snapshot['followers']}")
    try:
        days = update_account_log(state)
        print(f"Copertura dell'account salvata per {len(days)} giorni (divisa tra follower e non follower)")
    except Exception as e:  # le statistiche dell'account sono un extra: non fermano il resto
        print(f"Copertura dell'account non aggiornata: {e}")
    try:
        from bot.report import build_report

        REPORT.write_text(build_report(history, state))
        print("Rapporto aggiornato in posts/report.md")
    except Exception as e:  # il rapporto è un extra: non ferma il resto
        print(f"Rapporto non aggiornato: {e}")
    if should_reflect(state, history):
        strategy = STRATEGY.read_text() if STRATEGY.exists() else ""
        STRATEGY.write_text(reflect(history, strategy, state["followers_log"], state.get("account_log")) + "\n")
        state["last_reflection"] = snapshot["date"]
        print("Strategia aggiornata in posts/strategy.md")
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2))


def hashtag_line(post: dict) -> str:
    """Al massimo config.MAX_HASHTAGS hashtag, senza doppioni, nell'ordine scelto (i più specifici per primi)."""
    seen: list[str] = []
    for t in post["hashtags"]:
        tag = "#" + t.lstrip("#").replace(" ", "")
        if len(tag) > 1 and tag.lower() not in [s.lower() for s in seen]:
            seen.append(tag)
    return " ".join(seen[: config.MAX_HASHTAGS])


def build_caption(post: dict) -> str:
    tags = hashtag_line(post)
    return f"{post['caption']}\n\n{tags}"


def pick_music(wanted: str | None, history: list[dict]) -> str:
    """Genere musicale del Reel: quello voluto da Claude se è valido e diverso dagli ultimi due Reel,
    altrimenti il genere che non si sente da più tempo."""
    recent = [h["music"] for h in history if h.get("format") == "reel" and h.get("music")][-2:]
    if wanted in config.MUSIC_PRESETS and wanted not in recent:
        return wanted
    last_used = {m: i for i, m in enumerate(h.get("music") for h in history if h.get("format") == "reel")}
    return min((m for m in config.MUSIC_PRESETS if m not in recent), key=lambda m: last_used.get(m, -1))


def build_carousel_caption(post: dict) -> str | None:
    """Per il carosello: il testo di ogni slide con i crediti della sua foto (il Reel tiene la didascalia breve)."""
    from bot.captions import build

    tags = hashtag_line(post)
    return build(post, tags)


def load_templates() -> dict:
    """I template PSD in templates/, se ci sono: altrimenti si usa lo stile Mystery."""
    try:
        from bot.template import available

        return available()
    except Exception as e:  # un template illeggibile non deve fermare la pubblicazione
        print(f"Template non utilizzabili, uso lo stile predefinito: {e}")
        return {}


def _preset(rel: str | None, credit: str | None, generated: bool = False) -> dict | None:
    """Foto già scelta e salvata nel repo (percorso relativo alla radice, per esempio
    posts/queue/foto.jpg): in quel caso non si cerca niente online."""
    if rel and (ROOT / rel).exists():
        return {"path": str(ROOT / rel), "credit": credit, "generated": generated}
    return None


def attach_images(post: dict, out_dir: Path) -> None:
    """Un'immagine per copertina e slide (foto con licenza libera o generata) e crediti in caption."""
    from bot.images import credits_line, get_image

    out_dir.mkdir(parents=True, exist_ok=True)
    space = post.get("category", "").lower() in ("space", "spazio")
    cover = _preset(post.get("cover_image"), post.get("cover_credit"), post.get("cover_generated", False)) or get_image(post.get("image_query", ""), post.get("image_prompt", ""), post["hook"], out_dir / "img_cover.jpg", space)
    if cover:
        post["cover_image"], post["cover_credit"] = cover["path"], cover["credit"]
        post["cover_generated"] = bool(cover.get("generated"))
    results = [cover]
    for i, s in enumerate(post["slides"], start=1):
        r = _preset(s.get("image"), s.get("credit"), s.get("generated", False)) or get_image(s.get("image_query", ""), s.get("image_prompt", ""), f"{s['title']}. {s['body']}", out_dir / f"img_{i:02d}.jpg", space)
        if r:
            s["image"], s["credit"] = r["path"], r["credit"]
            s["generated"] = bool(r.get("generated"))
        results.append(r)
    # dichiarazione AI: vale per il post se almeno un'immagine è generata, per la Story se lo è la copertina
    post["ai_generated"] = any(r and r.get("generated") for r in results)
    post["cover_ai_generated"] = bool(cover and cover.get("generated"))
    line = credits_line(results)
    post["caption_plain"] = post["caption"]  # senza crediti: serve alla didascalia del carosello
    if line:
        post["caption"] = f"{post['caption']}\n\n{line}"


def pending_path(series: str) -> Path:
    # ogni serie ha il suo post in attesa: le news vecchie non bloccano le curiosità
    return PENDING if series == "facts" else ROOT / "posts" / f"pending_{series}.json"


DISCARDED = ROOT / "posts" / "discarded.json"
# Un post in attesa che fallisce la pubblicazione questo numero di volte si scarta e se ne crea
# uno nuovo (26/11/2026: un Reel bloccato dal 22/11 veniva riproposto a ogni giro, all'infinito).
MAX_PUBLISH_ATTEMPTS = 2


def _discard(pending: Path, reason: str) -> None:
    """Toglie il post in attesa e lo annota in posts/discarded.json, così il giro ne crea uno nuovo."""
    data = json.loads(pending.read_text())
    log = json.loads(DISCARDED.read_text()) if DISCARDED.exists() else []
    log.append({
        "date": data.get("date"),
        "series": data.get("series"),
        "topic": data.get("topic"),
        "hook": data.get("hook"),
        "attempts": data.get("attempts", 0),
        "errors": data.get("errors", []),
        "reason": reason,
        "discarded_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    })
    DISCARDED.write_text(json.dumps(log, ensure_ascii=False, indent=2))
    pending.unlink()


def _prepare_video(data: dict) -> None:
    """Il video non è nel repo (.gitignore): se il post in attesa è un Reel lo si ridisegna QUI,
    nel passo create, così il passo "Metti online i video" del workflow lo trova e lo carica.
    Prima veniva ridisegnato solo in publish, dopo il caricamento: Instagram riceveva un link 404."""
    fmt = data.get("format")
    if fmt == "reel":
        _video(data)
    elif fmt == "news":
        _video(data, "reel")


def create(post_file: str | None, series: str = "facts") -> None:
    pending = pending_path(series)
    if pending.exists():
        data = json.loads(pending.read_text())
        age = datetime.now(timezone.utc) - datetime.strptime(data["date"], "%Y%m%d-%H%M").replace(tzinfo=timezone.utc)
        if series == "news" and age > timedelta(hours=12):
            print("Rubrica news in attesa da troppo tempo: la sostituisco con quella di oggi")
            _discard(pending, "rubrica news più vecchia di 12 ore")
        elif data.get("attempts", 0) >= MAX_PUBLISH_ATTEMPTS:
            print(f"::warning::Post in attesa scartato dopo {data['attempts']} pubblicazioni fallite "
                  f"({data.get('hook')}): ne creo uno nuovo. Dettagli in posts/discarded.json")
            _discard(pending, f"{data['attempts']} pubblicazioni fallite")
        else:
            print(f"C'è già un post in attesa ({pending.name}, tentativi falliti: {data.get('attempts', 0)}): "
                  "lo pubblico invece di crearne uno nuovo")
            _prepare_video(data)
            return

    history = load_history()
    n = len(history)
    strategy = STRATEGY.read_text() if STRATEGY.exists() else ""

    queued = sorted(QUEUE.glob("*.json")) if QUEUE.exists() and series == "facts" else []
    if post_file:
        post = json.loads(Path(post_file).read_text())
    elif series == "news":
        from bot.news import generate_news

        post = generate_news(history)
    elif queued:
        # i post messi a mano in posts/queue/ hanno la precedenza
        post = json.loads(queued[0].read_text())
        queued[0].unlink()
    else:
        variant = config.next_variant(history) if config.VARIANT_EXPERIMENT else None
        post = generate_post(history, strategy, variant)
        if variant:
            post["variant"] = variant
            post["format"] = "carousel" if variant == "carousel" else "reel"  # l'esperimento riguarda i Reel; ogni 6 post un carosello
            post["trial"] = False  # il Trial non è disponibile a questo numero di follower
            print(f"Esperimento Reel: versione {variant}")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M")
    rel_dir = Path("posts") / stamp
    out_dir = ROOT / rel_dir
    fmt = "news" if series == "news" else post.get("format", "carousel")
    templates = load_templates()
    if fmt in ("reel", "news"):
        post["music"] = pick_music(post.get("music"), history)
    if templates:
        attach_images(post, out_dir)
    elif config.COVER_ART and post.get("image_prompt") and not post.get("cover_image"):
        try:
            from bot.imagegen import generate

            art = out_dir / "cover_art.jpg"
            print("Immagine di copertina:", generate(post["image_prompt"], art))
            post["cover_image"] = str(art)
            post["ai_generated"] = post["cover_ai_generated"] = True
        except Exception as e:  # senza immagine il post esce con la copertina tipografica
            print(f"Immagine di copertina non generata: {e}")
    if fmt == "reel":
        render_reel(post, out_dir, theme_index=n)
        paths = [out_dir / "cover.jpg"]
    else:
        paths = render_with_templates(post, out_dir, templates) if templates else render_post(post, out_dir, theme_index=n)
        if fmt == "news":
            # la rubrica esce sia come carosello sia come Reel con le stesse notizie
            render_reel(post, out_dir / "reel", theme_index=n)
    story = None
    try:
        story = render_story(post, out_dir, templates, series)
    except Exception as e:  # la Story è un extra: se non si disegna, il post esce lo stesso
        print(f"Story non disegnata: {e}")
    (out_dir / "post.json").write_text(json.dumps(post, ensure_ascii=False, indent=2))
    caption = build_caption(post)
    try:
        carousel_caption = build_carousel_caption(post)
    except Exception as e:  # la didascalia con il testo delle slide è un extra: si usa quella di prima
        print(f"Didascalia del carosello non costruita: {e}")
        carousel_caption = None
    try:
        from bot.captions import per_slide

        slide_captions = per_slide(post)
    except Exception as e:  # extra: senza, il carosello esce con la sola didascalia unica
        print(f"Didascalie per slide non costruite: {e}")
        slide_captions = None
    pending.write_text(json.dumps({
        "date": stamp,
        "series": series,
        "format": fmt,
        "trial": fmt in ("reel", "news") and post.get("trial", False),
        "music": post.get("music_used"),
        "theme_index": n,
        "topic": post["topic"],
        "category": post.get("category", "?"),
        "hook": post["hook"],
        "slides": len(post["slides"]),
        "variant": post.get("variant"),
        "tags": [t.lstrip("@") for t in post.get("tag_accounts", [])][:2],
        "tag_reason": post.get("tag_reason", ""),
        "design": post.get("design_used") or post.get("design", {}),
        "images": [f"{rel_dir.as_posix()}/{p.name}" for p in paths],
        "story": f"{rel_dir.as_posix()}/{story.name}" if story else None,
        "ai": bool(post.get("ai_generated")),
        "story_ai": bool(post.get("cover_ai_generated")),
        "caption": caption,
        "carousel_caption": carousel_caption,
        "slide_captions": slide_captions,
    }, ensure_ascii=False, indent=2))
    print(f"Formato: {fmt}\nCategoria: {post.get('category', '?')}\nTopic: {post['topic']}\nSlide: {len(paths)} in {rel_dir}\n\n{caption}")
    if carousel_caption and fmt != "reel":
        print(f"\nDidascalia del carosello ({len(carousel_caption)} caratteri):\n{carousel_caption}")


def _video(pending: dict, sub: str = "") -> Path:
    """Il video non è nel repo: se manca (giro precedente fallito) lo ricrea."""
    out_dir = ROOT / Path(pending["images"][0]).parent
    video = out_dir / sub / "reel.mp4"
    if not video.exists():
        post = _relocate(json.loads((out_dir / "post.json").read_text()))
        render_reel(post, video.parent, theme_index=pending.get("theme_index", 0))
    return video


def _relocate(obj):
    """post.json salva percorsi assoluti della macchina che l'ha creato (/home/runner/...):
    li riporta alla cartella posts di questa copia del repo, se il file esiste qui."""
    if isinstance(obj, dict):
        return {k: _relocate(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_relocate(v) for v in obj]
    if isinstance(obj, str) and obj.startswith("/") and "/posts/" in obj and not Path(obj).exists():
        local = ROOT / "posts" / obj.split("/posts/", 1)[1]
        return str(local) if local.exists() else obj
    return obj


def _video_url(video: Path) -> str:
    """Indirizzo pubblico del video: con l'accesso Instagram il video non si carica a pezzi,
    lo scarica Instagram. Il workflow lo mette sul branch "media" (VIDEO_BASE_URL).
    Prima di darlo a Instagram si controlla che risponda davvero: un link 404 fa finire il
    container in ERROR senza spiegazione."""
    base = os.environ["VIDEO_BASE_URL"].rstrip("/")
    url = f"{base}/{video.relative_to(ROOT).as_posix()}"
    _check_public(url)
    return url


def _check_public(url: str, tries: int = 6, wait: int = 10) -> None:
    import time

    import requests

    status = None
    for i in range(tries):
        try:
            r = requests.head(url, timeout=30, allow_redirects=True)
            status = r.status_code
            if status == 200:
                print(f"Video raggiungibile: {url}")
                return
        except requests.RequestException as e:
            status = str(e)
        if i < tries - 1:
            time.sleep(wait)
    raise RuntimeError(f"Video non raggiungibile ({status}): {url}. Non lo mando a Instagram.")


def _cover_url(video: Path) -> str | None:
    """Indirizzo pubblico della copertina del Reel (cover.jpg accanto al video, già nel repo
    perché il workflow committa la cartella posts prima di pubblicare)."""
    cover = video.parent / "cover.jpg"
    if not cover.exists():
        return None
    base = os.environ["MEDIA_BASE_URL"].rstrip("/")
    return f"{base}/{cover.relative_to(ROOT).as_posix()}"


def choose_tags(pending: dict, history: list[dict]) -> list[str]:
    """Tag davvero ammessi: solo account della lista approvata (config.TAG_ACCOUNTS), non il
    nostro account, al massimo un post taggato al giorno e lo stesso account non più di una volta ogni 7 giorni."""
    wanted = [t for t in pending.get("tags", []) if t]
    if not wanted or not config.TAGS_ENABLED:
        return []
    now = datetime.now(timezone.utc)
    recent = []
    for h in history:
        if h.get("tags"):
            when = datetime.strptime(h["date"], "%Y%m%d-%H%M").replace(tzinfo=timezone.utc)
            recent.append((when, [t.lower() for t in h["tags"]]))
    if any(w.date() == now.date() for w, _ in recent):
        print("Tag: oggi c'è già un post con tag, questo esce senza")
        return []
    blocked = {t for w, ts in recent if now - w < timedelta(days=7) for t in ts}
    own = config.PAGE_HANDLE.lstrip("@").lower()
    approved = []
    for t in wanted:
        name = t.lstrip("@")
        if name.lower() == own or name.lower() in blocked:
            print(f"Tag @{name}: saltato (è il nostro account o già taggato negli ultimi 7 giorni)")
            continue
        if name.lower() not in config.TAG_ACCOUNTS:
            print(f"Tag @{name}: scartato, non è nella lista degli account approvati")
            continue
        print(f"Tag @{name.lower()}: approvato ({config.TAG_ACCOUNTS[name.lower()]}). Motivo dichiarato: {pending.get('tag_reason') or 'n/d'}")
        approved.append(name.lower())
    return approved


def publish(series: str = "facts") -> None:
    path = pending_path(series)
    if not path.exists():
        print("Nessun post in attesa")
        return
    try:
        _publish(path)
    except Exception as e:
        # Si conta il tentativo fallito nel post in attesa (il workflow lo committa sempre):
        # dopo MAX_PUBLISH_ATTEMPTS il prossimo create lo scarta e ne crea uno nuovo.
        if path.exists():
            data = json.loads(path.read_text())
            data["attempts"] = data.get("attempts", 0) + 1
            data.setdefault("errors", []).append(
                f"{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}: {str(e)[:300]}")
            path.write_text(json.dumps(data, ensure_ascii=False, indent=2))
            print(f"::error::Pubblicazione fallita (tentativo {data['attempts']} di {MAX_PUBLISH_ATTEMPTS}): {e}")
        raise


def _publish(path: Path) -> None:
    from bot import publish as publish_mod
    from bot.publish import publish_carousel, publish_reel, publish_story

    pending = json.loads(path.read_text())
    fmt = pending.get("format", "carousel")
    entries = []
    if fmt == "reel":
        reel = _video(pending)
        try:
            tags = choose_tags(pending, load_history())
        except Exception as e:  # i tag sono un extra: un errore qui non deve fermare il Reel
            print(f"::warning::Tag non preparati, pubblico senza: {e}")
            tags = []
        media_id, trial = publish_reel(_video_url(reel), pending["caption"], pending.get("trial", False), pending.get("ai", False), _cover_url(reel), tags)
        entries.append(("reel", media_id, trial))
    else:
        # Le immagini devono essere raggiungibili pubblicamente: il workflow le
        # committa nel repo prima di questo passo (vedi .github/workflows/post.yml).
        base = os.environ["MEDIA_BASE_URL"].rstrip("/")
        urls = [f"{base}/{p}" for p in pending["images"]]
        entries.append(("carousel", publish_carousel(urls, pending.get("carousel_caption") or pending["caption"], pending.get("ai", False), pending.get("slide_captions")), False))
        if fmt == "news":
            try:
                reel = _video(pending, "reel")
                media_id, trial = publish_reel(_video_url(reel), pending["caption"], pending.get("trial", False), pending.get("ai", False), _cover_url(reel))
                entries.append(("reel", media_id, trial))
            except Exception as e:  # il carosello è già uscito: non va ripubblicato
                print(f"Reel della rubrica non pubblicato: {e}")

    history = load_history()
    for kind, media_id, trial in entries:
        history.append({
            "date": pending["date"],
            "series": pending.get("series", "facts"),
            "topic": pending["topic"],
            "format": kind,
            "trial": trial,
            "music": pending.get("music") if kind == "reel" else None,
            "category": pending["category"],
            "hook": pending["hook"],
            "slides": pending["slides"],
            "variant": pending.get("variant") if kind == "reel" else None,
            "tags": list(publish_mod.TAGS_USED) if kind == "reel" and fmt == "reel" else [],
            "design": pending["design"],
            "media_id": media_id,
        })
        print(f"Pubblicato ({kind}): media_id={media_id}")
    HISTORY.write_text(json.dumps(history, ensure_ascii=False, indent=2))
    path.unlink()
    if pending.get("story"):
        # dopo il post e senza mai fermarlo: se la Story non esce, il post c'è già
        try:
            base = os.environ["MEDIA_BASE_URL"].rstrip("/")
            story_id = publish_story(f"{base}/{pending['story']}", pending.get("story_ai", False))
            print(f"Pubblicata Story: media_id={story_id}")
        except Exception as e:
            print(f"Story non pubblicata: {e}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["learn", "create", "publish"])
    parser.add_argument("--post-file", help="usa un JSON già pronto invece di chiamare Claude")
    parser.add_argument("--series", choices=["facts", "news"], default="facts", help="curiosità o rubrica news")
    args = parser.parse_args()
    if args.command == "learn":
        learn()
    elif args.command == "create":
        create(args.post_file, args.series)
    else:
        publish(args.series)


if __name__ == "__main__":
    main()
