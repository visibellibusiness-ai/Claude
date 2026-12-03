"""Reel "risposta lampo" (formato scelto da Andrea il 26/11/2026, grafica rifatta il 2/12/2026).

Foto a tutto schermo con i testi in Instrument Serif, colonna a sinistra, e un movimento solo:
1. copertina (fotogramma 0): la domanda grande in basso a sinistra, sotto "You didn't know";
2. la macchina spinge piano sulla foto (1 > 1,25) e la risposta sale riga per riga da dietro una maschera;
3. la risposta esce verso l'alto e al suo posto sale il dettaglio;
4. la macchina torna indietro e la domanda rientra: l'ultimo fotogramma è uguale al primo (anello).

Scelte approvate da Andrea il 2/12/2026 (copertine B e C, risposta Proposta 1, dettaglio Dettaglio 1,
testi lunghi, Movimento 1, domanda al massimo su 2 righe):
- B: foto scura con velo nero uniforme al 50% e testo crema; C: foto chiara senza velo e testo nero;
  il bot sceglie lo stile che dà il contrasto migliore sulla foto vera (mai sfumature);
- domanda a 110 px, al massimo 2 righe; risposta e dettaglio a 84 px in colonna larga al massimo 570 px,
  fino a 4 righe con l'inchiostro che parte da y 850, a 5 righe ancorate in modo che finiscano a y 1232;
  oltre 5 righe il testo non entra: il bot lo riscrive più corto, mai sotto gli 80 px;
- tutto il testo sta sopra y 1250 (zona sicura dei Reel), margine sinistro 184 px, righe bilanciate.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from bot import config
from bot.music_flash import make_flash_track

W, H, FPS = 1080, 1920, 30
FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
FONT_R = str(FONTS / "InstrumentSerif-Regular.ttf")
FONT_I = str(FONTS / "InstrumentSerif-Italic.ttf")

# Stile B: foto scura, velo nero uniforme e testo crema. Stile C: foto chiara, nessun velo, testo nero.
STYLES = {
    "B": {"text": (243, 236, 226), "veil": 0.5},
    "C": {"text": (11, 11, 12), "veil": 0.0},
}
MIN_CONTRAST = 4.5

Q_SIZE, Q_LH, Q_LEFT, Q_BOTTOM, Q_MAXW, Q_MAXLINES = 110, 138, 187, 1168, 713, 2   # bordo basso del blocco della domanda
TAG_TEXT, TAG_SIZE, TAG_LH, TAG_LEFT, TAG_TOP = "You didn’t know", 44, 57, 183, 1200
A_SIZE, A_LH, A_LEFT, A_MAXW, A_MAXLINES = 84, 101, 184, 570, 5
A_TOP4, D_TOP4 = 832, 834      # primo riquadro di riga con 4 righe: l'inchiostro parte da y 850
A_BOTTOM4 = 832 + 4 * A_LH     # con 5 righe si sale e il fondo resta qui

READ_WPS = 3.0                 # parole al secondo
REST_ZOOM, DRIFT = 1.25, 0.035
CAM = 0.8                      # secondi del movimento di macchina


# ---------------------------------------------------------------- curve

def _clamp(p):
    return min(1.0, max(0.0, p))


def _ec(p):
    return 1 - (1 - _clamp(p)) ** 3          # entrata: parte veloce, atterra morbida


def _ei(p):
    return _clamp(p) ** 3                    # uscita: parte ferma, scappa


def _eio(p):
    p = _clamp(p)
    return 4 * p ** 3 if p < .5 else 1 - (-2 * p + 2) ** 3 / 2


# ---------------------------------------------------------------- testi

def balance(text: str, font: ImageFont.FreeTypeFont, maxw: int, max_lines: int = 12) -> list[str] | None:
    """Righe bilanciate: il minor numero di righe che sta nella larghezza, poi le più simili possibile.
    Si spezza dopo uno spazio o dopo un trattino. None se non entra in max_lines righe."""
    units = []
    for word in text.split(" "):
        parts = word.split("-")
        for i, p in enumerate(parts):
            last = i == len(parts) - 1
            units.append((p + ("" if last else "-"), last))
    n = len(units)
    cache = {}

    def seg(i, j):
        s = ""
        for k in range(i, j):
            s += units[k][0] + (" " if units[k][1] and k < j - 1 else "")
        return s

    def width(s):
        if s not in cache:
            cache[s] = font.getlength(s)
        return cache[s]

    best = {}
    inf = float("inf")

    def solve(i, rows):
        if i == n:
            return 0, []
        if rows == 0:
            return inf, None
        key = (i, rows)
        if key in best:
            return best[key]
        res = (inf, None)
        for j in range(i + 1, n + 1):
            s = seg(i, j)
            w = width(s)
            if w > maxw:
                break
            c, rest = solve(j, rows - 1)
            if rest is None:
                continue
            cost = c + (maxw - w) ** 2
            if cost < res[0]:
                res = (cost, [s] + rest)
        best[key] = res
        return res

    for rows in range(1, max_lines + 1):
        _, lines = solve(0, rows)
        if lines:
            return lines
    return None


def _layers(lines, path, size, lh, left, top, color):
    """Un'immagine RGBA per riga e la sua posizione sul fotogramma. La linea di base cade dove la mette
    il browser: a metà dell'interlinea, come nei fotogrammi approvati."""
    f = ImageFont.truetype(path, size)
    asc, desc = f.getmetrics()
    pad = 20
    out = []
    for i, ln in enumerate(lines):
        row_top = top + i * lh
        base = row_top + (lh - (asc + desc)) / 2 + asc
        im = Image.new("RGBA", (int(f.getlength(ln)) + 2 * pad, asc + desc + 2 * pad), color + (0,))
        ImageDraw.Draw(im).text((pad, pad + asc), ln, font=f, fill=color + (255,), anchor="ls")
        out.append({"im": im, "x": left - pad, "y": base - asc - pad, "band": (row_top, row_top + lh),
                    "w": int(f.getlength(ln))})
    return out


