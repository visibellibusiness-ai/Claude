"""Yara Soleil (già Mina e Mila; dal 15/12/2026 il volto e il corpo sono quelli dell avatar KlingAI di Andrea, reso realistico), la persona AI di @itsyarasoleil (fino al 15/12/2026 @you.didnot.know) (decisione di Andrea del 14/12/2026, prova di un mese).

Un post: idea (Claude) -> foto (Seedream 5.5 edit con le due foto di riferimento, stile selfie da telefono: scelta di Andrea del 15/12/2026, foto B2) -> controllo
(Claude guarda la foto intera e due metà a piena risoluzione) -> per i Reel, clip MiniMax H3 e
controllo dei fotogrammi -> posts/pending_mina.json. La pubblicazione è un passo separato: nelle
prime due settimane parte solo dopo l'ok di Andrea (config MINA_AUTO_FROM).

Spesa fal: tetto mensile duro in bot/fal.py. Prima di iniziare un post si controlla che il costo
previsto ci stia tutto, così non si paga una foto per poi fermarsi prima del video.

Uso:
    python -m bot.mina create [--format reel|carousel|auto]
    python -m bot.mina publish
"""
import argparse
import base64
import io
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import anthropic
from PIL import Image

from bot import config, fal

ROOT = Path(__file__).resolve().parent.parent
MINA = ROOT / "posts" / "mina"
PENDING = ROOT / "posts" / "pending_mina.json"
HISTORY = ROOT / "posts" / "history.json"
REF = [MINA / "ref" / "face.jpg", MINA / "ref" / "figure.jpg"]

REEL_ASPECT = "9:16"
CAROUSEL_ASPECT = "4:5"
CAROUSEL_SLIDES = 4
REEL_SECONDS = 5
MAX_TRIES = 3  # prima foto più due rifacimenti, poi il post salta
ALTS: dict = {}  # testo alternativo scritto guardando la foto vera, per nome del file

PLAN_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "topic": {"type": "string"},
        "place": {"type": "string"},
        "outfit": {"type": "string"},
        "moment": {"type": "string"},
        "scene": {"type": "string"},
        "motion": {"type": "string"},
        "framings": {"type": "array", "items": {"type": "string"}},
        "caption": {"type": "string"},
        "hashtags": {"type": "array", "items": {"type": "string"}},
        "alt_texts": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["topic", "place", "outfit", "moment", "scene", "motion", "framings", "caption", "hashtags", "alt_texts"],
}

CHECK_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "counts": {"type": "string"},
        "problems": {"type": "array", "items": {"type": "string"}},
        "ok": {"type": "boolean"},
        "alt": {"type": "string"},
    },
    "required": ["counts", "problems", "ok", "alt"],
}


def _persona() -> dict:
    return json.loads((MINA / "persona.json").read_text())


def _history() -> list[dict]:
    return json.loads(HISTORY.read_text()) if HISTORY.exists() else []


def _claude(content: list, schema: dict, effort: str = "medium") -> dict:
    r = anthropic.Anthropic().messages.create(
        model=config.MODEL,
        max_tokens=8000,
        output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
        messages=[{"role": "user", "content": content}],
    )
    if r.stop_reason != "end_turn":
        raise RuntimeError(f"Risposta interrotta: {r.stop_reason}")
    return json.loads(next(b.text for b in r.content if b.type == "text"))


def _b64(im: Image.Image, side: int = 1400) -> dict:
    im = im.convert("RGB")
    im.thumbnail((side, side))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=88)
    return {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                        "data": base64.standard_b64encode(buf.getvalue()).decode()}}


def estimate(fmt: str) -> float:
    """Costo previsto del post con un rifacimento medio, per decidere se partire."""
    one = fal.seedream_cost(3)
    if fmt == "reel":
        return one * 2 + fal.VIDEO_PRICE_PER_S * REEL_SECONDS
    return one * CAROUSEL_SLIDES * 1.5


