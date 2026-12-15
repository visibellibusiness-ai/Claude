"""Chiamate a fal.ai (FLUX 2 Pro edit per le foto, MiniMax H3 per i video) con un tetto di spesa
mensile duro: prima di ogni chiamata si somma il costo previsto alla spesa del mese e, se supera
il tetto, la chiamata non parte (regola di Andrea del 14/12/2026: «less than 10$/month»).

La spesa si registra in posts/mina/spend.json, per mese (AAAA-MM), con il costo di listino letto
il 14/12/2026 sulle pagine dei modelli di fal. Il filtro di sicurezza dei modelli resta acceso.
"""
import base64
import io
import json
import math
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SPEND = ROOT / "posts" / "mina" / "spend.json"

MONTHLY_CAP = 9.50  # dollari: margine sotto i 10 $ perché alcuni costi sono stime di listino

FLUX = "fal-ai/flux-2-pro/edit"
NANO = "google/nano-banana-3/edit"
# Prova del 14/12/2026: costo letto nella risposta 0,068 $ per un'immagine 2K; si tiene 0,08 per il controllo
NANO_EST = 0.08
# Scelta di Andrea del 15/12/2026 (foto B2): le foto di Yara si fanno con Seedream 5.5. Listino fal letto
# lo stesso giorno: 0,0525 $ per immagine 2K più 0,012 $ per ogni foto di riferimento.
SEEDREAM = "bytedance/seedream/v5.5/edit"
SEEDREAM_PRICE, SEEDREAM_REF_PRICE = 0.0525, 0.012
SEEDREAM_SIZES = {"9:16": (1440, 2560), "4:5": (1728, 2160)}  # entro i 4.624.220 pixel della fascia 2K
VIDEO = "minimax/h3/image-to-video"
FLUX_PRICE_PER_MP = 0.03
# L'API prezzi di fal dà 0,05 $ al secondo senza dire la risoluzione; la pagina del modello vista
# l'11/12/2026 dava 0,06 $ per il 768P: si tiene il valore più alto.
VIDEO_PRICE_PER_S = 0.06


class BudgetExceeded(RuntimeError):
    pass


def _month() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def spent(month: str | None = None) -> float:
    if not SPEND.exists():
        return 0.0
    return float(json.loads(SPEND.read_text()).get(month or _month(), {}).get("total", 0.0))


def _record(cost: float, what: str) -> None:
    data = json.loads(SPEND.read_text()) if SPEND.exists() else {}
    m = data.setdefault(_month(), {"total": 0.0, "calls": []})
    m["total"] = round(m["total"] + cost, 4)
    m["calls"].append({"at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"), "what": what, "cost": round(cost, 4)})
    SPEND.parent.mkdir(parents=True, exist_ok=True)
    SPEND.write_text(json.dumps(data, indent=2))


def _guard(cost: float, what: str) -> None:
    if spent() + cost > MONTHLY_CAP:
        raise BudgetExceeded(f"Tetto mensile fal raggiunto: spesi {spent():.2f} $, {what} costerebbe {cost:.2f} $ "
                             f"(tetto {MONTHLY_CAP:.2f} $). Nessuna chiamata fatta.")


def _key() -> str:
    k = os.environ.get("FAL_KEY", "").strip()
    if not k:
        raise RuntimeError("FAL_KEY mancante")
    return k


def _run(model: str, payload: dict, max_wait: int = 600) -> dict:
    h = {"Authorization": f"Key {_key()}", "Content-Type": "application/json"}
    r = requests.post(f"https://queue.fal.run/{model}", headers=h, json=payload, timeout=120)
    if r.status_code == 422:
        raise ValueError(f"Rifiutato da {model}: {r.text[:300]}")
    r.raise_for_status()
    job = r.json()
    t0 = time.time()
    while True:
        s = requests.get(job["status_url"], headers=h, timeout=60).json()
        if s.get("status") == "COMPLETED":
            break
        if time.time() - t0 > max_wait:
            raise TimeoutError(f"{model}: oltre {max_wait} s")
        time.sleep(5)
    res = requests.get(job["response_url"], headers=h, timeout=120)
    if res.status_code == 422:
        raise ValueError(f"Rifiutato da {model}: {res.text[:300]}")
    res.raise_for_status()
    return res.json()


def data_uri(path: Path, max_side: int) -> tuple[str, float]:
    """Immagine ridotta (lato lungo max_side) come data URI, più i suoi megapixel."""
    im = Image.open(path).convert("RGB")
    im.thumbnail((max_side, max_side), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=92)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode(), im.width * im.height / 1e6