def _put(frame, im, x, y, clip):
    t, b = clip
    x, y = int(round(x)), int(round(y))
    cy0, cy1 = max(y, t), min(y + im.height, b)
    if cy1 <= cy0:
        return
    frame.alpha_composite(im.crop((0, cy0 - y, im.width, cy1 - y)), (x, cy0))


class TextTooLong(ValueError):
    """Un testo non entra nel disegno: `key` dice quale (question, answer, detail)."""

    def __init__(self, key, msg):
        super().__init__(msg)
        self.key = key


def plan_texts(texts: dict) -> dict:
    """Righe e posizioni di domanda, risposta e dettaglio. TextTooLong se un testo non entra
    (domanda oltre 2 righe, risposta o dettaglio oltre 5 righe): il chiamante lo riscrive più corto."""
    fq = ImageFont.truetype(FONT_R, Q_SIZE)
    fa = ImageFont.truetype(FONT_R, A_SIZE)
    q = balance(texts["question"], fq, Q_MAXW, Q_MAXLINES)
    if not q:
        raise TextTooLong("question", f"domanda oltre {Q_MAXLINES} righe: {texts['question']!r}")
    plan = {"Q": {"lines": q, "top": Q_BOTTOM - len(q) * Q_LH}}
    for key, top4 in (("answer", A_TOP4), ("detail", D_TOP4)):
        lines = balance(texts[key], fa, A_MAXW, A_MAXLINES)
        if not lines:
            raise TextTooLong(key, f"{key} oltre {A_MAXLINES} righe: {texts[key]!r}")
        plan[key] = {"lines": lines, "top": top4 + (4 - len(lines)) * A_LH if len(lines) > 4 else top4}
    return plan


def _zone_boxes(plan):
    """Rettangoli (x0, y0, x1, y1) occupati dal testo: domanda con la firma, risposta, dettaglio."""
    fq = ImageFont.truetype(FONT_R, Q_SIZE)
    fa = ImageFont.truetype(FONT_R, A_SIZE)
    ft = ImageFont.truetype(FONT_I, TAG_SIZE)
    qw = max(int(fq.getlength(s)) for s in plan["Q"]["lines"])
    tw = int(ft.getlength(TAG_TEXT))
    boxes = {"Q": (Q_LEFT, plan["Q"]["top"], Q_LEFT + qw, TAG_TOP + TAG_LH)}
    boxes["Q"] = (min(Q_LEFT, TAG_LEFT), plan["Q"]["top"], max(Q_LEFT + qw, TAG_LEFT + tw), TAG_TOP + TAG_LH)
    for key in ("answer", "detail"):
        p = plan[key]
        w = max(int(fa.getlength(s)) for s in p["lines"])
        boxes[key] = (A_LEFT, p["top"], A_LEFT + w, p["top"] + len(p["lines"]) * A_LH)
    return boxes


# ---------------------------------------------------------------- foto

