"""Metadata engine — titles, keywords, category & Adobe Stock CSV/XMP.

The generation pipeline is only half the job of a stock contributor: every
asset Adobe Stock accepts also needs a **title**, a set of **keywords** (up to
50, ordered most-relevant-first) and a **category** (1-21). Assets uploaded
without them are undiscoverable and are routinely rejected in review.

This module closes that gap. Given a topic it produces:

* a clean, human-readable **title**,
* an ordered, de-duplicated **keyword** list (curated synonym expansion so it
  works with zero API keys; opt into an LLM for richer sets),
* the best-fit Adobe Stock **category id**,

and it can then

* **embed** that metadata straight into a PNG as an XMP packet (the fields
  Adobe reads: ``dc:title``, ``dc:subject`` keywords, ``photoshop:Headline``),
* export an **Adobe-Stock-compatible CSV** (``Filename, Title, Keywords,
  Category, Releases``) that you drop into the contributor portal.

Run it standalone:

    python metadata.py --topics                      # preview CSV for main.CATEGORIES
    python metadata.py --folder results --category "architecture"
    python metadata.py --show "water splash"         # print one topic's metadata

Nothing here needs a live key; the LLM path is optional and falls back safely.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
from dataclasses import dataclass, field
from typing import Iterable, List, Optional

# --- Adobe Stock's fixed category taxonomy (id -> name) --------------------
# https://helpx.adobe.com/stock/contributor/help/categories.html
ADOBE_CATEGORIES = {
    1: "Animals",
    2: "Buildings and Architecture",
    3: "Business",
    4: "Drinks",
    5: "The Environment",
    6: "States of Mind",
    7: "Food",
    8: "Graphic Resources",
    9: "Hobbies and Leisure",
    10: "Industry",
    11: "Landscapes",
    12: "Lifestyle",
    13: "People",
    14: "Plants and Flowers",
    15: "Culture and Religion",
    16: "Science",
    17: "Social Issues",
    18: "Sports",
    19: "Technology",
    20: "Transport",
    21: "Travel",
}

# Signal words that route a topic to a category id. First match wins, so the
# more specific buckets are listed before the broad ones.
_CATEGORY_SIGNALS = [
    (19, ("ai", "ml", "iot", "neural", "chatbot", "computer", "chip",
          "robot", "it ", "tech", "software", "digital", "cyber")),
    (16, ("microscopic", "cell", "biology", "lungs", "disease", "science",
          "molecule", "dna", "lab", "chemistry", "physics")),
    (2, ("architecture", "building", "interior", "home", "house", "room",
          "skyscraper", "construction")),
    (7, ("food", "edible", "organic", "fresh", "fruit", "vegetable", "meal",
          "dish", "cuisine")),
    (4, ("drink", "beverage", "coffee", "cocktail", "juice", "wine", "water splash")),
    (14, ("flower", "plant", "agriculture", "garden", "botanical", "leaf")),
    (20, ("car", "vehicle", "transport", "train", "plane", "traffic", "road")),
    (21, ("travel", "vacation", "destination", "tourism", "trip", "wedding")),
    (11, ("landscape", "mountain", "nature", "season", "sky", "ocean", "forest")),
    (3, ("business", "finance", "office", "corporate", "market", "industry",
          "money", "economy")),
    (8, ("splash", "isolated", "abstract", "background", "texture", "pattern",
          "color", "colour", "gradient")),
    (12, ("living", "lifestyle", "luxury", "dream", "wellness")),
    (6, ("time", "emotion", "mood", "mind", "dream")),
    (13, ("human", "people", "person", "portrait", "family", "hand")),
    (5, ("environment", "climate", "sustainab", "pollution", "recycl")),
]

DEFAULT_CATEGORY = 8  # "Graphic Resources" — the safe generic bucket.

# Curated synonym / association map: topic token -> extra keywords. Keeps the
# offline engine punchy without an LLM. Kept lowercase; matched as substrings.
_SYNONYMS = {
    "ai": ["artificial intelligence", "machine learning", "deep learning",
           "automation", "algorithm", "innovation"],
    "ml": ["machine learning", "data science", "model", "training"],
    "iot": ["internet of things", "connected devices", "smart sensors",
            "connectivity", "network"],
    "neural": ["neural network", "deep learning", "brain", "node", "synapse"],
    "chatbot": ["conversational ai", "virtual assistant", "messaging",
                "customer service", "dialogue"],
    "business": ["corporate", "professional", "strategy", "growth", "success",
                 "teamwork", "meeting"],
    "finance": ["investment", "banking", "money", "stock market", "economy",
                "wealth", "trading"],
    "architecture": ["building", "design", "structure", "modern", "facade",
                     "urban", "geometry"],
    "interior": ["room", "decor", "furniture", "cozy", "minimal", "space"],
    "home": ["house", "living", "residential", "comfort", "domestic"],
    "smart home": ["automation", "connected", "iot", "convenience", "control"],
    "food": ["cuisine", "gourmet", "delicious", "meal", "culinary", "tasty",
             "nutrition"],
    "organic": ["natural", "healthy", "fresh", "eco", "farm", "wholesome"],
    "agriculture": ["farming", "harvest", "crop", "field", "rural", "growth"],
    "health": ["wellness", "medical", "care", "hygiene", "clean", "fitness"],
    "disease": ["illness", "medical", "virus", "infection", "diagnosis",
                "healthcare"],
    "lungs": ["respiratory", "anatomy", "breathing", "organ", "medical"],
    "travel": ["adventure", "journey", "tourism", "explore", "vacation",
               "destination"],
    "luxury": ["premium", "elegant", "exclusive", "opulent", "sophisticated"],
    "car": ["vehicle", "automotive", "drive", "transport", "speed", "engine"],
    "computer": ["technology", "hardware", "processor", "digital", "circuit"],
    "chip": ["semiconductor", "microchip", "circuit", "processor", "silicon"],
    "water splash": ["liquid", "droplet", "motion", "fresh", "dynamic",
                     "isolated"],
    "splash": ["liquid", "droplet", "dynamic", "motion", "abstract"],
    "color": ["colorful", "vibrant", "abstract", "creative", "artistic"],
    "microscopic": ["cell", "biology", "science", "micro", "organism"],
    "wedding": ["celebration", "romance", "bride", "love", "ceremony"],
    "time": ["clock", "concept", "moment", "hour", "schedule"],
    "future": ["futuristic", "innovation", "technology", "tomorrow", "modern"],
    "industry": ["industrial", "manufacturing", "factory", "production",
                 "machinery"],
}

# High-value generic keywords that suit almost any stock still, appended last
# so they never crowd out the topic-specific terms.
_GENERIC_TAIL = [
    "high resolution", "professional", "background", "concept",
    "copy space", "no people", "modern", "detailed",
]

# Descriptive title suffixes keyed loosely by category id for a natural read.
_TITLE_SUFFIX = {
    19: "digital technology concept",
    16: "scientific concept illustration",
    2: "modern architectural design",
    7: "fresh culinary still life",
    3: "professional business concept",
    8: "abstract creative background",
    20: "modern transport concept",
    21: "travel and lifestyle scene",
    11: "scenic natural landscape",
}

MAX_KEYWORDS = 49  # Adobe caps at 50; leave a slot of headroom.
MAX_TITLE = 180    # Adobe caps titles at 200 chars.

_WORD_RE = re.compile(r"[a-z0-9]+")


@dataclass
class AssetMetadata:
    """Everything Adobe Stock wants to know about one asset."""

    topic: str
    title: str
    keywords: List[str] = field(default_factory=list)
    category_id: int = DEFAULT_CATEGORY

    @property
    def category_name(self) -> str:
        return ADOBE_CATEGORIES.get(self.category_id, "Graphic Resources")

    @property
    def keyword_string(self) -> str:
        return ", ".join(self.keywords)

    def as_dict(self) -> dict:
        return {
            "topic": self.topic,
            "title": self.title,
            "keywords": self.keywords,
            "category_id": self.category_id,
            "category_name": self.category_name,
        }


def _tokens(text: str) -> List[str]:
    return _WORD_RE.findall(text.lower())


def guess_category_id(topic: str) -> int:
    """Route a free-text topic to the best-fit Adobe Stock category id."""
    low = topic.lower()
    for cat_id, signals in _CATEGORY_SIGNALS:
        for sig in signals:
            if sig in low:
                return cat_id
    return DEFAULT_CATEGORY


def _dedupe(items: Iterable[str]) -> List[str]:
    """Preserve order, drop case-insensitive duplicates and blanks."""
    seen = set()
    out = []
    for it in items:
        key = it.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(it.strip())
    return out


def build_keywords(topic: str, limit: int = MAX_KEYWORDS) -> List[str]:
    """Ordered, de-duplicated keyword list, most-relevant terms first.

    Order: the full topic phrase, its individual words, curated synonyms for
    any matched token/phrase, then a generic high-value tail — capped so the
    important terms always survive the cut.
    """
    low = topic.lower().strip()
    ordered: List[str] = [low]                       # 1. exact phrase
    ordered += [t for t in _tokens(topic) if len(t) > 1]  # 2. component words

    # 3. curated associations (phrase matches first, then token matches)
    for key, extra in _SYNONYMS.items():
        if key in low:
            ordered += extra
    for tok in _tokens(topic):
        for key, extra in _SYNONYMS.items():
            if tok == key or (len(tok) > 2 and tok in key):
                ordered += extra

    ordered += _GENERIC_TAIL                          # 4. generic tail
    return _dedupe(ordered)[:limit]


def build_title(topic: str, category_id: Optional[int] = None) -> str:
    """A clean, natural, title-cased headline (no keyword stuffing)."""
    if category_id is None:
        category_id = guess_category_id(topic)
    core = re.sub(r"\s+", " ", topic.strip()).title()
    suffix = _TITLE_SUFFIX.get(category_id)
    title = f"{core} - {suffix}" if suffix else core
    if len(title) > MAX_TITLE:
        title = title[:MAX_TITLE].rsplit(" ", 1)[0]
    return title


def _llm_metadata(topic: str) -> Optional[AssetMetadata]:  # pragma: no cover
    """Enrich via an OpenAI-compatible model. Returns None on any failure."""
    if os.getenv("METADATA_BACKEND") != "llm" or not os.getenv("OPENAI_API_KEY"):
        return None
    try:
        from openai import OpenAI

        client = OpenAI(
            api_key=os.environ["OPENAI_API_KEY"],
            base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        )
        cats = ", ".join(f"{i}={n}" for i, n in ADOBE_CATEGORIES.items())
        resp = client.chat.completions.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            messages=[
                {"role": "system", "content": (
                    "You write Adobe Stock metadata. Reply with strict JSON: "
                    '{"title": str (<=180 chars, no keyword stuffing), '
                    '"keywords": [up to 45 ordered most-relevant first], '
                    '"category_id": int}. Categories: ' + cats)},
                {"role": "user", "content": f"Topic: {topic}"},
            ],
            temperature=0.7,
        )
        data = json.loads(resp.choices[0].message.content)
        kws = _dedupe(data.get("keywords", []))[:MAX_KEYWORDS]
        cat = int(data.get("category_id") or guess_category_id(topic))
        if cat not in ADOBE_CATEGORIES:
            cat = guess_category_id(topic)
        title = (data.get("title") or build_title(topic, cat)).strip()
        return AssetMetadata(topic, title[:MAX_TITLE], kws or build_keywords(topic), cat)
    except Exception as err:
        print(f"[metadata] LLM backend failed ({err}); using local engine.")
        return None


def generate_metadata(topic: str) -> AssetMetadata:
    """Return full :class:`AssetMetadata` for a topic (offline by default)."""
    llm = _llm_metadata(topic)
    if llm is not None:
        return llm
    cat = guess_category_id(topic)
    return AssetMetadata(
        topic=topic,
        title=build_title(topic, cat),
        keywords=build_keywords(topic),
        category_id=cat,
    )


# --- XMP embedding ----------------------------------------------------------
def _xmp_packet(meta: AssetMetadata) -> str:
    """Build a minimal XMP packet with the fields Adobe Stock reads."""
    def esc(s: str) -> str:
        return (s.replace("&", "&amp;").replace("<", "&lt;")
                 .replace(">", "&gt;").replace('"', "&quot;"))

    kw_items = "".join(f"<rdf:li>{esc(k)}</rdf:li>" for k in meta.keywords)
    return (
        '<?xpacket begin="﻿" id="W5M0MpCehiHzreSzNTczkc9d"?>'
        '<x:xmpmeta xmlns:x="adobe:ns:meta/">'
        '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        '<rdf:Description rdf:about="" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" '
        'xmlns:photoshop="http://ns.adobe.com/photoshop/1.0/">'
        f'<dc:title><rdf:Alt><rdf:li xml:lang="x-default">{esc(meta.title)}'
        '</rdf:li></rdf:Alt></dc:title>'
        f'<dc:subject><rdf:Bag>{kw_items}</rdf:Bag></dc:subject>'
        f'<photoshop:Headline>{esc(meta.title)}</photoshop:Headline>'
        '</rdf:Description></rdf:RDF></x:xmpmeta>'
        '<?xpacket end="w"?>'
    )


def embed_metadata(image_path: str, meta: AssetMetadata) -> None:
    """Write ``meta`` into a PNG as an XMP packet plus plain text chunks.

    Overwrites the file in place. Only PNG is supported (the pipeline's output
    format); other formats are left untouched with a warning.
    """
    from PIL import Image
    from PIL.PngImagePlugin import PngInfo

    if not image_path.lower().endswith(".png"):
        print(f"[metadata] {image_path}: not a PNG, skipping embed.")
        return

    img = Image.open(image_path)
    info = PngInfo()
    # Adobe/Photoshop reads the XMP packet from this exact key.
    info.add_itxt("XML:com.adobe.xmp", _xmp_packet(meta))
    # Human-friendly fallbacks that most viewers show.
    info.add_text("Title", meta.title)
    info.add_text("Keywords", meta.keyword_string)
    info.add_text("Description", meta.title)
    img.save(image_path, "PNG", pnginfo=info)


# --- Adobe Stock CSV --------------------------------------------------------
CSV_FIELDS = ["Filename", "Title", "Keywords", "Category", "Releases"]


def csv_row(filename: str, meta: AssetMetadata, releases: str = "") -> dict:
    """One Adobe-Stock CSV row for ``filename``."""
    return {
        "Filename": os.path.basename(filename),
        "Title": meta.title,
        "Keywords": meta.keyword_string,
        "Category": str(meta.category_id),
        "Releases": releases,
    }


def write_csv(rows: List[dict], path: str) -> None:
    """Write Adobe-Stock-compatible metadata CSV to ``path``."""
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"[metadata] wrote {len(rows)} row(s) -> {path}")


# --- Folder tagging ---------------------------------------------------------
def tag_folder(folder: str, topic: str, csv_path: Optional[str] = None,
               embed: bool = True) -> List[dict]:
    """Generate metadata for one topic and apply it to every PNG in a folder.

    Embeds XMP into each PNG (unless ``embed`` is False) and returns the CSV
    rows, optionally writing them to ``csv_path``.
    """
    meta = generate_metadata(topic)
    rows: List[dict] = []
    pngs = []
    for root, _dirs, files in os.walk(folder):
        for name in sorted(files):
            if name.lower().endswith(".png"):
                pngs.append(os.path.join(root, name))

    for path in pngs:
        if embed:
            embed_metadata(path, meta)
        rows.append(csv_row(path, meta))

    print(f"[metadata] tagged {len(rows)} PNG(s) in {folder!r} as "
          f"{meta.category_name!r}")
    if csv_path:
        write_csv(rows, csv_path)
    return rows


def _load_categories() -> List[str]:
    """Read ``CATEGORIES`` from main.py without importing its heavy deps.

    ``main`` pulls in torch/requests transitively, so on the light-only install
    path a plain ``import main`` would fail. Parsing the source with ``ast``
    keeps the demo working with zero extra dependencies.
    """
    import ast

    here = os.path.dirname(os.path.abspath(__file__))
    main_path = os.path.join(here, "main.py")
    try:
        tree = ast.parse(open(main_path, encoding="utf-8").read())
        for node in ast.walk(tree):
            if (isinstance(node, ast.Assign)
                    and any(getattr(t, "id", None) == "CATEGORIES"
                            for t in node.targets)):
                value = ast.literal_eval(node.value)
                if isinstance(value, (list, tuple)) and value:
                    return [str(v) for v in value]
    except Exception as err:
        print(f"[metadata] could not read CATEGORIES from main.py ({err}).")
    return ["architecture", "water splash", "AI chatbot",
            "fresh organic", "cars", "lungs"]


def _preview_topics(csv_path: str) -> None:
    """Zero-key demo: generate metadata for main.CATEGORIES and show it."""
    CATEGORIES = _load_categories()

    rows = []
    for topic in CATEGORIES:
        meta = generate_metadata(topic)
        rows.append(csv_row(f"{re.sub(r'[^a-z0-9]+', '_', topic.lower())}.png",
                            meta))
    write_csv(rows, csv_path)

    sample = generate_metadata(CATEGORIES[0])
    print("\nSample metadata for", repr(CATEGORIES[0]))
    print("  Title    :", sample.title)
    print("  Category :", f"{sample.category_id} ({sample.category_name})")
    print("  Keywords :", sample.keyword_string)


def _build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Generate Adobe Stock metadata (title/keywords/category), "
                    "embed it into PNGs and export the contributor CSV.")
    p.add_argument("--folder", help="Folder of PNGs to tag with metadata.")
    p.add_argument("--category", "--topic", dest="topic",
                   help="Topic to derive metadata from for --folder.")
    p.add_argument("--csv", default="adobe_stock.csv",
                   help="CSV output path (default: adobe_stock.csv).")
    p.add_argument("--no-embed", action="store_true",
                   help="Skip writing XMP into the PNGs; only build the CSV.")
    p.add_argument("--topics", action="store_true",
                   help="Zero-key demo: preview metadata for main.CATEGORIES.")
    p.add_argument("--show", metavar="TOPIC",
                   help="Print the metadata for a single topic and exit.")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = _build_arg_parser().parse_args(argv)

    if args.show:
        meta = generate_metadata(args.show)
        print(json.dumps(meta.as_dict(), indent=2, ensure_ascii=False))
        return 0

    if args.topics:
        _preview_topics(args.csv if args.csv != "adobe_stock.csv"
                        else "adobe_stock_preview.csv")
        return 0

    if args.folder:
        if not args.topic:
            print("error: --folder requires --category/--topic")
            return 2
        if not os.path.isdir(args.folder):
            print(f"error: no such folder: {args.folder}")
            return 2
        tag_folder(args.folder, args.topic, csv_path=args.csv,
                   embed=not args.no_embed)
        return 0

    _build_arg_parser().print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