def flux_edit(prompt: str, refs: list[Path], width: int, height: int, out: Path, what: str) -> Path:
    """Una foto con FLUX 2 Pro edit. Prezzo letto il 14/12/2026 sull'API prezzi di fal
    (api.fal.ai/v1/models/pricing): 0,03 $ per megapixel elaborato, ingresso più uscita;
    si arrotonda per eccesso al megapixel intero, per prudenza."""
    uris, mp = [], width * height / 1e6
    for p in refs:
        u, m = data_uri(p, 1024)
        uris.append(u)
        mp += m
    cost = FLUX_PRICE_PER_MP * math.ceil(mp)
    _guard(cost, what)
    try:
        r = _run(FLUX, {"prompt": prompt, "image_urls": uris, "num_images": 1,
                        "image_size": {"width": width, "height": height}, "enable_safety_checker": True})
    finally:
        # fal addebita anche le richieste concluse senza immagine: si registra sempre
        _record(cost, what)
    imgs = r.get("images") or []
    if not imgs:
        raise ValueError(f"Nessuna immagine da {FLUX}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(requests.get(imgs[0]["url"], timeout=120).content)
    return out


def _usage(r: dict) -> float | None:
    """Costo vero della chiamata, se fal lo scrive nella risposta (campo usage.cost)."""
    try:
        c = float((r.get("usage") or {}).get("cost"))
        return c if c > 0 else None
    except (TypeError, ValueError):
        return None


def nano_edit(prompt: str, refs: list[Path], aspect: str, out: Path, what: str) -> Path:
    """Una foto con Nano Banana 3 edit, 2K. Nella prova del 14/12/2026 tiene il volto di Mina molto
    meglio di FLUX e costa circa la metà. Si registra il costo vero letto nella risposta."""
    _guard(NANO_EST, what)
    uris = [data_uri(p, 1024)[0] for p in refs]
    real = None
    try:
        r = _run(NANO, {"prompt": prompt, "image_urls": uris, "num_images": 1, "aspect_ratio": aspect,
                        "resolution": "2K", "output_format": "jpeg"})
        real = _usage(r)
    finally:
        _record(real if real is not None else NANO_EST, what)
    imgs = r.get("images") or []
    if not imgs:
        raise ValueError(f"Nessuna immagine da {NANO}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(requests.get(imgs[0]["url"], timeout=120).content)
    return out


def seedream_cost(refs: int) -> float:
    return SEEDREAM_PRICE + SEEDREAM_REF_PRICE * refs


def seedream_edit(prompt: str, refs: list[Path], aspect: str, out: Path, what: str) -> Path:
    """Una foto con Seedream 5.5 edit, 2K, filtro di sicurezza acceso."""
    cost = seedream_cost(len(refs))
    _guard(cost, what)
    width, height = SEEDREAM_SIZES[aspect]
    uris = [data_uri(p, 1536)[0] for p in refs]
    real = None
    try:
        r = _run(SEEDREAM, {"prompt": prompt, "image_urls": uris, "num_images": 1, "output_format": "jpeg",
                            "image_size": {"width": width, "height": height}, "enable_safety_checker": True})
        real = _usage(r)
    finally:
        _record(real if real is not None else cost, what)
    imgs = r.get("images") or []
    if not imgs:
        raise ValueError(f"Nessuna immagine da {SEEDREAM}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(requests.get(imgs[0]["url"], timeout=120).content)
    return out


def video(prompt: str, image: Path, seconds: int, out: Path, what: str) -> Path:
    """Clip MiniMax H3 768P dalla foto approvata. La stessa foto è anche l'ultimo fotogramma: tiene
    fermo il volto (prova del 14/12/2026: senza, a fine clip era diventata un'altra donna)."""
    cost = VIDEO_PRICE_PER_S * seconds
    _guard(cost, what)
    uri, _ = data_uri(image, 1920)
    real = None
    try:
        r = _run(VIDEO, {"prompt": prompt, "image_url": uri, "end_image_url": uri, "duration": seconds, "resolution": "768P",
                         "enable_safety_checker": True, "prompt_expansion_mode": "fast"}, max_wait=900)
        real = _usage(r)
    finally:
        _record(real if real is not None else cost, what)
    url = (r.get("video") or {}).get("url")
    if not url:
        raise ValueError(f"Nessun video da {VIDEO}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(requests.get(url, timeout=300).content)
    return out