class Photo:
    """La foto del soggetto messa a tutto schermo. La stessa funzione serve al disegno dei fotogrammi
    e alla scelta dell'inquadratura: bx sposta il taglio sulla foto, fx l'inquadratura mentre la macchina spinge."""

    def __init__(self, path: str):
        self.src = Image.open(path).convert("RGB")
        sw, sh = self.src.size
        self.scale = max(W / sw, H / sh)
        self.rw, self.rh = sw * self.scale, sh * self.scale

    def box(self, bx, fx, s):
        w, h = W / s, H / s
        x0, y0 = fx * (W - w), H - h
        ox, oy = bx * (self.rw - W), 0.5 * (self.rh - H)
        return ((ox + x0) / self.scale, (oy + y0) / self.scale, (ox + x0 + w) / self.scale, (oy + y0 + h) / self.scale)

    def view(self, bx, fx, s, size=(W, H), src=None):
        src = src or self.src
        kx, ky = src.width / self.src.width, src.height / self.src.height
        x0, y0, x1, y1 = self.box(bx, fx, s)
        b = (max(0.0, x0 * kx), max(0.0, y0 * ky), min(float(src.width), x1 * kx), min(float(src.height), y1 * ky))
        return src.resize(size, Image.BICUBIC, box=b)


def _lum(arr):
    c = arr / 255.0
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]


def _zone(arr, box, q=4):
    x0, y0, x1, y1 = (int(v / q) for v in box)
    return arr[max(0, y0):y1 + 1, max(0, x0):x1 + 1]


def _energy(img_small, box):
    """Quanto dettaglio c'è sotto il testo: gradiente medio della luminanza (0 = zona calma)."""
    lum = np.asarray(img_small.convert("L"), dtype=float)
    z = _zone(lum, box)
    return float(np.abs(np.diff(z, axis=1)).mean() + np.abs(np.diff(z, axis=0)).mean())


