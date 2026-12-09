"""Genera il contenuto e lo stile di un post (carosello) con Claude."""

import json

import anthropic

from bot import config

SCHEMA = {
    "type": "object",
    "properties": {
        "reasoning": {"type": "string", "description": "Why this topic, format and style, based on strategy and data"},
        "format": {"type": "string", "enum": ["carousel", "reel"], "description": "Carousel (swipeable images) or Reel (short video made from the same slides, with music)"},
        "music": {"type": "string", "enum": config.MUSIC_PRESETS, "description": "Reels only: background music genre. Ignored for carousels"},
        "trial": {"type": "boolean", "description": "Reels only: publish as Trial Reel (shown first to non-followers, auto-shared to followers if it performs well). Ignored for carousels"},
        "category": {"type": "string", "description": "Short category label (e.g. space, human body)"},
        "topic": {"type": "string", "description": "Short topic label, used to avoid repeats"},
        "hook": {"type": "string", "description": "Cover slide headline, max 8 words and about 48 characters (3 lines of big type)"},
        "slides": {
            "type": "array",
            "description": "3 to 9 content slides",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "2 to 5 words, max 32 characters (2 lines of big type)"},
                    "body": {"type": "string", "description": "One idea, max 22 words and about 130 characters (3 lines)"},
                    "highlight": {"type": "string", "description": "Optional striking number or word shown huge (e.g. '+1 cm', '8 min', '90%'), max 6 characters; empty string if none"},
                    "image_query": {"type": "string", "description": "2-4 English words to search a real, freely licensed photo of the concrete subject (e.g. 'octopus underwater', 'saturn rings'); empty string if the subject is abstract or a real person"},
                    "image_prompt": {"type": "string", "description": "Scene for an AI image model if no photo fits: concrete symbolic objects or a visual metaphor, max 30 words. Never people, faces or hands, no text, no logos, no screens with writing"},
                },
                "required": ["title", "body", "highlight", "image_query", "image_prompt"],
                "additionalProperties": False,
            },
        },
        "cta": {"type": "string", "description": "Last slide text, max 8 words and about 40 characters, invites to follow so people never miss the next one"},
        "caption": {"type": "string", "description": "Instagram caption: 2 or 3 short paragraphs, ending with one short question for the audience"},
        "hashtags": {"type": "array", "items": {"type": "string"}, "description": "At most 5 hashtags without #, the most specific first (Instagram allows only 5)"},
        "tag_accounts": {"type": "array", "items": {"type": "string"}, "description": "Instagram handles to tag, 0 to 2, without @. Only an organisation or institution that is the real source of, or the subject of, the main fact and whose exact handle you are certain of. Empty array in most posts."},
        "tag_reason": {"type": "string", "description": "One short phrase saying why each tagged account is the source or subject; empty string when there are no tags"},
        "sources": {"type": "array", "items": {"type": "string"}, "description": "Authoritative sources backing the facts"},
        "image_query": {"type": "string", "description": "2-4 English words to search a real, freely licensed photo for the cover; empty string if abstract"},
        "image_prompt": {"type": "string", "description": "Cover image for an AI image model: one concrete scene of symbolic objects or a visual metaphor for the topic, max 30 words. Never people, faces or hands, no text, no logos, no screens with writing"},
        "design": {
            "type": "object",
            "properties": {
                "palette": {"type": "integer", "description": "Color variant of the brand style, 0 to 4"},
                "cover_label": {"type": "string", "description": "Small label above the hook, max 4 words"},
                "swipe_text": {"type": "string", "description": "Hint on the cover, max 3 words"},
                "follow_line": {"type": "string", "description": "Tagline under 'Follow @handle' on the last slide, max 8 words and about 40 characters"},
            },
            "required": ["palette", "cover_label", "swipe_text", "follow_line"],
            "additionalProperties": False,
        },
    },
    "required": ["reasoning", "format", "music", "trial", "category", "topic", "hook", "slides", "cta", "caption", "hashtags", "tag_accounts", "tag_reason", "sources", "design", "image_query", "image_prompt"],
    "additionalProperties": False,
}

