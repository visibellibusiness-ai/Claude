"""Post programmati di Yara: posts/mina/scheduled/<data>.json.
check = prepara i contenitori su Instagram senza pubblicare; publish = mette il post in coda e lo pubblica."""
import json
import os
import sys

from bot import mina
from bot.publish import _create, _post, _wait_ready


def main() -> None:
    cmd, day = sys.argv[1], sys.argv[2]
    f = mina.MINA / "scheduled" / f"{day}.json"
    if not f.exists():
        print(f"Niente di programmato per {day} (già pubblicato o annullato)")
        return
    p = json.loads(f.read_text())
    if cmd == "check":
        base, uid = os.environ["MEDIA_BASE_URL"].rstrip("/"), os.environ["IG_USER_ID"]
        kids = [_post(f"{uid}/media", image_url=f"{base}/{i}", is_carousel_item="true", alt_text=a)["id"]
                for i, a in zip(p["images"], p["alt_texts"])]
        for k in kids:
            _wait_ready(k)
        c = _create(uid, True, True, media_type="CAROUSEL", children=",".join(kids), caption=p["caption"])
        _wait_ready(c["id"])
        print(f"PROVA OK: {len(kids)} foto accettate da Instagram, niente pubblicato")
        return
    if mina.PENDING.exists():
        raise SystemExit("C'è un altro post in coda: non pubblico quello programmato")
    mina.PENDING.write_text(json.dumps(p, ensure_ascii=False, indent=2))
    mina.publish()
    f.unlink()


if __name__ == "__main__":
    main()