def choose_view(photo: Photo, boxes: dict) -> dict:
    """Taglio e inquadratura che mettono i testi sulle zone più calme, poi lo stile (B o C) col contrasto migliore.
    Misura sulla foto vera a un quarto di risoluzione."""
    q = 4
    small = photo.src.copy()
    small.thumbnail((900, 900))
    s_end = REST_ZOOM + DRIFT
    # Dettaglio totale della foto alla scala del Reel: serve a non tagliare fuori il soggetto
    # (dove c'è dettaglio c'è il soggetto) mentre si cerca la zona più calma per il testo.
    full = small.resize((max(1, round(photo.rw / q)), max(1, round(photo.rh / q))), Image.BILINEAR)
    lum = np.asarray(full.convert("L"), dtype=float)
    grad = np.zeros_like(lum)
    grad[:, :-1] += np.abs(np.diff(lum, axis=1))
    grad[:-1, :] += np.abs(np.diff(lum, axis=0))
    total = grad.sum() or 1.0
    oy = int(round(0.5 * (photo.rh - H) / q))
    best = None
    for bx in (0.0, 0.25, 0.5, 0.75, 1.0):
        ox = int(round(bx * (photo.rw - W) / q))
        g = grad[oy:oy + H // q, ox:ox + W // q]                     # ciò che resta in inquadratura a scala 1
        kept1 = g.sum() / total
        for fx in (0.0, 0.25, 0.5, 0.75, 1.0):
            w2, h2 = W / s_end / q, H / s_end / q
            x2 = fx * (W // q - w2)
            kept2 = g[int(g.shape[0] - h2):, int(x2):int(x2 + w2)].sum() / total
            v1 = photo.view(bx, fx, 1.0, (W // q, H // q), small)
            v2 = photo.view(bx, fx, s_end, (W // q, H // q), small)
            calm = _energy(v1, boxes["Q"]) + max(_energy(v2, boxes["answer"]), _energy(v2, boxes["detail"]))
            score = calm + 60 * (1 - kept1) + 60 * (1 - kept2)
            if best is None or score < best[0]:
                best = (score, bx, fx, kept1, kept2)
    _, bx, fx, kept1, kept2 = best
    v1 = photo.view(bx, fx, 1.0, (W // q, H // q), small)
    v2 = photo.view(bx, fx, s_end, (W // q, H // q), small)
    result = {}
    for name, st in STYLES.items():
        veils = [st["veil"]] if name == "C" else [0.5, 0.6]
        for veil in veils:
            lt = _lum(np.array([[st["text"]]], dtype=float))[0, 0]
            vals = []
            for img, keys in ((v1, ("Q",)), (v2, ("answer", "detail"))):
                arr = np.asarray(img, dtype=float) * (1 - veil)
                lb = _lum(arr)
                for k in keys:
                    z = _zone(lb, boxes[k])
                    ratio = (np.maximum(lt, z) + 0.05) / (np.minimum(lt, z) + 0.05)
                    vals.append(float(np.percentile(ratio, 10)))
            result[(name, veil)] = min(vals)
    # velo più leggero possibile: prima C (nessun velo) o B al 50%, il più leggibile dei due; solo se nessuno
    # arriva a 4,5:1 si scurisce al 60%, e se nemmeno così si prende il migliore
    first = {k: v for k, v in result.items() if k != ("B", 0.6) and v >= MIN_CONTRAST}
    if first:
        pick = max(first, key=lambda k: first[k])
    elif result[("B", 0.6)] >= MIN_CONTRAST:
        pick = ("B", 0.6)
    else:
        pick = max(result, key=lambda k: result[k])
    return {"bx": bx, "fx": fx, "style": pick[0], "veil": pick[1], "contrast": result[pick],
            "contrasts": {f"{k[0]}@{k[1]}": round(v, 2) for k, v in result.items()}, "detail": best[0],
            "kept": (round(kept1, 2), round(kept2, 2))}


def _photo(post: dict) -> tuple[str, bool]:
    """La foto del soggetto, in quest'ordine: (1) la copertina se è una foto vera, perché è la foto scelta
    per l'argomento del post; (2) la prima foto vera delle schede; (3) la copertina generata, con l'etichetta AI.
    Prima prendeva la prima scheda vera, e nel post del piede usciva uno stetoscopio (2/12/2026)."""
    cover = post.get("cover_image")
    cover_ok = bool(cover) and Path(cover).exists()
    cover_ai = bool(post.get("cover_generated") or post.get("cover_ai_generated"))
    if cover_ok and not cover_ai:
        return cover, False
    for s in post.get("slides", []):
        if s.get("image") and not s.get("generated") and Path(s["image"]).exists():
            return s["image"], False
    if cover_ok:
        return cover, cover_ai
    raise ValueError("nessuna foto disponibile per il formato risposta lampo")


# ---------------------------------------------------------------- testi troppo lunghi

def _rewrite(text: str, max_chars: int, kind: str) -> str:
    """Riscrive un testo più corto con Claude: stessi fatti e stesse cautele, niente di nuovo."""
    import anthropic

    client = anthropic.Anthropic()
    msg = client.messages.create(
        model=config.MODEL,
        max_tokens=4000,  # il modello può aprire con un blocco di ragionamento: serve spazio anche per il testo
        messages=[{"role": "user", "content": (
            f"Shorten this {kind} for a video overlay to at most {max_chars} characters (spaces included). "
            "Keep exactly the same facts and the same hedges ('can', 'may'); add nothing new; plain words; "
            "keep the final punctuation. Reply with the new text only, no quotes.\n\n" + text)}],
    )
    # il primo blocco può essere di ragionamento (ThinkingBlock, senza .text): si prende il primo blocco di testo
    return next(b.text for b in msg.content if b.type == "text").strip().strip('"')


def fit_texts(post: dict) -> dict:
    """Controlla che i tre testi entrino nel disegno; se no li riscrive più corti (al massimo 3 giri)."""
    texts = dict(post["flash"])
    limits = {"question": (34, "question"), "answer": (80, "answer"), "detail": (80, "detail")}
    for attempt in range(3):
        try:
            plan_texts(texts)
            if texts != post["flash"]:
                post["flash_rewritten"] = {"before": dict(post["flash"]), "after": texts}
                post["flash"] = texts
            return texts
        except TextTooLong as e:
            if attempt == 2:
                raise
            key = e.key
            mx, kind = limits[key]
            new = _rewrite(texts[key], mx - 6 * attempt, kind)
            print(f"::notice::Testo '{key}' riscritto più corto per il Reel: {texts[key]!r} > {new!r}")
            texts[key] = new
    return texts


# ---------------------------------------------------------------- Reel

def render_flash(post: dict, out_dir: Path, theme_index: int) -> Path:
    raw = post.get("flash") or {}
    if not all(raw.get(k) for k in ("question", "answer", "detail")):
        raise ValueError("testi della risposta lampo mancanti (question, answer, detail)")
    texts = fit_texts(post)
    plan = plan_texts(texts)
    photo_path, photo_ai = _photo(post)
    post["ai_generated"] = photo_ai  # nel Reel c'è solo questa foto: l'etichetta AI segue lei
    photo = Photo(photo_path)
    boxes = _zone_boxes(plan)
    ch = choose_view(photo, boxes)
    st = STYLES[ch["style"]]
    color, veil = st["text"], ch["veil"]
    bx, fx = ch["bx"], ch["fx"]

    el = {
        "Q": _layers(plan["Q"]["lines"], FONT_R, Q_SIZE, Q_LH, Q_LEFT, plan["Q"]["top"], color),
        "TAG": _layers([TAG_TEXT], FONT_I, TAG_SIZE, TAG_LH, TAG_LEFT, TAG_TOP, color),
        "A": _layers(plan["answer"]["lines"], FONT_R, A_SIZE, A_LH, A_LEFT, plan["answer"]["top"], color),
        "D": _layers(plan["detail"]["lines"], FONT_R, A_SIZE, A_LH, A_LEFT, plan["detail"]["top"], color),
    }

    def read(n):
        return 0.6 + n / READ_WPS

    wc = {k: len(texts[k].split()) for k in ("question", "answer", "detail")}
    t_q = 0.4 + wc["question"] / READ_WPS       # fine della lettura della domanda
    ta = t_q + 0.25
    ta_end = ta + read(wc["answer"])
    td = ta_end + 0.32
    td_end = td + read(wc["detail"])
    tb = td_end + 0.32                          # inizio del ritorno
    total = tb + 1.8
    frames = round(total * FPS)
    back_in = tb + 0.25

    def zoom(t):
        back = _eio((t - tb) / CAM)
        p = _eio((t - t_q) / CAM)
        drift = DRIFT * _clamp((t - ta) / (td_end - ta))
        return 1 + (REST_ZOOM - 1 + drift) * p * (1 - back)

    def show(frame, key, t, t_in, t_out, idx0=0):
        for i, ln in enumerate(el[key]):
            st_i = idx0 + i
            hh = ln["band"][1] - ln["band"][0]
            a = (t - t_in - 0.08 * st_i) / 0.32
            b = 0 if t_out is None else (t - t_out - 0.04 * st_i) / 0.18
            if a <= 0 or b >= 1:
                continue
            _put(frame, ln["im"], ln["x"], ln["y"] + (1 - _ec(a)) * 0.95 * hh - _ei(b) * 0.95 * hh, ln["band"])

    def draw(t):
        fr = photo.view(bx, fx, zoom(t))
        if veil:
            fr = Image.blend(fr, Image.new("RGB", (W, H), (0, 0, 0)), veil)
        fr = fr.convert("RGBA")
        for key, i0 in (("Q", 0), ("TAG", 2)):
            if t < t_q + 0.6:
                show(fr, key, t, -10, t_q, i0)
            if t >= back_in - 0.01:
                show(fr, key, t, back_in, None, i0)
        if ta - 0.01 <= t < ta_end + 0.6:
            show(fr, "A", t, ta, ta_end)
        if td - 0.01 <= t < td_end + 0.6:
            show(fr, "D", t, td, td_end)
        return fr.convert("RGB")

    print(f"Reel risposta lampo: stile {ch['style']} (contrasto {ch['contrast']:.1f}:1, velo {veil}), domanda "
          f"{len(plan['Q']['lines'])} righe, risposta {len(plan['answer']['lines'])}, dettaglio {len(plan['detail']['lines'])}, "
          f"{total:.1f} s, foto {'generata' if photo_ai else 'vera'}: {Path(photo_path).name}")

    out_dir.mkdir(parents=True, exist_ok=True)
    post["music_used"] = "flash_piano_marimba"   # musica A scelta da Andrea il 2/12/2026, accenti su risposta, dettaglio e ritorno
    audio = make_flash_track(out_dir / "music.wav", total, ta, td, tb)
    video = out_dir / "reel.mp4"
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(audio), "-c:v", "libx264", "-preset", "medium",
           "-crf", "20", "-pix_fmt", "yuv420p", "-profile:v", "high", "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
           "-shortest", "-movflags", "+faststart", str(video)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for fi in range(frames):
        frame = draw(fi / FPS)
        proc.stdin.write(frame.tobytes())
        if fi == 0:
            frame.save(out_dir / "cover.jpg", "JPEG", quality=92)  # il fotogramma 0 è la copertina
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg non è riuscito a creare il Reel risposta lampo")
    audio.unlink()
    post["reel_fx"] = {"format": "flash", "seconds": round(total, 2), "question_size": Q_SIZE, "style": ch["style"],
                       "contrast": round(ch["contrast"], 2), "lines": [len(plan["Q"]["lines"]), len(plan["answer"]["lines"]), len(plan["detail"]["lines"])]}
    return video
