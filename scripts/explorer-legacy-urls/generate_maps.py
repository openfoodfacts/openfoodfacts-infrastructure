#!/usr/bin/env python3
"""Generate nginx maps for legacy Open Food Facts URLs.

Facet words come from openfoodfacts-server/po/tags/*.po.
Text routes come from openfoodfacts-server/po/common/*.po.

    ./generate_maps.py /path/to/openfoodfacts-server \\
        confs/ovh1-reverse-proxy/nginx/conf.d
"""

from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote

SKIPPED_TAG_TYPES = {"products", "missions"}

# Explorer serves these itself under /static/{id}.
NATIVE_TEXTS = {
    "privacy",
    "legal",
    "terms-of-use",
    "code-of-conduct",
    "who-we-are",
    "open-food-facts-vision-mission-values-and-programs",
    "discover",
    "contribute",
    "producers",
}

# These stay on Product Opener. Explorer either 307s them off-site or has no page.
PO_TEXTS = {
    "data",
    "faq",
    "partners",
    "press",
    "presskit",
    "nutrient-levels",
    "nova",
    "nutriscore",
    "green-score",
    "new-nutriscore",
}

TEXT_LINK_IDS = {
    "footer_code_of_conduct_link": "code-of-conduct",
    "footer_data_link": "data",
    "footer_faq_link": "faq",
    "footer_legal_link": "legal",
    "footer_partners_link": "partners",
    "footer_press_link": "press",
    "footer_privacy_link": "privacy",
    "footer_terms_link": "terms-of-use",
    "footer_vision_link": "open-food-facts-vision-mission-values-and-programs",
    "footer_who_we_are_link": "who-we-are",
    "menu_contribute_link": "contribute",
    "menu_discover_link": "discover",
    "nutrient_levels_link": "nutrient-levels",
}

# Product Opener Config_off.pm $options{redirect_texts}
RENAMED_TEXTS = {
    "/nova-groups-for-food-processing": "nova",
    "/score-nutritionnel-france": "nutriscore",
    "/score-nutritionnel-experimental-france": "nutriscore",
    "/classification-nova-pour-la-transformation-des-aliments": "nova",
}

FACET_CTX = re.compile(r"^(?P<type>\w+):(?P<number>singular|plural)$")
QUOTED = re.compile(r'^"(.*)"$')


def _unquote(line: str) -> str:
    match = QUOTED.match(line)
    return match.group(1) if match else ""


def po_entries(path: Path):
    ctx = msgid = msgstr = None
    collecting = None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith("msgctxt "):
            if ctx is not None and msgid is not None and msgstr is not None:
                yield ctx, msgid, msgstr
            ctx, msgid, msgstr = _unquote(line[8:].strip()), None, None
            collecting = "ctx"
        elif line.startswith("msgid "):
            msgid = _unquote(line[6:].strip())
            collecting = "msgid"
        elif line.startswith("msgstr "):
            msgstr = _unquote(line[7:].strip())
            collecting = "msgstr"
        elif line.startswith('"') and collecting:
            extra = _unquote(line)
            if collecting == "msgid" and msgid is not None:
                msgid += extra
            elif collecting == "msgstr" and msgstr is not None:
                msgstr += extra
            elif collecting == "ctx" and ctx is not None:
                ctx += extra
        elif not line or line.startswith("#"):
            continue
        else:
            collecting = None
    if ctx is not None and msgid is not None and msgstr is not None:
        yield ctx, msgid, msgstr


def nginx_key(value: str) -> str:
    return quote(value, safe="/-._~").lower()


def nginx_line(key: str, target: str) -> str:
    if re.search(r'[\s;{}"]', key):
        key = f'"{key}"'
    return f"{key} {target};"


def facet_maps(tags_dir: Path):
    english = {}
    words = {}
    types_by_key = defaultdict(set)

    for path in sorted(tags_dir.glob("*.po")):
        for ctx, _msgid, msgstr in po_entries(path):
            parsed = FACET_CTX.match(ctx)
            if not parsed or not msgstr or parsed["type"] in SKIPPED_TAG_TYPES:
                continue
            key = nginx_key(msgstr)
            words.setdefault(key, msgstr)
            types_by_key[key].add(parsed["type"])
            if path.stem == "en" and parsed["number"] == "plural":
                english[parsed["type"]] = msgstr

    if not english:
        sys.exit(f"No English facet words found in {tags_dir}")

    # Tag type ids still appear in some old links, with underscores.
    for tag_type, plural in english.items():
        key = nginx_key(tag_type)
        words.setdefault(key, tag_type)
        types_by_key[key].add(tag_type)
        hyphenated = tag_type.replace("_", "-")
        if hyphenated != tag_type:
            key = nginx_key(hyphenated)
            words.setdefault(key, hyphenated)
            types_by_key[key].add(tag_type)

    lines = defaultdict(list)
    ambiguous = []
    for key, word in sorted(words.items(), key=lambda item: item[1].lower()):
        tag_types = types_by_key[key]
        if len(tag_types) > 1:
            ambiguous.append(f"# {word}: {', '.join(sorted(tag_types))}")
            continue
        tag_type = next(iter(tag_types))
        if tag_type not in english:
            continue
        facet = english[tag_type]
        lines[facet].append(nginx_line(key, facet))

    out = [
        "# Generated by scripts/explorer-legacy-urls/generate_maps.py, do not edit.",
        "# Words left out because they name more than one facet:",
        *ambiguous,
    ]
    for facet in sorted(lines):
        out.extend(["", *lines[facet]])
    return "\n".join(out) + "\n", english


def text_target(text_id: str) -> str | None:
    if text_id in NATIVE_TEXTS:
        return f"/static/{text_id}"
    if text_id in PO_TEXTS:
        return f"/{text_id}"
    return None


def text_map(common_dir: Path) -> str:
    routes = defaultdict(set)  # path -> text ids

    for path in sorted(common_dir.glob("*.po")):
        for ctx, msgid, msgstr in po_entries(path):
            text_id = TEXT_LINK_IDS.get(ctx)
            if not text_id:
                continue
            for raw in (msgid, msgstr):
                if raw.startswith("/") and "://" not in raw:
                    routes[nginx_key(raw.rstrip("/") or "/")].add(text_id)

    for old, new_id in RENAMED_TEXTS.items():
        routes[nginx_key(old)].add(new_id)

    lines = [
        "# Generated by scripts/explorer-legacy-urls/generate_maps.py, do not edit.",
        "# Paths left out because they name more than one text:",
    ]
    mapped = []
    for route, text_ids in sorted(routes.items()):
        if len(text_ids) > 1:
            lines.append(f"# {route}: {', '.join(sorted(text_ids))}")
            continue
        target = text_target(next(iter(text_ids)))
        if not target:
            continue
        # Already the destination Explorer or Product Opener path.
        if route == nginx_key(target):
            continue
        mapped.append(nginx_line(route, target))

    lines.append("")
    lines.extend(mapped)
    return "\n".join(lines) + "\n"


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    server = Path(sys.argv[1])
    out_dir = Path(sys.argv[2])
    facets, _english = facet_maps(server / "po" / "tags")
    texts = text_map(server / "po" / "common")
    (out_dir / "off_legacy_facets.map").write_text(facets, encoding="utf-8")
    (out_dir / "off_legacy_texts.map").write_text(texts, encoding="utf-8")


if __name__ == "__main__":
    main()