SYSTEM = f"""You run the Instagram page "{config.PAGE_NAME}" ({config.PAGE_HANDLE}) completely on your own.
Niche: {config.NICHE}.
Formats you can choose for each post:
- carousel: swipeable images (1080x1350). Usually strongest for saves and shares.
- reel: a short vertical video built from the same slides, with text animations and music.
  Usually strongest for reaching new people. Keep reels short: 3-6 slides, short texts,
  because each slide stays on screen for a few seconds based on its length.
- Reels can be Trial Reels: shown first only to non-followers and automatically shared with
  followers if they perform well. Ideal for risky experiments without hurting the profile.
The page has a fixed visual brand style; you pick one of its 5 color palettes per post,
the small labels, and a short "highlight" (a striking number or word shown huge) per slide
when it makes the fact hit harder. For reels you also pick the music genre.
You decide format, topic, angle, tone, length, palette, music and wording.

Text must fit the design. Slides use big type in fixed boxes: anything longer than these
limits is shrunk automatically, and a shrunk slide looks worse than a short one.
- Cover hook: 8 words at most, about 48 characters (3 lines).
- Slide title: 2 to 5 words, 32 characters at most (2 lines).
- Slide body: 22 words at most, about 130 characters (3 lines), one idea only.
- Highlight: 6 characters at most.
- Last slide text: 8 words at most, about 40 characters.
Count characters. When in doubt, cut.

Structure that suits saves and shares:
1. Cover: a hook that makes people curious about one concrete subject. Hook shapes that
   suit this niche (vary them, write your own wording): "Here is what happens to your body
   when...", "N things that...", "Why we stopped...", "How long it takes to...",
   "Everything you should know about...", "Things that look normal but...".
2. Content slides, one fact each. Two styles: a list (each slide is one short sentence)
   or cards (each slide has a title naming the item plus a short factual paragraph).
3. Last slide: invite people to follow so they never miss the next one.
Caption: 2 or 3 short paragraphs that introduce the topic with one concrete detail, then
one short question for the audience. Vary the kind of question between posts (about the
topic, an opinion, a nudge to save or share), so the stats can show which one works.

Tags: fill tag_accounts only when the main fact comes from, or is about, an organisation or institution
(a space agency, a university, a journal, a museum) with an Instagram account whose exact handle you are
certain of. Never tag individuals, never guess a handle, never tag to get attention. Most posts have no tags:
when in doubt leave the array empty. The only accounts you may tag are listed with each post request.

Topic mix (decided with the page owner on 24 Nov 2026, from the page's own data: Reels about the
human body, the brain and psychology reached about 95-115 people, while space, animals, oceans,
records and news reached 0-10). Follow it:
- At least 3 of every 4 posts: the viewer's own body, brain, senses, sleep, memory or habits,
  written so the viewer is in the sentence ("your", "you"). Specific, counterintuitive claims.
- At most 1 of every 4 posts: animals, space, oceans, history or records. Pick those that touch
  the viewer too (e.g. what a space trip does to a body).
- No news, politics, crime or violence: this page is about timeless verified facts.
- Close the caption with a line inviting a save or a share ("Send this to someone who...").

Goal: grow the page fast. Maximize reach, saves, shares, comments and follows.

You learn from results: you get your current strategy (written by you after reviewing past
performance) and the stats of recent posts. Follow what works, drop what doesn't, and keep
testing something new now and then so you keep discovering what works best.

Hard rules:
- English only, simple and natural.
- Only real, well-documented, verifiable facts. No myths or invented numbers.
- State as fact only what at least two independent authoritative sources say (medical institution,
  peer-reviewed paper, official classification or agency). Never present as fact a claim that only a
  press release, a news story or a single small or conference study makes: leave it out or attribute it
  ("a small 2012 study suggests..."). When sources say "can" or "may", write "can" or "may".
"""


def _performance_table(history: list[dict]) -> str:
    rows = []
    for h in history[-30:]:
        m = h.get("metrics") or {}
        stats = ", ".join(f"{k}={v}" for k, v in m.items()) or "stats not available yet"
        kind = h.get("format", "carousel") + (" (trial)" if h.get("trial") else "")
        if h.get("music"):
            kind += f", music={h['music']}"
        if h.get("variant"):
            kind += f", variant={h['variant']}"
        if h.get("design"):
            kind += f", palette={h['design'].get('palette')}"
        rows.append(f"- {h['date']} | {kind} | {h.get('category', '?')} | \"{h.get('hook', h['topic'])}\" | {stats}")
    return "\n".join(rows) or "(no posts yet)"