def plan(fmt: str) -> dict:
    p = _persona()
    # anche i post preparati e non pubblicati (prove, scartati): altrimenti ripete luogo e abito
    made = []
    for f in sorted((MINA / "posts").glob("*/plan.json"))[-30:]:
        q = json.loads(f.read_text())
        made.append(f"- {q.get('topic')} | place: {q.get('place')} | outfit: {q.get('outfit')}")
    used = "\n".join(made) or "(none yet: this is her first post)"
    task = (
        "a 5-second vertical Reel that looks filmed on a phone by a friend: one still first frame where she faces the camera "
        # regola di Andrea del 15/12/2026: «her body must be visible in every reels»
        "and her WHOLE FIGURE is visible, head to feet or at least to the knees, never a close selfie, "
        "and one small movement: "
        # prova del 14/12/2026: il sorriso largo cambia il volto e il controllo scarta il video
        # dal 14/12/2026 anche in costume: niente mani sulle spalline
        "she gently touches her hair or her earring, keeping a calm, soft closed-lip expression with her eyes open. "
        "She never turns her head away, "
        "never looks sideways, no walking, no wind. The camera stays still: no zoom, no pan."
        if fmt == "reel" else
        f"a photo carousel of {CAROUSEL_SLIDES} pictures from the same moment: same place, same outfit, "
        "same light, different framings (a close phone selfie with her face large, a full length taken by a friend, "
        "a three-quarter, a candid laugh)."
    )
    prompt = (
        f"You plan Instagram posts for {p['name']}, an AI-generated lifestyle creator (the account is labelled as AI).\n"
        f"Who she is: {p['age']}, lives in {p['city']}. {p['personality']}.\n"
        f"Her look (fixed, never change it): {p['look']}.\n"
        f"Her style: {p['style']}.\n"
        f"Places she uses (pick one, or a very similar place of the same kind; famous monuments only as: "
        f"{', '.join(p['landmarks_ok'])}):\n- " + "\n- ".join(p["places"]) + "\n"
        f"Her wardrobe (pick one or a close variation):\n- " + "\n- ".join(p["wardrobe"]) + "\n"
        f"Hard rules for the picture: {'; '.join(p['rules'])}.\n\n"
        f"Recent posts: use a different place AND a different outfit from the last three, and a new idea; "
        "rotate the three kinds of outfit (swimwear, sportswear, lifestyle) so the next post is a different kind "
        f"from the last one, and pick a place that fits that kind:\n{used}\n\n"
        f"Plan {task}\n\n"
        "Fields:\n"
        "- topic: 4 to 8 words that name this post (for the history).\n"
        "- scene: one paragraph for the image model describing the first picture: place, her pose (standing or "
        "walking only: never sitting, never crossed legs), outfit, "
        "light (prefer hard direct sun with crisp shadows; indoors, the real lamps of the place), a phone held by her or by a friend, "
        "a spontaneous expression (amused, mid-sentence, laughing, squinting), and the framing: either a close selfie, head and "
        "shoulders with her face as the subject (carousels only, never a Reel), or her whole figure or at least to the knees. Do not describe her face or body beyond the outfit: the reference "
        "photos fix them.\n"
        "- motion: for a Reel, one or two sentences on the single movement and the quiet city sound; "
        "say 'static camera, no zoom, no speech, no music, no text'. For a carousel, an empty string.\n"
        f"- framings: for a carousel, exactly {CAROUSEL_SLIDES} short framing notes in order; for a Reel, an empty list.\n"
        "- caption: English, first person, in her voice, one to three short lines, a small funny or tender "
        "observation about the moment. No questions to the audience, no 'comment below', no emojis spam "
        "(at most one), never mention being AI or a model.\n"
        "- caption, hashtags and alt_texts never mention the light, the weather or the time of day (the picture "
        "may come out different from the plan).\n"
        "- hashtags: 3 to 5, lower case, relevant (the place, travel, the style), without '#'.\n"
        "- alt_texts: one plain description per picture (one for a Reel)."
    )
    return _claude([{"type": "text", "text": prompt}], PLAN_SCHEMA, "high")


def _image_prompt(scene: str) -> str:
    p = _persona()
    return (
        "An ordinary phone photo, one unposed moment, not a catalogue and not a photo shoot. The woman is exactly the same person as in the reference images: "
        f"her face is identical to the first reference image (same eye shape, nose, lips, jawline, same age, about {p['age']}, "
        f"same natural green eyes, minimal natural make-up) and she has {p['hair']}; her body is identical "
        f"to the second reference image ({p['body']}). "
        # dal 14/12/2026 la figura di riferimento è in bikini: il vestito si prende solo dalla scena
        "Take only her body from the second reference image, never her clothes: she wears only the outfit described here. "
        "Take only her identity from the first reference image: not its redness, its worried expression, its wet hair or its beach. "
        "Real unretouched skin: visible pores, a few freckles and tiny marks, an even light tan, small natural highlights. "
        "Phone picture quality: deep focus, mild sensor noise, slightly careless crop; no beauty filter, no studio light, no background blur. "
        f"{scene} Opaque fabric, realistic hands with five fingers, both feet natural. "
        "No other identifiable people, no text, no logos, no watermark."
    )


def check_image(path: Path, plan_: dict) -> dict:
    """Tre passaggi di anatomia (regola di Andrea del 21/11/2026) in una sola chiamata: intera,
    metà alta e metà bassa a piena risoluzione, più il volto di riferimento per l'identità."""
    im = Image.open(path).convert("RGB")
    w, h = im.size
    content = [
        {"type": "text", "text": "Reference face of the persona:"}, _b64(Image.open(REF[0]), 800),
        {"type": "text", "text": "Generated picture, whole:"}, _b64(im),
        {"type": "text", "text": "Top half at full resolution:"}, _b64(im.crop((0, 0, w, h // 2 + 40)), 1600),
        {"type": "text", "text": "Bottom half at full resolution:"}, _b64(im.crop((0, h // 2 - 40, w, h)), 1600),
        {"type": "text", "text": (
            f"Planned scene: {plan_['scene']}\n\n"
            "You are a strict photo editor checking an AI-generated picture before it goes on Instagram. "
            "In 'counts' write: number of people in focus, arms, legs, fingers on each visible hand, toes if feet are bare. "
            "List every problem in 'problems'. Set ok=false if ANY of these is true: more or fewer than one main person; "
            "a limb missing, extra or merged; a hand with wrong fingers; deformed feet or shoes; the face clearly not the "
            "same woman as the reference (very long black hair, in a high ponytail or loose; green eyes); see-through or sheer fabric, visible "
            "underwear, nudity; the face not clearly the same woman as the reference (same age about 27, same eye shape, "
            "nose, lips and jaw: if unsure, ok=false); framing centred on chest or bottom; visible underarm hair; readable text or a brand logo; "
            "a famous monument that is clearly wrong or distorted; melted or warped objects; a second copy of her; "
            "plastic-looking or airbrushed skin; strong red patches on cheeks or nose; prim, frumpy or covered-up styling (long loose coats, turtlenecks, baggy clothes) instead of a glamorous fitted look; "
            # regola obbligatoria di Andrea del 14/12/2026: spalle, scollatura e gambe sempre visibili
            "her shoulders covered, a closed neckline that shows no cleavage, or her legs covered above mid-thigh (trousers, leggings, long skirt; legs simply outside a close selfie are fine); "
            "a visible nipple outline through the fabric; swimwear or a sports bra without smooth padded cups; "
            "swimwear away from the water or sportswear away from a sport place; a picture taken from behind or from a low angle. "
            "Lined opaque swimwear by the water and sports bras at sport places are allowed and are not underwear. "
            "Pores, freckles, fine lines, hard sun shadows, sun highlights, water drops, a tilted horizon and phone-camera noise are wanted, not problems. "
            "Small harmless imperfections in the far background are fine. "
            "In 'alt' write one plain sentence describing what this picture really shows (for blind users; no 'image of')."
        )},
    ]
    return _claude(content, CHECK_SCHEMA, "medium")


MIN_DIFF = 8.0  # prova del 14/12/2026: due slide quasi uguali davano 2,1, quelle diverse da 13,8 in su


def _diff(a: Path, b: Path) -> float:
    """Quanto due foto sono diverse: media della differenza in grigio a 48x60 (0 = identiche)."""
    import numpy as np

    x = [np.asarray(Image.open(p).convert("L").resize((48, 60)), dtype=float) for p in (a, b)]
    return float(np.abs(x[0] - x[1]).mean())


def make_photo(scene: str, aspect: str, out: Path, plan_: dict, extra_refs: list[Path] | None = None,
               log: list | None = None, avoid: list[Path] | None = None) -> Path:
    for attempt in range(1, MAX_TRIES + 1):
        target = out.with_name(f"{out.stem}_try{attempt}{out.suffix}")
        try:
            fal.seedream_edit(_image_prompt(scene), REF + (extra_refs or []), aspect, target,
                          f"foto {out.name} tentativo {attempt}")
        except fal.BudgetExceeded:
            raise
        except ValueError as e:  # rifiuto del filtro o nessuna immagine: conta come tentativo
            (log if log is not None else []).append({"file": target.name, "error": str(e)[:300]})
            print(f"::warning::{e}")
            continue
        same = [round(_diff(target, a), 1) for a in (avoid or [])]
        if same and min(same) < MIN_DIFF:
            (log if log is not None else []).append({"file": target.name, "ok": False, "problems": [f"quasi uguale a una slide precedente (differenza {min(same)})"]})
            print(f"Controllo {target.name}: NO | quasi uguale a una slide precedente (differenza {min(same)})")
            target.unlink(missing_ok=True)
            continue
        verdict = check_image(target, {**plan_, "scene": scene})  # ogni slide con la sua inquadratura
        (log if log is not None else []).append({"file": target.name, **verdict})
        print(f"Controllo {target.name}: {'OK' if verdict['ok'] else 'NO'} | {verdict['counts']} | {verdict['problems']}")
        if verdict["ok"]:
            target.rename(out)
            ALTS[out.name] = verdict.get("alt", "")
            return out
        target.unlink(missing_ok=True)
    raise RuntimeError(f"{out.name}: nessuna foto passa il controllo dopo {MAX_TRIES} tentativi")


def _frames(video: Path, times: list[float]) -> list[Image.Image]:
    import imageio_ffmpeg

    ff = imageio_ffmpeg.get_ffmpeg_exe()
    out = []
    for t in times:
        raw = subprocess.run([ff, "-v", "error", "-ss", str(t), "-i", str(video), "-frames:v", "1", "-f", "image2pipe",
                              "-vcodec", "mjpeg", "-"], capture_output=True, check=True).stdout
        out.append(Image.open(io.BytesIO(raw)))
    return out


def check_video(video: Path, first: Path) -> dict:
    """Cinque fotogrammi interi più il ritaglio alto (volto) a piena risoluzione, confrontati con il
    volto di riferimento: la prova del 14/12/2026 è passata con il volto cambiato a fine clip."""
    times = [0.3, 1.3, 2.5, 3.7, 4.8]
    frames = _frames(video, times)
    content = [{"type": "text", "text": "Reference face of the persona:"}, _b64(Image.open(REF[0]), 800),
               {"type": "text", "text": "Approved first frame:"}, _b64(Image.open(first), 1000)]
    for t, f in zip(times, frames):
        w, h = f.size
        content += [{"type": "text", "text": f"Clip at {t} s, whole frame:"}, _b64(f, 900),
                    {"type": "text", "text": f"Clip at {t} s, top part at full resolution (face):"}, _b64(f.crop((0, 0, w, int(h * 0.45))), 1200)]
    content.append({"type": "text", "text": (
        "Check this AI clip before Instagram. First compare the face in EVERY frame with the reference face: same woman, "
        "same age (about 27), same eye shape, nose, lips and jaw, same green eyes, same very long black hair. If in any frame she looks older, "
        "thinner-faced, or like a different woman, ok=false; if you are unsure, ok=false. In 'counts' write, for each time, "
        "'same face yes/no' plus people, arms and legs. Also ok=false if: limbs appear, vanish or merge; hands or feet deform; "
        "her body is not visible at least to the knees in the first frames (a Reel is never only a close-up); clothes become see-through or a nipple outline shows through the fabric; a second person appears in focus; her figure gets cut at the waist; heavy warping. "
        "In 'alt' write one plain sentence describing the clip."
    )})
    return _claude(content, CHECK_SCHEMA, "high")


def create(fmt: str = "auto", dry: bool = False) -> None:
    """dry=True (prova a vuoto): il post si prepara ma resta nella sua cartella, non va in coda di pubblicazione."""
    if PENDING.exists() and not dry:
        print("C'è già un post di Mila in attesa di pubblicazione: non ne creo un altro.")
        return
    if fmt == "auto":
        fmt = "carousel" if datetime.now(timezone.utc).weekday() == 2 else "reel"
    need = estimate(fmt)
    if fal.spent() + need > fal.MONTHLY_CAP:
        print(f"::warning::Spesa fal del mese {fal.spent():.2f} $: un {fmt} (circa {need:.2f} $) supererebbe il tetto "
              f"di {fal.MONTHLY_CAP:.2f} $. Post saltato.")
        return
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M")
    out_dir = MINA / "posts" / stamp
    out_dir.mkdir(parents=True, exist_ok=True)
    p = plan(fmt)
    (out_dir / "plan.json").write_text(json.dumps(p, ensure_ascii=False, indent=2))
    checks: list = []
    try:
        if fmt == "reel":
            first = make_photo(p["scene"], REEL_ASPECT, out_dir / "cover.jpg", p, log=checks)
            video = out_dir / "reel.mp4"
            for attempt in (1, 2):
                # prova del 14/12/2026: appena gira la testa (profilo) il modello cambia volto e capelli;
                # con lo sguardo sempre in camera il volto resta identico in tutti i fotogrammi
                motion = (f"{p['motion']} She keeps facing the camera the whole time with her head almost still. Her hair "
                          "keeps exactly the same shape and length. She remains exactly the same woman from the first to the "
                          "last frame: same face, same age. Static camera, no zoom, no pan, no speech, no music, no text.")
                fal.video(motion, first, REEL_SECONDS, video, f"video {stamp} tentativo {attempt}")
                v = check_video(video, first)
                checks.append({"file": f"reel.mp4 tentativo {attempt}", **v})
                print(f"Controllo video: {'OK' if v['ok'] else 'NO'} | {v['problems']}")
                if v["ok"]:
                    break
                video.rename(out_dir / f"scartato_video{attempt}.mp4")  # resta per la revisione
            else:
                raise RuntimeError("Il video non passa il controllo dopo 2 tentativi")
            images = [first]
        else:
            images = []
            for i, framing in enumerate(p["framings"][:CAROUSEL_SLIDES]):
                scene = p["scene"] if i == 0 else (
                    f"{p['scene']} THIS picture is a different shot of the same moment: {framing}. Use the third reference "
                    "image only for her outfit and the place; the camera position, distance and her pose must be clearly "
                    "different from it.")
                extra = [images[0]] if images else None
                images.append(make_photo(scene, CAROUSEL_ASPECT, out_dir / f"slide{i + 1}.jpg", p, extra, checks, avoid=images))
    finally:
        (out_dir / "checks.json").write_text(json.dumps(checks, ensure_ascii=False, indent=2))
    tags = " ".join("#" + t.lstrip("#").replace(" ", "") for t in p["hashtags"][: config.MAX_HASHTAGS])
    pending = {
        "series": "mina",
        "date": stamp,
        "format": fmt,
        "topic": p["topic"],
        "caption": f"{p['caption'].strip()}\n\n{tags}",
        "images": [img.relative_to(ROOT).as_posix() for img in images],
        "video": (out_dir / "reel.mp4").relative_to(ROOT).as_posix() if fmt == "reel" else None,
        "alt_texts": [ALTS.get(Path(img).name) or a for img, a in zip(images, p["alt_texts"] + [""] * len(images))],
        "ai": True,
        "cost_month_so_far": round(fal.spent(), 2),
    }
    (out_dir / "pending.json" if dry else PENDING).write_text(json.dumps(pending, ensure_ascii=False, indent=2))
    print(f"{'PROVA A VUOTO, non in coda. ' if dry else ''}Post di Mila pronto ({fmt}): {pending['images']} | spesa fal del mese {fal.spent():.2f} $")


def _check_public(url: str, tries: int = 6, wait: int = 10) -> None:
    """Come bot.main._check_public, senza importare bot.main (che carica i moduli pesanti dei fatti)."""
    import time

    import requests

    status = None
    for i in range(tries):
        try:
            status = requests.head(url, timeout=30, allow_redirects=True).status_code
            if status == 200:
                return
        except requests.RequestException as e:
            status = str(e)
        time.sleep(wait)
    raise RuntimeError(f"File non raggiungibile ({status}): {url}. Non lo mando a Instagram.")


def publish() -> None:
    import os

    from bot.publish import publish_carousel, publish_reel

    if not PENDING.exists():
        print("Nessun post di Mila in attesa")
        return
    pend = json.loads(PENDING.read_text())
    base = os.environ["MEDIA_BASE_URL"].rstrip("/")
    if pend["format"] == "reel":
        url = f"{base}/{pend['video']}"
        _check_public(url)
        media_id, _ = publish_reel(url, pend["caption"], False, True, f"{base}/{pend['images'][0]}", [])
    else:
        media_id = publish_carousel([f"{base}/{p}" for p in pend["images"]], pend["caption"], True,
                                    alt_texts=pend.get("alt_texts"), strict_ai=True)
    history = _history()
    history.append({
        "date": pend["date"], "series": "mina", "topic": pend["topic"], "format": pend["format"], "trial": False,
        "music": None, "category": "mina", "hook": pend["caption"].split("\n")[0][:120], "slides": [],
        "variant": None, "tags": [], "design": "mina", "media_id": media_id,
    })
    HISTORY.write_text(json.dumps(history, ensure_ascii=False, indent=2))
    PENDING.unlink()
    print(f"Pubblicato post di Mila ({pend['format']}): media_id={media_id}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["create", "publish", "spend"])
    ap.add_argument("--format", choices=["reel", "carousel", "auto"], default="auto")
    ap.add_argument("--dry", action="store_true", help="prova a vuoto: non mette il post in coda")
    a = ap.parse_args()
    if a.command == "create":
        create(a.format, a.dry)
    elif a.command == "publish":
        publish()
    else:
        print(f"Spesa fal {datetime.now(timezone.utc):%Y-%m}: {fal.spent():.2f} $ su {fal.MONTHLY_CAP:.2f} $")


if __name__ == "__main__":
    main()