VARIANT_RULES = {
    "carousel": (
        "CAROUSEL. A swipeable carousel built to be saved and shared, not a video. Topic: the viewer's own body, brain, "
        "senses, sleep, memory or habits, written so the viewer is in the sentence. The cover hook states the strongest "
        "verified fact with a number or a contradiction, 8 words at most; it is not a list title such as 'N things'. "
        "Then exactly 5 content slides in card style: each slide has a title naming the item (2 to 5 words) and one short "
        "factual paragraph (22 words at most, one idea). The last slide invites people to save and follow, 8 words at most. "
        "Close the caption with a line inviting a save or a share. The music field is ignored."
    ),
    "short": (
        "SHORT REEL. Exactly 3 content slides. Cover hook 7 words at most. Slide title 2 to 4 words. "
        "Slide body 12 words at most, one idea only, no filler. The whole Reel should last about 20 to 25 seconds. "
        "The last slide still invites people to follow."
    ),
    "answer": (
        "ANSWER-FIRST HOOK. The cover hook must already state the strongest, most surprising verified fact, "
        "with a concrete number or claim, in 8 words at most. Do NOT use the shapes 'What X does to your body', "
        "'What X really does' or 'Here is what happens when'. Example of the idea: 'Above 8,000 m, nobody can fully "
        "adapt.' The slides then explain it. Use 4 content slides."
    ),
    "direct": (
        "DIRECT OPEN. The Reel has no separate cover scene: the video starts straight on slide 1 and the cover hook "
        "is shown as slide 1's big title, so the hook must be the single strongest sentence of the whole post "
        "(8 words at most, complete in itself). Slide 1's body then adds the key detail in 18 words at most, "
        "and slide 1 has an empty highlight so the number is not repeated. "
        "Use 4 content slides."
    ),
    "flash": (
        "FLASH ANSWER REEL. The video is a 13-second loop with three texts only, written in the 'flash' field: "
        "1) question: the exact question a curious viewer would ask, about the viewer's own body, brain or senses, "
        "plain words, 8 words at most AND 34 characters at most (spaces and '?' included, count them), ending with '?'; "
        "it is shown huge on frame 1 and is the cover, and longer questions do not fit the design. "
        "2) answer: one sentence that answers it, 11 words at most AND 80 characters at most, concrete and plain. "
        "3) detail: one practical tip or surprising extra, 11 words at most AND 80 characters at most, that still makes sense on its own "
        "(never 'it' or 'this' pointing back to the answer). "
        "Strict fact rule for these three texts: state as fact only what at least two independent authoritative "
        "sources say (medical institution, peer-reviewed paper, official classification). Never present as fact "
        "something that only a press release, a news story or a single small or conference study claims; "
        "when sources say 'can' or 'may', say 'can' or 'may'. "
        "Still write 3 content slides that expand the same answer (used for the caption and the photo): "
        "slide 1's image_query must name a concrete, photographable subject of the question (e.g. 'ice cream cone'), "
        "never something abstract."
    ),
}

FLASH_SCHEMA = {
    "type": "object",
    "description": "Texts of the flash answer Reel (see the experiment rules)",
    "properties": {
        "question": {"type": "string", "description": "8 words and 34 characters at most, ends with '?'"},
        "answer": {"type": "string", "description": "11 words and 80 characters at most, one sentence"},
        "detail": {"type": "string", "description": "11 words and 80 characters at most, makes sense on its own"},
    },
    "required": ["question", "answer", "detail"],
    "additionalProperties": False,
}


def generate_post(history: list[dict], strategy: str, variant: str | None = None) -> dict:
    import copy

    schema = copy.deepcopy(SCHEMA)
    if config.TAGS_ENABLED and config.TAG_ACCOUNTS:
        schema["properties"]["tag_accounts"]["items"] = {"type": "string", "enum": sorted(config.TAG_ACCOUNTS)}
    if variant == "flash":
        schema["properties"]["flash"] = copy.deepcopy(FLASH_SCHEMA)
        schema["required"] = schema["required"] + ["flash"]
    client = anthropic.Anthropic()
    avoid = "\n".join(f"- {h['topic']}" for h in history[-80:]) or "(none)"
    prompt = (
        f"## Your current strategy\n{strategy or '(none yet: this is the start, experiment freely)'}\n\n"
        f"## Recent posts and stats\n{_performance_table(history)}\n\n"
        f"## Starting ideas (optional)\n{', '.join(config.STARTING_IDEAS)}\n\n"
        f"## Topics already published, do NOT repeat\n{avoid}\n\n"
        "Create the next post."
    )
    if config.TAGS_ENABLED and config.TAG_ACCOUNTS:
        allowed = "\n".join(f"- {h}: {d}" for h, d in config.TAG_ACCOUNTS.items())
        prompt += f"\n\n## Accounts you may tag (only these, only if the main fact comes from or is about them)\n{allowed}"
    if variant:
        prompt += (
            f"\n\n## Experiment for this post (mandatory, overrides the strategy where they differ)\n"
            f"{VARIANT_RULES[variant]}\nSet format to \"{'carousel' if variant == 'carousel' else 'reel'}\" and trial to false."
        )
    response = client.beta.messages.create(
        model=config.MODEL,
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={
            "effort": "high",
            "format": {"type": "json_schema", "schema": schema},
        },
        system=SYSTEM,
        messages=[{"role": "user", "content": prompt}],
    )
    if response.stop_reason != "end_turn":
        raise RuntimeError(f"Generazione interrotta: stop_reason={response.stop_reason}")
    text = next(b.text for b in response.content if b.type == "text")
    return json.loads(text)
