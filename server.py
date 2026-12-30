"""SPT Web Radar local server. Python 3.10+, standard library only."""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import os
import re
import secrets
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
CACHE = ROOT / "cache"
MAP_DIR = ROOT / "maps"
ICON_DIR = CACHE / "icons"
CACHE.mkdir(exist_ok=True)
MAP_DIR.mkdir(exist_ok=True)
ICON_DIR.mkdir(exist_ok=True)
SNAP = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / ".local/share"))) / "SPTWebRadar" / "snapshot.json"
ITEMS_FILE = CACHE / "items.json"
CATALOG_FILE = CACHE / "item_catalog.json"
CATALOG_CSV_FILE = CACHE / "item_catalog.csv"
CATEGORY_RULES_FILE = ROOT / "data" / "item_category_rules.json"
TASKS_FILE = CACHE / "tasks.json"
MAP_DATA_FILE = CACHE / "map_data.json"
HIDEOUT_FILE = CACHE / "hideout.json"
CONFIG_FILE = ROOT / "config.json"
JSON_API = "https://json.tarkov.dev"

# Map artwork is supplied locally by each user; coordinate metadata follows Tarkov.dev maps.json.
MAPS = {
    "customs": {
        "name": "Customs / Таможня", "file": "Customs.svg", "rotation": 180,
        "bounds": [[698, -307], [-372, 237]], "defaultFloor": "Ground_Level",
        "floors": [
            {"id": "Ground_Level", "label": "Улица / Ground", "minY": -10000, "maxY": 2.7},
            {"id": "Underground_Level", "label": "Подземелье", "minY": -10000, "maxY": 0.5, "auto": False},
            {"id": "First_Floor", "label": "Дополнительный уровень", "minY": 2.7, "maxY": 5.7, "auto": False},
            {"id": "Second_Floor", "label": "Второй этаж", "minY": 2.7, "maxY": 5.7},
            {"id": "Third_Floor", "label": "Третий этаж", "minY": 5.7, "maxY": 10000},
        ],
    },
    "factory": {
        "name": "Factory / Завод", "file": "Factory.svg", "rotation": 90,
        "bounds": [[77, -64.5], [-65.5, 67.4]], "defaultFloor": "Ground_Floor",
        "floors": [
            {"id": "Basement", "label": "Подвал / тоннели", "minY": -10000, "maxY": -1},
            {"id": "Ground_Floor", "label": "Первый этаж", "minY": -1, "maxY": 3},
            {"id": "Second_Floor", "label": "Второй этаж", "minY": 3, "maxY": 6},
            {"id": "Third_Floor", "label": "Третий этаж / крыша", "minY": 6, "maxY": 10000},
        ],
    },
    "ground-zero": {
        "name": "Ground Zero", "file": "GroundZero.svg", "rotation": 180,
        "bounds": [[249, -124], [-99, 364]], "defaultFloor": "Ground_Level",
        "floors": [
            {"id": "Ground_Level", "label": "Улица / Ground", "minY": -10000, "maxY": 28},
            {"id": "Underground_Level", "label": "Гараж / подземелье", "minY": -10000, "maxY": 21, "auto": False},
            {"id": "First_Floor", "label": "Дополнительный уровень", "minY": 28, "maxY": 32.3, "auto": False},
            {"id": "Second_Floor", "label": "Второй этаж", "minY": 28, "maxY": 32.3},
            {"id": "Third_Floor", "label": "Третий этаж", "minY": 32.3, "maxY": 10000},
        ],
    },
    "interchange": {
        "name": "Interchange / Развязка", "file": "Interchange.svg", "rotation": 180,
        "bounds": [[598, -442], [-433, 426]], "defaultFloor": "Ground_Level",
        "floors": [
            {"id": "Ground_Level", "label": "Первый этаж / Ground", "minY": -10000, "maxY": 25},
            {"id": "First_Floor", "label": "Второй этаж", "minY": 25, "maxY": 34},
            {"id": "Second_Floor", "label": "Третий этаж", "minY": 34, "maxY": 10000},
        ],
    },
    "the-lab": {
        "name": "The Lab / Лаборатория", "file": "Labs.svg", "rotation": 270,
        "bounds": [[-80, -477], [-287, -193]], "defaultFloor": "First_Level",
        "floors": [
            {"id": "Technical_Level", "label": "Технический уровень", "minY": -10000, "maxY": -0.9},
            {"id": "First_Level", "label": "Первый уровень", "minY": -0.9, "maxY": 3},
            {"id": "Second_Level", "label": "Второй уровень", "minY": 3, "maxY": 10000},
        ],
    },
    "lighthouse": {
        "name": "Lighthouse / Маяк", "file": "Lighthouse.svg", "rotation": 180,
        "bounds": [[515, -998], [-545, 725]], "defaultFloor": "Ground_Level",
        "floors": [{"id": "Ground_Level", "label": "Основная карта", "minY": -10000, "maxY": 10000}],
    },
    "reserve": {
        "name": "Reserve / Резерв", "file": "Reserve.svg", "rotation": 180,
        "bounds": [[289, -274], [-303, 272]], "defaultFloor": "Ground_Level",
        "floors": [{"id": "Ground_Level", "label": "Основная карта", "minY": -10000, "maxY": 10000}],
    },
    "shoreline": {
        "name": "Shoreline / Берег", "file": "Shoreline.svg", "rotation": 180,
        "bounds": [[504, -415], [-1056, 618]], "defaultFloor": "Ground_Level",
        "floors": [
            {"id": "Ground_Level", "label": "Основная карта", "minY": -10000, "maxY": -1},
            {"id": "Underground_Level", "label": "Подземелье", "minY": -10000, "maxY": -5, "auto": False},
            {"id": "First_Floor", "label": "Первый этаж", "minY": -1, "maxY": 2, "auto": False},
            {"id": "Second_Floor", "label": "Второй этаж", "minY": -1, "maxY": 2},
            {"id": "Third_Floor", "label": "Третий этаж", "minY": 2, "maxY": 10000},
        ],
    },
    "streets-of-tarkov": {
        "name": "Streets of Tarkov / Улицы", "file": "StreetsOfTarkov.svg", "rotation": 180,
        "bounds": [[323, -295], [-280, 532]], "defaultFloor": "Ground_Level",
        "floors": [
            {"id": "Ground_Level", "label": "Улица / Ground", "minY": -6, "maxY": 10},
            {"id": "Underground_Level", "label": "Подземелье", "minY": -10000, "maxY": -6},
            {"id": "First_Floor", "label": "Дополнительный уровень", "minY": 10, "maxY": 15, "auto": False},
            {"id": "Second_Floor", "label": "Второй этаж", "minY": 10, "maxY": 15},
            {"id": "Third_Floor", "label": "Третий этаж", "minY": 15, "maxY": 20},
            {"id": "Fourth_Floor", "label": "Четвёртый этаж", "minY": 20, "maxY": 25},
            {"id": "Fifth_Floor", "label": "Пятый этаж / крыша", "minY": 25, "maxY": 10000},
        ],
    },
    "terminal": {
        "name": "Terminal", "file": "Terminal.svg", "rotation": 180,
        "bounds": [[463, -580], [-433, 475]], "defaultFloor": "Ground_Level",
        "floors": [
            {"id": "Ground_Level", "label": "Основной уровень", "minY": -10000, "maxY": 3},
            {"id": "First_Floor", "label": "Верхний уровень", "minY": 3, "maxY": 10000, "auto": False},
        ],
    },
    "woods": {
        "name": "Woods / Лес", "file": "Woods.svg", "rotation": 180,
        "bounds": [[646, -914], [-761, 442]], "defaultFloor": "Ground_Level",
        "floors": [{"id": "Ground_Level", "label": "Основная карта", "minY": -10000, "maxY": 10000}],
    },
}


ALIASES = {
    "bigmap": "customs",
    "customs": "customs",
    "factory4_day": "factory",
    "factory4_night": "factory",
    "factory_event": "factory",
    "rezervbase": "reserve",
    "laboratory": "the-lab", "laboratory_dark": "the-lab", "laboratory_event": "the-lab",
    "the_lab": "the-lab", "thelab": "the-lab", "labs": "the-lab",
    "tarkovstreets": "streets-of-tarkov", "streets": "streets-of-tarkov", "streets_of_tarkov": "streets-of-tarkov",
    "sandbox": "ground-zero", "sandbox_high": "ground-zero", "sandbox_start": "ground-zero", "groundzero": "ground-zero",
    "lighthouse2": "lighthouse", "labyrinth": "the-labyrinth",
    "lab": "the-lab", "the-lab": "the-lab", "terminal": "terminal",
}


def read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, TypeError):
        return default


def atomic(path: Path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


def fetch(url: str, payload: bytes | None = None, limit: int = 60_000_000, timeout: int = 90):
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; SPTWebRadar/1.0.1; local single-player tool)",
        "Accept": "application/json,image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
    }
    if payload is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=payload, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as response:
        data = response.read(limit + 1)
        content_type = response.headers.get("Content-Type", "")
    if len(data) > limit:
        raise ValueError(f"Download is larger than {limit // 1_000_000} MB")
    return data, content_type



def json_endpoint(path: str, limit: int = 100_000_000):
    data, _ = fetch(f"{JSON_API}/{path}", limit=limit)
    payload = json.loads(data)
    if isinstance(payload, dict) and "data" in payload:
        return payload["data"]
    return payload


def records_by_id(value):
    if isinstance(value, dict) and "data" in value:
        value = value["data"]
    if isinstance(value, dict):
        return [(str(key), entry) for key, entry in value.items() if isinstance(entry, dict)]
    if isinstance(value, list):
        return [(str(entry.get("id", index)), entry) for index, entry in enumerate(value) if isinstance(entry, dict)]
    return []


def resolve_data_name(key, normalized, fallback, translations):
    if isinstance(key, str) and isinstance(translations, dict):
        translated = translations.get(key)
        if isinstance(translated, str) and translated:
            return translated
    if isinstance(key, str) and key and not (len(key) >= 24 and all(c in "0123456789abcdef" for c in key[:24].lower()) or key.startswith("hideout_") or ("_" in key and key.replace("_", "").isalnum())):
        return key
    if isinstance(normalized, str) and normalized:
        return " ".join(part.capitalize() for part in normalized.replace("_", "-").split("-") if part)
    return str(fallback or "Unknown")


def type_label(value: str) -> str:
    import re
    return re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", value).replace("_", " ").strip().capitalize()


def _category_names(values):
    names = []
    for value in values or []:
        if isinstance(value, dict):
            name = value.get("name") or value.get("normalizedName") or value.get("id")
        else:
            name = value
        if isinstance(name, str) and name.strip():
            names.append(name.strip())
    return list(dict.fromkeys(names))


def normalized_item_index(raw_items, translations=None):
    indexed = {}
    translations = translations or {}
    for key, raw in records_by_id(raw_items):
        item_id = str(raw.get("id") or key)
        types = raw.get("types") if isinstance(raw.get("types"), list) else []
        types = [str(x) for x in types if isinstance(x, str)]
        categories = _category_names(raw.get("categories"))
        handbook_categories = _category_names(raw.get("handbookCategories"))
        category_path = list(dict.fromkeys(handbook_categories + categories))
        main_type = next((x for x in types if x not in {"any", "noFlea", "markedOnly", "preset", "wearable"}), "Other")
        category = type_label(main_type) if main_type != "Other" else (category_path[0] if category_path else "Other")
        name = resolve_data_name(raw.get("name"), raw.get("normalizedName"), item_id, translations)
        short_name = resolve_data_name(raw.get("shortName"), None, name, translations)
        sell_for = raw.get("sellFor") or raw.get("traderPrices") or []
        if not isinstance(sell_for, list):
            sell_for = []
        indexed[item_id] = {
            "id": item_id,
            "name": name,
            "shortName": short_name,
            "normalizedName": raw.get("normalizedName", ""),
            "types": types,
            "category": category,
            "categories": categories,
            "handbookCategories": handbook_categories,
            "categoryPath": category_path,
            "avg24hPrice": raw.get("avg24hPrice"),
            "lastLowPrice": raw.get("lastLowPrice"),
            "low24hPrice": raw.get("low24hPrice"),
            "high24hPrice": raw.get("high24hPrice"),
            "basePrice": raw.get("basePrice"),
            "sellFor": sell_for,
            "baseImageLink": raw.get("baseImageLink") or raw.get("iconLink") or raw.get("imageLink"),
        }
    return indexed



def extract_json_dataset(payload, dataset_name):
    """Extract `data.items`, `data.traders`, etc. from Tarkov.dev JSON API responses.

    json_endpoint() already unwraps the outer `data` object, but the actual
    endpoint payload still contains a named dataset such as `items` or `traders`.
    Accept both wrapped and already-unwrapped shapes for resilience.
    """
    if isinstance(payload, dict) and dataset_name in payload:
        return payload[dataset_name]
    if isinstance(payload, dict) and isinstance(payload.get("data"), dict):
        nested = payload["data"]
        if dataset_name in nested:
            return nested[dataset_name]
    return payload


def _translation_dictionary(value):
    if not isinstance(value, dict):
        return {}
    if isinstance(value.get("translations"), dict):
        value = value["translations"]
    if isinstance(value.get("data"), dict):
        value = value["data"]
    return value if isinstance(value, dict) else {}


def _looks_like_translation_placeholder(value, item_id):
    if not isinstance(value, str):
        return True
    text = value.strip()
    if not text:
        return True
    return text in (f"{item_id} Name", f"{item_id} ShortName") or (
        text.startswith(item_id + " ") and len(item_id) >= 20
    )


def _name_from_wiki_link(wiki_link):
    if not isinstance(wiki_link, str) or not wiki_link.strip():
        return None
    tail = wiki_link.rstrip("/").rsplit("/", 1)[-1]
    try:
        tail = urllib.parse.unquote(tail)
    except Exception:
        pass
    name = tail.replace("_", " ").strip()
    return name if len(name) > 1 else None


def _humanize_item_slug(slug):
    if not isinstance(slug, str) or not slug.strip():
        return "Unknown item"
    words = [part for part in slug.replace("_", "-").split("-") if part]
    if not words:
        return slug
    return words[0].capitalize() + (" " + " ".join(words[1:]) if len(words) > 1 else "")



def compact_item_short_name(normalized_name, types=None, fallback=None):
    """Build a compact label when the JSON feed has no translated shortName."""
    slug = str(normalized_name or "").strip().lower().replace("_", "-")
    if not slug:
        return fallback
    aliases = {
        "gpu": "GPU",
        "cpu": "CPU",
        "ledx": "LEDX",
        "btc": "BTC",
        "vpx": "VPX",
        "rfid": "RFID",
    }
    if slug in aliases:
        return aliases[slug]

    is_ammo = any(str(value).lower() == "ammo" for value in (types or []))
    if is_ammo:
        # Item slugs often start with the calibre (556x45-ssa-ap, 545x39-bt, ...).
        slug = re.sub(
            r"^(?:caliber)?(?:556x45(?:nato)?|545x39|762x39|762x51|762x54r|762x35|"
            r"919para|9x19para|9x19|9x18pm|9x39|46x30|57x28|127x55|23x75|40x46|"
            r"86x70|68x51|366tkm|338lm|300blk|12g|20g)-+",
            "",
            slug,
        )
    words = [word for word in slug.split("-") if word]
    if not words:
        return fallback
    compact = []
    for word in words:
        if len(word) <= 3 or re.fullmatch(r"[a-z]+\d+[a-z0-9]*", word):
            compact.append(word.upper())
        else:
            compact.append(word.capitalize())
    return " ".join(compact)


def _json_item_name(raw_value, item_id, normalized_name, wiki_link, translations):
    if isinstance(raw_value, str) and raw_value in translations:
        translated = translations.get(raw_value)
        if isinstance(translated, str) and translated.strip():
            return translated.strip()
    if not _looks_like_translation_placeholder(raw_value, item_id):
        return raw_value.strip()
    wiki_name = _name_from_wiki_link(wiki_link)
    if wiki_name:
        return wiki_name
    return _humanize_item_slug(normalized_name)


def _trader_directory(raw_traders, translations=None):
    translations = _translation_dictionary(translations)
    trader_slugs = {}
    trader_labels = {}
    for trader_id, trader in records_by_id(raw_traders):
        normalized = str(trader.get("normalizedName") or "").strip().lower()
        if not normalized:
            continue
        label = TRADER_LABELS.get(normalized)
        if not label:
            raw_name = trader.get("name")
            translated = translations.get(raw_name) if isinstance(raw_name, str) else None
            label = translated if isinstance(translated, str) and translated.strip() else _humanize_item_slug(normalized)
        trader_slugs[str(trader_id)] = normalized
        trader_labels[str(trader_id)] = label
    return trader_slugs, trader_labels



def extract_item_caliber(raw_item):
    """Find caliber in the current static JSON item payload, tolerating nested property shapes."""
    def walk(value, depth=0):
        if depth > 5:
            return None
        if isinstance(value, dict):
            for key, child in value.items():
                if str(key).lower() == "caliber" and isinstance(child, str) and child.strip():
                    return child.strip()
            for child in value.values():
                found = walk(child, depth + 1)
                if found:
                    return found
        elif isinstance(value, list):
            for child in value:
                found = walk(child, depth + 1)
                if found:
                    return found
        return None

    if not isinstance(raw_item, dict):
        return None
    direct = raw_item.get("caliber") or raw_item.get("ammoCaliber")
    if isinstance(direct, str) and direct.strip():
        return direct.strip()
    return walk(raw_item.get("properties")) or walk(raw_item.get("ammo"))


def format_caliber(value):
    """Turn Tarkov enum names into compact labels suitable for radar markers."""
    if not isinstance(value, str) or not value.strip():
        return None
    raw = value.strip()
    key = re.sub(r"[^a-z0-9]", "", raw.lower())
    aliases = {
        "caliber556x45nato": "5.56×45",
        "caliber545x39": "5.45×39",
        "caliber762x39": "7.62×39",
        "caliber762x51": "7.62×51",
        "caliber762x54r": "7.62×54R",
        "caliber762x35": "7.62×35",
        "caliber9x19para": "9×19",
        "caliber9x18pm": "9×18",
        "caliber9x39": "9×39",
        "caliber46x30": "4.6×30",
        "caliber57x28": "5.7×28",
        "caliber127x55": "12.7×55",
        "caliber23x75": "23×75",
        "caliber40x46": "40×46",
        "caliber86x70": "8.6×70",
        "caliber68x51": "6.8×51",
        "caliber366tkm": ".366 TKM",
        "caliber338lm": ".338 LM",
        "caliber300blk": ".300 BLK",
        "caliber12g": "12 gauge",
        "caliber20g": "20 gauge",
    }
    if key in aliases:
        return aliases[key]
    # Already human-readable values such as "5.56x45" or "7.62 x 39".
    match = re.search(r"(\d{2,3})\s*x\s*(\d{2,3})", raw, re.I)
    if match:
        first, second = int(match.group(1)), int(match.group(2))
        if first >= 100:
            first_text = f"{first // 100}.{first % 100:02d}"
        else:
            first_text = str(first)
        return f"{first_text}×{second}"
    cleaned = re.sub(r"^caliber", "", raw, flags=re.I)
    return cleaned.replace("x", "×").replace("X", "×").strip() or None


def normalized_json_item_index(raw_items, item_translations=None, raw_traders=None, trader_translations=None):
    """Normalize the current Tarkov.dev static JSON API item feed.

    Unlike retired GraphQL, JSON items are stored under data.items, names are
    translation keys/placeholders, and trader buy-back offers are sellToTrader
    records containing trader IDs rather than named sellFor records.
    """
    translations = _translation_dictionary(item_translations)
    trader_slugs, trader_labels = _trader_directory(raw_traders, trader_translations)
    indexed = {}
    for key, raw in records_by_id(raw_items):
        item_id = str(raw.get("id") or key)
        if not item_id or item_id in ("items", "traders", "categories"):
            continue

        types = raw.get("types") if isinstance(raw.get("types"), list) else []
        types = [str(value) for value in types if isinstance(value, str)]

        normalized_name = raw.get("normalizedName") or ""
        name = _json_item_name(
            raw.get("name"), item_id, normalized_name, raw.get("wikiLink"), translations
        )
        short_name = _json_item_name(
            raw.get("shortName"), item_id, normalized_name, None, translations
        )
        if not short_name or short_name == _humanize_item_slug(normalized_name):
            short_name = compact_item_short_name(normalized_name, types, name) or name

        categories = raw.get("categories") if isinstance(raw.get("categories"), list) else []
        handbook_categories = raw.get("handbookCategories") if isinstance(raw.get("handbookCategories"), list) else []

        sell_for = []
        offers = raw.get("sellToTrader") or []
        if isinstance(offers, list):
            for offer in offers:
                if not isinstance(offer, dict):
                    continue
                trader_id = offer.get("trader")
                if isinstance(trader_id, dict):
                    trader_id = trader_id.get("id") or trader_id.get("trader_id")
                trader_id = str(trader_id or "")
                price_rub = _positive_number(offer.get("priceRUB"))
                if price_rub is None:
                    continue
                source = trader_slugs.get(trader_id, "")
                if not source:
                    # Preserve the ID for diagnostics, but do not mistake it for a trader name.
                    source = trader_id
                sell_for.append({
                    "source": source,
                    "trader": trader_labels.get(trader_id, TRADER_LABELS.get(source, source)),
                    "priceRUB": price_rub,
                    "currency": "RUB",
                    "minTraderLevel": offer.get("minTraderLevel") or offer.get("traderLevel"),
                    "taskUnlock": offer.get("taskUnlock"),
                })

        indexed[item_id] = {
            "id": item_id,
            "name": name,
            "shortName": short_name,
            "normalizedName": normalized_name,
            "wikiLink": raw.get("wikiLink"),
            "types": types,
            "category": type_label(next((x for x in types if x not in {"any", "noFlea", "markedOnly", "preset", "wearable"}), "Other")),
            "categories": categories,
            "handbookCategories": handbook_categories,
            "categoryPath": [],
            "avg24hPrice": raw.get("avg24hPrice"),
            "lastLowPrice": raw.get("lastLowPrice"),
            "low24hPrice": raw.get("low24hPrice"),
            "high24hPrice": raw.get("high24hPrice"),
            "basePrice": raw.get("basePrice"),
            "sellFor": sell_for,
            "sellToTrader": raw.get("sellToTrader") or [],
            "baseImageLink": raw.get("baseImageLink") or raw.get("iconLink") or raw.get("gridImageLink"),
            "bsgCategoryId": raw.get("bsgCategoryId"),
            "properties": raw.get("properties") if isinstance(raw.get("properties"), dict) else {},
            "caliber": extract_item_caliber(raw),
            "caliberLabel": format_caliber(extract_item_caliber(raw)),
        }
    return indexed


def _map_key_from_reference(value, map_aliases=None):
    """Resolve Tarkov.dev map objects/IDs to the same canonical key as the live raid."""
    candidates = []
    if isinstance(value, dict):
        candidates.extend([
            value.get("normalizedName"), value.get("name"), value.get("id")
        ])
    else:
        candidates.append(value)
    aliases = map_aliases if isinstance(map_aliases, dict) else {}
    for candidate in candidates:
        if candidate in (None, ""):
            continue
        raw = str(candidate).strip()
        if raw in aliases:
            return aliases[raw]
        if raw.lower() in aliases:
            return aliases[raw.lower()]
        resolved = map_key(raw)
        if resolved:
            return resolved
    return None


def build_map_aliases(map_index):
    """Build ID/name/normalized-name aliases from the cached Tarkov.dev map table."""
    aliases = {}
    if not isinstance(map_index, dict):
        return aliases
    for key, entry in map_index.items():
        if not isinstance(entry, dict):
            continue
        canonical = map_key(entry.get("normalizedName") or key)
        if not canonical:
            continue
        for candidate in (key, entry.get("id"), entry.get("name"), entry.get("normalizedName")):
            if candidate:
                value = str(candidate).strip()
                aliases[value] = canonical
                aliases[value.lower()] = canonical
    return aliases


def _normalize_position(value):
    if not isinstance(value, dict):
        return None
    try:
        x = float(value.get("x"))
        y = float(value.get("y", 0))
        z = float(value.get("z"))
    except (TypeError, ValueError):
        return None
    if not all(math.isfinite(v) for v in (x, y, z)):
        return None
    return {"x": x, "y": y, "z": z}


def _normalize_zone(zone, map_aliases=None):
    if not isinstance(zone, dict):
        return None
    position = _normalize_position(zone.get("position"))
    outline = [
        point for point in (_normalize_position(p) for p in _as_list(zone.get("outline")))
        if point is not None
    ]
    map_ref = zone.get("map")
    def signed_number(value):
        try:
            number = float(value)
            return number if math.isfinite(number) else None
        except (TypeError, ValueError):
            return None
    return {
        "id": str(zone.get("id") or ""),
        "mapKey": _map_key_from_reference(map_ref, map_aliases),
        "mapName": (
            map_ref.get("name") or map_ref.get("normalizedName") or map_ref.get("id")
            if isinstance(map_ref, dict) else str(map_ref or "")
        ),
        "position": position,
        "outline": outline,
        "top": signed_number(zone.get("top")),
        "bottom": signed_number(zone.get("bottom")),
    }


def _normalize_possible_locations(locations, map_aliases=None):
    result = []
    for location in _as_list(locations):
        if not isinstance(location, dict):
            continue
        map_ref = location.get("map")
        map_key_value = _map_key_from_reference(map_ref, map_aliases)
        map_name = (
            map_ref.get("name") or map_ref.get("normalizedName") or map_ref.get("id")
            if isinstance(map_ref, dict) else str(map_ref or "")
        )
        positions = [
            point for point in (_normalize_position(p) for p in _as_list(location.get("positions")))
            if point is not None
        ]
        if positions:
            result.append({"mapKey": map_key_value, "mapName": map_name, "positions": positions})
    return result


def normalized_task_index(raw_tasks, translations, map_aliases=None):
    indexed = {}
    translations = _translation_dictionary(translations)
    for key, task in records_by_id(raw_tasks):
        task_id = str(task.get("id") or key)
        task_name = resolve_data_name(task.get("name"), task.get("normalizedName"), task_id, translations)
        item_objectives = []
        objectives = []
        task_map = _map_key_from_reference(task.get("map"), map_aliases)

        for objective in _as_list(task.get("objectives")):
            if not isinstance(objective, dict):
                continue
            condition_id = str(objective.get("id") or "")
            objective_type = str(objective.get("type") or "Objective")
            raw_description = str(objective.get("description") or objective_type)
            objective_name = translations.get(raw_description, raw_description)
            item_refs = []
            refs = objective.get("items")
            if isinstance(refs, list):
                item_refs.extend(refs)
            elif refs:
                item_refs.append(refs)
            if objective.get("item"):
                item_refs.append(objective["item"])
            quest_item = objective.get("questItem")
            if isinstance(quest_item, dict):
                item_refs.append(quest_item)

            normalized_items = []
            for item_ref in item_refs:
                if isinstance(item_ref, str):
                    item_id = item_ref
                    item_name = item_id
                elif isinstance(item_ref, dict):
                    item_id = str(item_ref.get("id") or item_ref.get("_id") or "")
                    item_name = str(item_ref.get("shortName") or item_ref.get("name") or item_id)
                else:
                    continue
                if not item_id:
                    continue
                normalized_items.append({"id": item_id, "name": item_name})
                item_objectives.append({
                    "id": item_id,
                    "name": item_name,
                    "count": objective.get("count"),
                    "foundInRaid": objective.get("foundInRaid"),
                    "conditionId": condition_id,
                })

            maps = list(dict.fromkeys(
                key for key in (_map_key_from_reference(m, map_aliases) for m in _as_list(objective.get("maps")))
                if key
            ))
            zones = [z for z in (_normalize_zone(z, map_aliases) for z in _as_list(objective.get("zones"))) if z]
            possible_locations = _normalize_possible_locations(objective.get("possibleLocations"), map_aliases)
            inferred_maps = [
                z.get("mapKey") for z in zones if z.get("mapKey")
            ] + [
                location.get("mapKey") for location in possible_locations if location.get("mapKey")
            ]
            maps = list(dict.fromkeys(maps + inferred_maps))
            if not maps and task_map:
                maps = [task_map]

            objectives.append({
                "id": condition_id,
                "type": objective_type,
                "description": objective_name,
                "optional": bool(objective.get("optional")),
                "count": objective.get("count"),
                "foundInRaid": objective.get("foundInRaid"),
                "maps": maps,
                "zones": zones,
                "possibleLocations": possible_locations,
                "items": normalized_items,
                "zoneNames": [str(x) for x in _as_list(objective.get("zoneNames")) if x],
                "exitName": objective.get("exitName"),
                "exitStatus": objective.get("exitStatus") or [],
                "distance": objective.get("distance"),
                "targetNames": objective.get("targetNames") or [],
                "shotType": objective.get("shotType"),
                "bodyParts": objective.get("bodyParts") or [],
                "timeFromHour": objective.get("timeFromHour"),
                "timeUntilHour": objective.get("timeUntilHour"),
            })

        indexed[task_id] = {
            "id": task_id,
            "tarkovDataId": task.get("tarkovDataId"),
            "name": task_name,
            "normalizedName": task.get("normalizedName") or "",
            "mapKey": task_map,
            "items": item_objectives,
            "objectives": objectives,
            "wikiLink": task.get("wikiLink"),
        }
    return indexed


def normalized_map_index(raw_maps, translations=None):
    translations = _translation_dictionary(translations)
    if isinstance(raw_maps, dict) and "maps" in raw_maps:
        raw_maps = raw_maps["maps"]
    indexed = {}
    for key, raw in records_by_id(raw_maps):
        normalized = str(raw.get("normalizedName") or key or raw.get("name") or "").strip().lower()
        map_id = str(raw.get("id") or key)
        map_key_value = map_key(normalized or map_id)
        if not map_key_value:
            continue
        name = resolve_data_name(raw.get("name"), normalized, map_id, translations)

        def normalize_locations(source, kind):
            output = []
            for entry in _as_list(source):
                if not isinstance(entry, dict):
                    continue
                position = _normalize_position(entry.get("position") or entry)
                outline = [
                    point for point in (_normalize_position(p) for p in _as_list(entry.get("outline")))
                    if point is not None
                ]
                if not position and not outline:
                    continue
                output.append({
                    "id": str(entry.get("id") or ""),
                    "name": str(
                        translations.get(str(entry.get("name") or ""), entry.get("name"))
                        or entry.get("normalizedName") or entry.get("id") or kind
                    ),
                    "kind": kind,
                    "faction": entry.get("faction"),
                    "position": position,
                    "outline": outline,
                    "top": entry.get("top"),
                    "bottom": entry.get("bottom"),
                    "description": entry.get("description"),
                    "conditions": entry.get("conditions"),
                    "transferItem": entry.get("transferItem"),
                })
            return output

        indexed[map_key_value] = {
            "id": map_id,
            "name": name,
            "normalizedName": normalized,
            "extracts": normalize_locations(raw.get("extracts"), "extract"),
            "transits": normalize_locations(raw.get("transits"), "transit"),
            "switches": normalize_locations(raw.get("switches"), "switch"),
            "hazards": normalize_locations(raw.get("hazards"), "hazard"),
            "spawns": normalize_locations(raw.get("spawns"), "spawn"),
        }
    return indexed


def normalized_hideout_index(raw_hideout, translations=None):
    translations = _translation_dictionary(translations)
    if isinstance(raw_hideout, dict):
        for key in ("hideout", "hideoutStations", "stations"):
            if key in raw_hideout:
                raw_hideout = raw_hideout[key]
                break
    indexed = {}
    for key, station in records_by_id(raw_hideout):
        station_id = str(station.get("id") or key)
        normalized = str(station.get("normalizedName") or "").strip().lower()
        station_name = resolve_data_name(station.get("name"), normalized, station_id, translations)
        levels = []
        for raw_level in _as_list(station.get("levels")):
            if not isinstance(raw_level, dict):
                continue
            requirements = []
            for requirement in _as_list(raw_level.get("itemRequirements")):
                if not isinstance(requirement, dict):
                    continue
                item = requirement.get("item")
                if isinstance(item, dict):
                    item_id = str(item.get("id") or requirement.get("itemId") or "")
                    item_name = str(item.get("shortName") or item.get("name") or item_id)
                else:
                    item_id = str(requirement.get("itemId") or item or "")
                    item_name = str(requirement.get("name") or item_id)
                if not item_id:
                    continue
                count = requirement.get("count", requirement.get("quantity", 1))
                try:
                    count = float(count or 1)
                except (TypeError, ValueError):
                    count = 1
                requirements.append({"id": item_id, "name": item_name, "count": count})
            levels.append({
                "level": int(raw_level.get("level") or 0),
                "itemRequirements": requirements,
                "stationLevelRequirements": raw_level.get("stationLevelRequirements") or [],
            })
        indexed[station_id] = {
            "id": station_id,
            "name": station_name,
            "normalizedName": normalized,
            "tarkovDataId": station.get("tarkovDataId"),
            "levels": levels,
        }
    return indexed

def configured_game_dir() -> Path | None:
    config = read_json(CONFIG_FILE, {})
    value = config.get("gameDir") if isinstance(config, dict) else None
    if not value:
        return None
    try:
        path = Path(value).expanduser().resolve()
        return path if path.is_dir() else None
    except OSError:
        return None


def find_local_template(game_dir: Path | None, filename: str) -> Path | None:
    if game_dir is None:
        return None
    candidates = [
        game_dir / "SPT_Data" / "Server" / "database" / "templates" / filename,
        game_dir / "SPT_Data" / "database" / "templates" / filename,
        game_dir / "SPT_Data" / "Server" / "database" / filename,
    ]
    for path in candidates:
        if path.is_file():
            return path
    return None


def _as_list(value):
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        return list(value.values())
    return []


def load_local_tasks() -> tuple[dict, str | None]:
    game_dir = configured_game_dir()
    path = find_local_template(game_dir, "quests.json")
    if path is None:
        return {}, None
    raw = read_json(path, {})
    if isinstance(raw, dict) and isinstance(raw.get("quests"), dict):
        raw = raw["quests"]
    if not isinstance(raw, dict):
        return {}, str(path)

    indexed = {}
    for key, quest in raw.items():
        if not isinstance(quest, dict):
            continue
        quest_id = str(quest.get("_id") or key)
        quest_name = quest.get("QuestName") or quest.get("questName") or quest.get("name") or quest_id
        groups = quest.get("conditions") or quest.get("Conditions") or {}
        if not isinstance(groups, dict):
            groups = {}
        finish = groups.get("AvailableForFinish") or groups.get("availableForFinish") or []
        item_objectives = []
        for condition in _as_list(finish):
            if not isinstance(condition, dict):
                continue
            props = condition.get("_props") or condition.get("props") or {}
            if not isinstance(props, dict):
                props = {}
            condition_type = str(condition.get("conditionType") or condition.get("_parent") or condition.get("type") or "")
            target = condition.get("target") or props.get("target") or condition.get("items") or props.get("items")
            if isinstance(target, str):
                targets = [target]
            elif isinstance(target, list):
                targets = target
            else:
                targets = []
            if not targets or (condition_type and condition_type.lower() not in {"handoveritem", "finditem", "taskobjectiveitem"}):
                continue
            condition_id = str(condition.get("id") or condition.get("_id") or props.get("id") or "")
            count = condition.get("value") or props.get("value") or condition.get("count") or props.get("count")
            for item_id in targets:
                if isinstance(item_id, dict):
                    item_id = item_id.get("id") or item_id.get("_id")
                if not item_id:
                    continue
                item_objectives.append({
                    "id": str(item_id),
                    "name": str(item_id),
                    "count": count,
                    "conditionId": condition_id,
                    "foundInRaid": bool(condition.get("onlyFoundInRaid") or props.get("onlyFoundInRaid")),
                })
        indexed[quest_id] = {"name": str(quest_name), "items": item_objectives}
    return indexed, str(path)


def load_local_items() -> tuple[dict, str | None]:
    game_dir = configured_game_dir()
    path = find_local_template(game_dir, "items.json")
    if path is None:
        return {}, None
    raw = read_json(path, {})
    if not isinstance(raw, dict):
        return {}, str(path)

    handbook_path = find_local_template(game_dir, "handbook.json")
    handbook = read_json(handbook_path, {}) if handbook_path else {}
    if not isinstance(handbook, dict):
        handbook = {}
    categories = {str(c.get("Id")): c for c in _as_list(handbook.get("Categories")) if isinstance(c, dict) and c.get("Id")}
    handbook_items = {str(i.get("Id")): i for i in _as_list(handbook.get("Items")) if isinstance(i, dict) and i.get("Id")}

    indexed = {}
    for key, template in raw.items():
        if not isinstance(template, dict):
            continue
        item_id = str(template.get("_id") or key)
        props = template.get("_props") or {}
        if not isinstance(props, dict):
            props = {}
        handbook_item = handbook_items.get(item_id, {})
        parent_id = str(handbook_item.get("ParentId") or template.get("_parent") or "")
        category_names = []
        seen = set()
        while parent_id and parent_id not in seen and parent_id in categories:
            seen.add(parent_id)
            category = categories[parent_id]
            name = str(category.get("Name") or "")
            if name:
                category_names.append(name)
            parent_id = str(category.get("ParentId") or "")
        words = " ".join(category_names).lower()
        inferred_types = []
        for token, type_name in (("ammo", "ammo"), ("ammunition", "ammo"), ("key", "key"), ("medical", "meds"), ("meds", "meds"), ("weapon", "weapon"), ("food", "food"), ("drink", "drink"), ("valuable", "valuable"), ("barter", "barter")):
            if token in words and type_name not in inferred_types:
                inferred_types.append(type_name)
        short_name = props.get("ShortName") or template.get("_name") or item_id
        name = template.get("_name") or short_name or item_id
        price = handbook_item.get("Price") or props.get("HandbookPrice")
        indexed[item_id] = {
            "id": item_id,
            "name": str(name),
            "shortName": str(short_name),
            "types": inferred_types,
            "categories": [{"name": x} for x in category_names],
            "basePrice": price,
        }
    return indexed, str(path)


def sync_progression_data():
    # Maps are normalized first so task-zone map IDs can be resolved even when
    # the API returns only an opaque map ID inside TaskZone.map.
    datasets = [
        ("maps", MAP_DATA_FILE, normalized_map_index, 40_000_000),
        ("tasks", TASKS_FILE, normalized_task_index, 40_000_000),
        ("hideout", HIDEOUT_FILE, normalized_hideout_index, 20_000_000),
    ]
    for endpoint, target, normalizer, limit in datasets:
        try:
            payload = json_endpoint(f"regular/{endpoint}", limit=limit)
            raw = extract_json_dataset(payload, endpoint)
            try:
                translations = json_endpoint(f"regular/{endpoint}_ru", limit=20_000_000)
            except Exception as translation_error:
                print(f"{endpoint} Russian translations unavailable ({translation_error}); using source names")
                translations = {}
            if endpoint == "tasks":
                map_aliases = build_map_aliases(read_json(MAP_DATA_FILE, {}))
                indexed = normalizer(raw, translations, map_aliases)
            else:
                indexed = normalizer(raw, translations)
            if not indexed:
                raise ValueError(f"{endpoint} endpoint returned no usable records")
            atomic(target, json.dumps(indexed, ensure_ascii=False).encode("utf-8"))
            if endpoint == "tasks":
                zone_count = sum(len(obj.get("zones") or []) for task in indexed.values() for obj in task.get("objectives", []))
                location_count = sum(sum(len(loc.get("positions") or []) for loc in obj.get("possibleLocations") or []) for task in indexed.values() for obj in task.get("objectives", []))
                print(f"Tasks: {len(indexed)} quests | {zone_count} quest zones | {location_count} possible locations")
            else:
                print(f"{endpoint.capitalize()}: {len(indexed)} records")
        except Exception as exc:
            cached = read_json(target, {})
            print(f"{endpoint.capitalize()} sync failed ({exc}); keeping cached data ({len(cached) if isinstance(cached, dict) else 0} records)")


def sync():
    print("SPT Web Radar data sync (Tarkov.dev JSON API)")
    # Retry previously unavailable thumbnails after the next explicit sync.
    for marker in ICON_DIR.glob("*.missing"):
        try:
            marker.unlink()
        except OSError:
            pass

    local_items, local_items_path = load_local_items()
    try:
        item_payload = json_endpoint("regular/items", limit=150_000_000)
        raw_items = extract_json_dataset(item_payload, "items")
        try:
            item_translations = json_endpoint("regular/items_ru", limit=30_000_000)
        except Exception as translation_error:
            print(f"Russian item translations unavailable ({translation_error}); wiki/slug names will be used")
            item_translations = {}

        try:
            trader_payload = json_endpoint("regular/traders", limit=15_000_000)
            raw_traders = extract_json_dataset(trader_payload, "traders")
        except Exception as trader_error:
            print(f"Trader table unavailable ({trader_error}); item prices will omit trader names")
            raw_traders = {}

        indexed = normalized_json_item_index(raw_items, item_translations, raw_traders)
        if len(indexed) < 1000:
            raise ValueError(
                f"Only {len(indexed)} item records were parsed; expected at least 1000. "
                "The old/partial cache will be preserved."
            )

        for item_id, local_item in local_items.items():
            if item_id not in indexed:
                indexed[item_id] = local_item
            else:
                for field in ("name", "shortName", "basePrice"):
                    if not indexed[item_id].get(field) and local_item.get(field):
                        indexed[item_id][field] = local_item[field]
                if local_item.get("categories"):
                    indexed[item_id]["localHandbookCategories"] = local_item["categories"]
                if local_item.get("types"):
                    indexed[item_id]["types"] = list(dict.fromkeys(
                        list(indexed[item_id].get("types") or []) + list(local_item["types"])
                    ))

        catalog = write_item_catalog(indexed)
        atomic(ITEMS_FILE, json.dumps(indexed, ensure_ascii=False).encode("utf-8"))
        group_counts = {}
        for item in catalog.values():
            group = item.get("group", "other")
            group_counts[group] = group_counts.get(group, 0) + 1
        print(f"Items: {len(indexed)} from Tarkov.dev JSON API")
        print(f"Item table: {len(catalog)} rows | categories: {group_counts}")
        print(f"CSV table: {CATALOG_CSV_FILE}")
        if len(indexed) < 4000:
            print("WARNING: item count is lower than the usual full catalogue; check the API response.")
    except Exception as exc:
        if local_items:
            catalog = write_item_catalog(local_items)
            atomic(ITEMS_FILE, json.dumps(local_items, ensure_ascii=False).encode("utf-8"))
            print(f"Remote item catalogue failed ({exc}); using {len(catalog)} local SPT items from {local_items_path}")
        else:
            print(f"Item catalogue failed: {exc}")
            cached_items = read_json(ITEMS_FILE, {})
            cached_catalog = read_json(CATALOG_FILE, {})
            cached_count = max(
                len(cached_items) if isinstance(cached_items, dict) else 0,
                len(cached_catalog) if isinstance(cached_catalog, dict) else 0,
            )
            if cached_count < 1000:
                for cache_file in (ITEMS_FILE, CATALOG_FILE, CATALOG_CSV_FILE):
                    try:
                        cache_file.unlink()
                    except FileNotFoundError:
                        pass
                    except OSError:
                        pass
                print(f"Removed incomplete pre-hotfix cache ({cached_count} rows); it must not masquerade as a full catalogue.")
            else:
                print(f"No new item data was written; previous valid cache ({cached_count} rows) has been preserved.")

    sync_progression_data()


def map_key(name: str) -> str:
    raw = str(name or "unknown").strip().lower()
    if raw in ALIASES:
        return ALIASES[raw]
    # API and SPT sometimes use display names ("The Lab", "Ground Zero")
    # while the SVG catalogue uses kebab-case normalized names.
    slug = re.sub(r"[^a-z0-9]+", "-", raw).strip("-")
    return ALIASES.get(slug, slug)


def map_svg_path(key: str) -> Path | None:
    if not key or any(ch not in "abcdefghijklmnopqrstuvwxyz0123456789-_" for ch in key.lower()):
        return None
    entry = MAPS.get(key.lower())
    if not entry:
        return None
    candidate = MAP_DIR / entry["file"]
    return candidate if candidate.is_file() else None


def svg_viewbox(path: Path) -> list[float]:
    import xml.etree.ElementTree as ET
    root = ET.parse(path).getroot()
    raw = root.attrib.get("viewBox", "0 0 600 500")
    values = [float(part) for part in raw.replace(",", " ").split()]
    if len(values) != 4 or values[2] <= 0 or values[3] <= 0:
        raise ValueError(f"Invalid SVG viewBox in {path.name}")
    return values


def world_to_svg(entry: dict, x: float, z: float, viewbox: list[float]) -> list[float]:
    (x_max, z_min), (x_min, z_max) = entry["bounds"]
    width, height = viewbox[2], viewbox[3]
    rotation = int(entry.get("rotation", 180)) % 360
    if rotation == 0:
        u = (x - x_min) / (x_max - x_min)
        v = (z_max - z) / (z_max - z_min)
    elif rotation == 90:
        u = (z - z_min) / (z_max - z_min)
        v = (x_max - x) / (x_max - x_min)
    elif rotation == 180:
        u = (x_max - x) / (x_max - x_min)
        v = (z - z_min) / (z_max - z_min)
    elif rotation == 270:
        u = (z_max - z) / (z_max - z_min)
        v = (x - x_min) / (x_max - x_min)
    else:
        raise ValueError(f"Unsupported coordinate rotation: {rotation}")
    return [viewbox[0] + u * width, viewbox[1] + v * height]


_CATEGORY_RULES_CACHE = None


def category_rules():
    global _CATEGORY_RULES_CACHE
    if _CATEGORY_RULES_CACHE is None:
        loaded = read_json(CATEGORY_RULES_FILE, {})
        groups = loaded.get("groups") if isinstance(loaded, dict) else None
        _CATEGORY_RULES_CACHE = groups if isinstance(groups, list) else []
    return _CATEGORY_RULES_CACHE


def classify_item(types, categories, price=None, quest_required=False, handbook_categories=None):
    if isinstance(types, str):
        types = [types]
    type_set = {str(x).replace("_", "").lower() for x in (types or [])}
    names = _category_names(categories) + _category_names(handbook_categories)
    category_text = " | ".join(names).lower().replace("_", " ")
    category_ids = set()
    for value in (categories or []) + (handbook_categories or []):
        if isinstance(value, dict):
            category_id = value.get("id")
        else:
            category_id = value
        if isinstance(category_id, str) and category_id.strip():
            category_ids.add(category_id.strip())
    rules = category_rules()

    # Handbook category IDs are more specific than the broad ItemType.
    # This keeps Valuables separate from the general Barter group.
    for rule in sorted(rules, key=lambda x: int(x.get("priority", 999))):
        rule_ids = {str(x) for x in rule.get("categoryIds", [])}
        keyword_match = rule.get("id") == "valuables" and any(
            str(word).lower() in category_text for word in rule.get("keywords", [])
        )
        if category_ids.intersection(rule_ids) or keyword_match:
            return rule.get("id", "other")

    # ItemType values are authoritative.
    for rule in sorted(rules, key=lambda x: int(x.get("priority", 999))):
        group_id = rule.get("id")
        rule_types = {str(x).replace("_", "").lower() for x in rule.get("types", [])}
        if rule_types and type_set.intersection(rule_types):
            return group_id

    # Use full handbook/category ancestry if an item has no recognized ItemType.
    for rule in sorted(rules, key=lambda x: int(x.get("priority", 999))):
        group_id = rule.get("id")
        if group_id in ("other", "barter", "valuables"):
            continue
        if any(str(word).lower() in category_text for word in rule.get("keywords", [])):
            return group_id

    if "barter" in type_set or any(x in category_text for x in ("barter", "бартер")):
        return "barter"
    return "other"


TRADER_LABELS = {
    "prapor": "Прапор", "therapist": "Терапевт", "fence": "Барахольщик",
    "skier": "Скупщик", "peacekeeper": "Миротворец", "mechanic": "Механик",
    "ragman": "Барахолка", "jaeger": "Егерь", "ref": "Ref",
    "fleamarket": "Барахолка",
}


def _positive_number(value):
    try:
        number = float(value)
        return int(round(number)) if math.isfinite(number) and number > 0 else None
    except (TypeError, ValueError):
        return None


def normalize_item_prices(info):
    market_price = _positive_number(info.get("avg24hPrice")) or _positive_number(info.get("lastLowPrice"))
    base_price = _positive_number(info.get("basePrice"))
    trader_prices = []
    flea_offer_prices = []
    offers = info.get("sellFor") or info.get("traderPrices") or []
    if not isinstance(offers, list):
        offers = []
    for offer in offers:
        if not isinstance(offer, dict):
            continue
        source = offer.get("source") or offer.get("trader") or offer.get("vendor") or ""
        if isinstance(source, dict):
            source = source.get("normalizedName") or source.get("name") or source.get("trader") or ""
        source_key = re.sub(r"[^a-z]", "", str(source).lower())
        currency = str(offer.get("currency") or "RUB").upper()
        price_rub = _positive_number(offer.get("priceRUB"))
        if price_rub is None and currency in ("RUB", "RUR"):
            price_rub = _positive_number(offer.get("price"))
        if price_rub is None:
            continue
        if source_key in ("fleamarket", "flea", "market"):
            flea_offer_prices.append(price_rub)
            continue
        if not source_key:
            continue
        trader_prices.append({
            "source": source_key,
            "trader": TRADER_LABELS.get(source_key, str(source)),
            "priceRUB": price_rub,
            "currency": currency,
            "minTraderLevel": offer.get("minTraderLevel") or offer.get("traderLevel"),
            "taskUnlock": offer.get("taskUnlock"),
        })
    if market_price is None and flea_offer_prices:
        market_price = max(flea_offer_prices)
    trader_prices.sort(key=lambda x: x["priceRUB"], reverse=True)
    best_trader = trader_prices[0] if trader_prices else None
    best_trader_price = best_trader["priceRUB"] if best_trader else None

    candidates = []
    if market_price:
        candidates.append((market_price, "Барахолка"))
    if best_trader_price:
        candidates.append((best_trader_price, best_trader["trader"]))
    if candidates:
        display_price, display_source = max(candidates, key=lambda x: x[0])
    elif base_price:
        display_price, display_source = base_price, "Базовая цена SPT"
    else:
        display_price, display_source = None, None
    return {
        "marketPrice": market_price,
        "bestTraderPrice": best_trader_price,
        "traderPrices": trader_prices,
        "price": display_price,
        "priceSource": display_source,
        "basePrice": base_price,
    }


# Normalize common handbook aliases (local and remote catalogues may differ).
BARTER_SUBCATEGORIES = (
    ("Стройматериалы", ("building materials", "construction materials", "строительные материалы", "стройматериал")),
    ("Электроника", ("electronics", "electronic", "электроник", "электрон")),
    ("Инструменты", ("tools", "инструмент")),
    ("Бытовые товары", ("household materials", "household goods", "household", "бытов", "хозтовар")),
    ("Горючее и химия", ("flammable materials", "flammable", "fuel", "chemical", "горюч", "топливо", "химия")),
    ("Медицинские материалы", ("medical supplies", "medical materials", "медицинские материалы")),
    ("Энергетические элементы", ("energy elements", "energy", "batteries", "battery", "элементы питания", "энергетические элементы")),
    ("Прочие материалы", ("other barter items", "other materials", "other", "прочие", "другое")),
)


def item_subcategory(group, category_path, group_label):
    def canonical(value):
        return re.sub(r"[^\w]+", " ", str(value).casefold().replace("_", " ")).strip()

    names = [(name, canonical(name)) for name in category_path]
    if group == "barter":
        for label, aliases in BARTER_SUBCATEGORIES:
            if any(alias in normalized for _, normalized in names for alias in aliases):
                return label
    rule = next((x for x in category_rules() if x.get("id") == group), {})
    broad = {canonical(x) for x in [group, group_label, *rule.get("types", []), *rule.get("keywords", [])]}
    broad.update({"items", "item", "предметы", "barter items", "предметы обмена", "root"})
    for name, normalized in names:
        if normalized and normalized not in broad:
            return name
    return "Без подкатегории"


def normalize_catalog_item(info):
    info = dict(info)
    types = info.get("types") or []
    categories = info.get("categories") or []
    handbook_categories = []
    for values in (info.get("handbookCategories"), info.get("localHandbookCategories")):
        if isinstance(values, list):
            handbook_categories.extend(values)
    if not handbook_categories and info.get("categoryPath"):
        handbook_categories = info.get("categoryPath")
    info["group"] = classify_item(types, categories, None, False, handbook_categories)
    group_rule = next((x for x in category_rules() if x.get("id") == info["group"]), {})
    info["groupLabel"] = group_rule.get("label", "Прочее")
    category_path = list(dict.fromkeys(_category_names(handbook_categories) + _category_names(categories)))
    category_path = [
        value for value in category_path
        if not (len(value) >= 20 and all(char in "0123456789abcdefABCDEF" for char in value))
    ]
    info["categoryPath"] = category_path
    info["subcategory"] = item_subcategory(info["group"], category_path, info["groupLabel"])
    info["caliber"] = info.get("caliber") or extract_item_caliber(info)
    info["caliberLabel"] = info.get("caliberLabel") or format_caliber(info.get("caliber"))
    info.update(normalize_item_prices(info))
    return info


def build_item_catalog(items):
    return {str(item_id): normalize_catalog_item(info) for item_id, info in (items or {}).items() if isinstance(info, dict)}


def write_item_catalog(items):
    catalog = build_item_catalog(items)
    atomic(CATALOG_FILE, json.dumps(catalog, ensure_ascii=False).encode("utf-8"))
    fields = ["id", "name", "shortName", "caliber", "caliberLabel", "group", "groupLabel", "subcategory", "types",
              "marketPrice", "bestTraderPrice", "price", "priceSource", "basePrice", "traderPrices"]
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    for item_id, item in catalog.items():
        writer.writerow({
            "id": item_id, "name": item.get("name", ""), "shortName": item.get("shortName", ""),
            "caliber": item.get("caliber", ""), "caliberLabel": item.get("caliberLabel", ""),
            "group": item.get("group", "other"), "groupLabel": item.get("groupLabel", "Прочее"),
            "subcategory": item.get("subcategory", ""), "types": "|".join(item.get("types") or []),
            "marketPrice": item.get("marketPrice") or "", "bestTraderPrice": item.get("bestTraderPrice") or "",
            "price": item.get("price") or "", "priceSource": item.get("priceSource") or "",
            "basePrice": item.get("basePrice") or "",
            "traderPrices": json.dumps(item.get("traderPrices") or [], ensure_ascii=False),
        })
    atomic(CATALOG_CSV_FILE, output.getvalue().encode("utf-8-sig"))
    return catalog


def _profile_hideout_level(station, profile_levels):
    if not isinstance(profile_levels, dict):
        return None
    candidates = [
        station.get("id"),
        station.get("tarkovDataId"),
        station.get("normalizedName"),
        station.get("name"),
    ]
    normalized_levels = {str(k).strip().lower(): v for k, v in profile_levels.items()}
    for candidate in candidates:
        if candidate is None:
            continue
        key = str(candidate).strip().lower()
        if key in normalized_levels:
            try:
                return max(0, int(normalized_levels[key]))
            except (TypeError, ValueError):
                continue
    return None


def _hideout_requirements(profile_levels, hideout):
    required = {}
    matched_stations = 0
    if not isinstance(profile_levels, dict) or not isinstance(hideout, dict):
        return required, 0
    for station in hideout.values():
        if not isinstance(station, dict):
            continue
        current_level = _profile_hideout_level(station, profile_levels)
        if current_level is None:
            continue
        matched_stations += 1
        next_level = current_level + 1
        target = next(
            (level for level in station.get("levels", []) if int(level.get("level") or 0) == next_level),
            None,
        )
        if not target:
            continue
        for requirement in target.get("itemRequirements", []):
            item_id = str(requirement.get("id") or "")
            if not item_id:
                continue
            required.setdefault(item_id, []).append({
                "station": station.get("name") or station.get("normalizedName") or "Hideout",
                "level": next_level,
                "count": requirement.get("count", 1),
            })
    return required, matched_stations


def enrich(state, items, tasks, map_data=None, hideout=None):
    if not state.get("active"):
        return state
    state = dict(state)
    state["map"] = map_key(state.get("map", "unknown"))
    map_data = map_data if isinstance(map_data, dict) else {}
    hideout = hideout if isinstance(hideout, dict) else {}
    tasks = tasks if isinstance(tasks, dict) else {}
    map_aliases = build_map_aliases(map_data)

    def resolve_task_map(value):
        if not value:
            return None
        raw = str(value).strip()
        return map_aliases.get(raw) or map_aliases.get(raw.lower()) or map_key(raw)

    # Repair older task caches at runtime too; this avoids requiring a clean
    # reinstall when a previous sync stored a display name or opaque map ID.
    task_lookup = {}
    for task_key, task_value in tasks.items():
        if not isinstance(task_value, dict):
            continue
        for identity in (task_key, task_value.get("id"), task_value.get("tarkovDataId"), task_value.get("normalizedName")):
            if identity:
                task_lookup[str(identity).lower()] = task_value
        task_value["mapKey"] = resolve_task_map(task_value.get("mapKey"))
        for objective_value in task_value.get("objectives", []):
            if not isinstance(objective_value, dict):
                continue
            objective_maps = [
                key for key in (resolve_task_map(value) for value in (objective_value.get("maps") or [])) if key
            ]
            for zone_value in objective_value.get("zones", []):
                if isinstance(zone_value, dict):
                    zone_value["mapKey"] = resolve_task_map(zone_value.get("mapName") or zone_value.get("mapKey"))
                    if zone_value.get("mapKey"):
                        objective_maps.append(zone_value["mapKey"])
            for location_value in objective_value.get("possibleLocations", []):
                if isinstance(location_value, dict):
                    location_value["mapKey"] = resolve_task_map(location_value.get("mapName") or location_value.get("mapKey"))
                    if location_value.get("mapKey"):
                        objective_maps.append(location_value["mapKey"])
            if not objective_maps and task_value.get("mapKey"):
                objective_maps.append(task_value["mapKey"])
            objective_value["maps"] = list(dict.fromkeys(objective_maps))

    active_quests = state.get("activeQuests") or []
    active_by_id = {}
    if active_quests:
        for active_quest in active_quests:
            if isinstance(active_quest, dict) and active_quest.get("id"):
                active_by_id[str(active_quest["id"])] = {
                    str(x) for x in (active_quest.get("completedConditionIds") or [])
                }
    else:
        active_by_id = {str(x): set() for x in (state.get("questIds") or [])}

    required = {}
    active_names = []
    active_objectives = []
    for quest_id, completed_conditions in active_by_id.items():
        task = tasks.get(quest_id) or task_lookup.get(str(quest_id).lower())
        if not task:
            continue
        quest_name = task.get("name", "Quest")
        active_names.append(quest_name)
        for item in task.get("items", []):
            condition_id = str(item.get("conditionId") or "")
            if condition_id and condition_id in completed_conditions:
                continue
            required.setdefault(str(item.get("id")), []).append(quest_name)

        for objective in task.get("objectives", []):
            if not isinstance(objective, dict):
                continue
            condition_id = str(objective.get("id") or "")
            if condition_id and condition_id in completed_conditions:
                continue
            zones = objective.get("zones") or []
            possible = objective.get("possibleLocations") or []
            map_keys = list(objective.get("maps") or [])
            if not map_keys:
                map_keys = list(dict.fromkeys(
                    [z.get("mapKey") for z in zones if z.get("mapKey")] +
                    [loc.get("mapKey") for loc in possible if loc.get("mapKey")]
                ))
            if not map_keys and task.get("mapKey"):
                map_keys = [task["mapKey"]]
            if map_keys and state["map"] not in map_keys:
                continue
            active_objectives.append({
                "id": condition_id,
                "taskId": quest_id,
                "taskName": quest_name,
                "type": objective.get("type") or "Objective",
                "description": objective.get("description") or objective.get("type") or quest_name,
                "optional": bool(objective.get("optional")),
                "count": objective.get("count"),
                "maps": map_keys,
                "zones": zones,
                "possibleLocations": possible,
                "zoneNames": objective.get("zoneNames") or [],
                "exitName": objective.get("exitName"),
                "exitStatus": objective.get("exitStatus") or [],
                "distance": objective.get("distance"),
                "targetNames": objective.get("targetNames") or [],
                "shotType": objective.get("shotType"),
                "bodyParts": objective.get("bodyParts") or [],
                "timeFromHour": objective.get("timeFromHour"),
                "timeUntilHour": objective.get("timeUntilHour"),
            })

    hideout_required, matched_stations = _hideout_requirements(
        state.get("hideoutLevels") or {}, hideout
    )
    out = []
    for raw in state.get("loot", []):
        if not isinstance(raw, dict):
            continue
        item_id = str(raw.get("id", ""))
        info = items.get(item_id, {})
        normalized_info = normalize_catalog_item(info) if info else {}
        cats = normalized_info.get("categoryPath") or (
            [normalized_info.get("groupLabel")] if normalized_info.get("groupLabel") else []
        )
        types = normalized_info.get("types") or []
        quest_names = required.get(item_id, [])
        hideout_reasons = hideout_required.get(item_id, [])
        row = dict(raw)
        short_name = normalized_info.get("shortName") or raw.get("shortName") or normalized_info.get("name") or raw.get("name") or item_id or "Unknown item"
        full_name = normalized_info.get("name") or raw.get("fullName") or raw.get("name") or short_name
        caliber = normalized_info.get("caliber") or raw.get("caliber")
        caliber_label = normalized_info.get("caliberLabel") or raw.get("caliberLabel") or format_caliber(caliber)
        row.update({
            "name": short_name,
            "shortName": short_name,
            "fullName": full_name,
            "caliber": caliber,
            "caliberLabel": caliber_label,
            "category": ", ".join(cats) or raw.get("category", "Unknown"),
            "categories": cats,
            "types": types,
            "price": (normalized_info.get("price") if normalized_info.get("price") is not None else raw.get("price")) if normalized_info else raw.get("price"),
            "marketPrice": normalized_info.get("marketPrice"),
            "bestTraderPrice": normalized_info.get("bestTraderPrice"),
            "traderPrices": normalized_info.get("traderPrices") or [],
            "priceSource": normalized_info.get("priceSource"),
            "basePrice": normalized_info.get("basePrice"),
            "questRequired": bool(quest_names),
            "questNames": quest_names,
            "hideoutRequired": bool(hideout_reasons),
            "hideoutRequirements": hideout_reasons,
            "group": normalized_info.get("group") or classify_item(types, cats),
            "groupLabel": normalized_info.get("groupLabel", "Прочее"),
            "subcategory": normalized_info.get("subcategory", ""),
            "iconUrl": f"/api/item-icon/{urllib.parse.quote(item_id, safe='')}" if item_id else None,
        })
        out.append(row)

    map_entry = map_data.get(state["map"], {}) if isinstance(map_data, dict) else {}
    state["loot"] = out
    state["extracts"] = map_entry.get("extracts") or []
    state["transits"] = map_entry.get("transits") or []
    state["questObjectives"] = active_objectives
    state["activeQuestCount"] = len(active_by_id)
    state["matchedQuestCount"] = len(active_names)
    state["activeQuestNames"] = active_names
    state["questDataReady"] = bool(tasks)
    state["questDiagnostics"] = {
        "map": state["map"],
        "catalogTasks": len(tasks),
        "activeIds": list(active_by_id.keys()),
        "unmatchedIds": [
            quest_id for quest_id in active_by_id
            if quest_id not in tasks and str(quest_id).lower() not in task_lookup
        ],
        "matchedTasks": len(active_names),
        "objectivesOnMap": len(active_objectives),
        "zonesOnMap": sum(len(objective.get("zones") or []) for objective in active_objectives),
        "possibleLocationsOnMap": sum(
            sum(len(location.get("positions") or []) for location in objective.get("possibleLocations") or [])
            for objective in active_objectives
        ),
        "plugin": str(state.get("questDebug") or ""),
    }
    state["hideoutDataReady"] = bool(hideout)
    state["hideoutMatchedStations"] = matched_stations
    if not hideout:
        state["hideoutStatus"] = "Данные Hideout не загружены — запусти SYNC.cmd"
    elif not state.get("hideoutLevels"):
        state["hideoutStatus"] = "Не удалось прочитать уровни модулей из профиля SPT"
    elif matched_stations == 0:
        state["hideoutStatus"] = "Уровни профиля не совпали с каталогом Hideout"
    else:
        state["hideoutStatus"] = f"Отслеживается модулей убежища: {matched_stations}"
    state["hideoutRequiredItems"] = hideout_required
    return state


def demo():
    t = time.monotonic()
    bots = []
    demo_kinds = ["pmc", "scav", "boss", "boss"]
    demo_names = ["PMC", "Scav", "Killa", "Tagilla"]
    demo_roles = ["pmc", "assault", "bossKilla", "bossTagilla"]
    for i, kind in enumerate(demo_kinds):
        a = t / 8 + i
        bots.append({
            "x": 200 + 90 * math.cos(a), "y": [0, 4.5, -2.7, 0.3][i], "z": 150 + 65 * math.sin(a),
            "dx": -math.sin(a), "dz": math.cos(a), "directionSource": "demo", "kind": kind,
            "name": demo_names[i], "role": demo_roles[i],
        })
    return {
        "active": True, "demo": True, "map": "demo",
        "player": {"x": 200, "y": 0, "z": 150, "dx": math.sin(t / 3), "dz": math.cos(t / 3), "kind": "player", "name": "You"},
        "bots": bots,
        "corpses": [
            {"x": 145, "y": 0, "z": 210, "kind": "corpse", "ownerKind": "pmc", "ownerType": "bot", "side": "Usec", "role": "pmcUSEC", "name": "Demo PMC", "profileId": "demo-pmc"},
            {"x": 310, "y": -2, "z": 90, "kind": "corpse", "ownerKind": "scav", "ownerType": "bot", "side": "Savage", "role": "assault", "name": "Demo Scav", "profileId": "demo-scav"},
            {"x": 70, "y": 0, "z": 330, "kind": "corpse", "ownerKind": "boss", "ownerType": "bot", "side": "Savage", "role": "bossKilla", "name": "Killa", "profileId": "demo-killa"},
        ],
        "corpseStatus": "DEMO: synthetic corpse markers",
        "loot": [
            {"x": 80, "y": 3.2, "z": 100, "id": "demo-gpu", "name": "GPU", "shortName": "GPU", "fullName": "Видеокарта", "category": "Valuables", "categories": ["Valuables"], "types": ["valuable"], "group": "valuables", "price": 600000, "count": 1},
            {"x": 260, "y": -2.4, "z": 170, "id": "demo-ammo", "name": "BP", "shortName": "BP", "fullName": "5.45×39 BP", "caliber": "Caliber545x39", "caliberLabel": "5.45×39", "category": "Ammo", "categories": ["Ammo"], "types": ["ammo"], "group": "ammo", "price": 2500, "count": 60},
            {"x": 130, "y": 0, "z": 250, "id": "demo-quest", "name": "Quest Tool", "category": "Quest", "categories": ["Barter"], "types": ["barter"], "group": "barter", "questRequired": True, "questNames": ["Demo active quest"], "price": 12000, "count": 1},
            {"x": 330, "y": 0, "z": 100, "id": "demo-key", "name": "Dorm Room Key", "category": "Keys", "categories": ["Keys"], "types": ["key"], "group": "keys", "price": 85000, "count": 1},
            {"x": 50, "y": 0, "z": 240, "id": "demo-med", "name": "IFAK", "category": "Medical", "categories": ["Medical"], "types": ["meds"], "group": "medical", "price": 19000, "count": 1},
        ],
        "lootStatus": "DEMO: synthetic items and bots; not connected to game",
        "questIds": ["demo"],
        "activeQuests": [{"id": "demo", "completedConditionIds": []}],
        "hideoutLevels": {"4": 0, "generator": 0},
        "activeQuestCount": 1, "matchedQuestCount": 1, "questDataReady": True,
    }



def item_icon_response(item_id: str, items: dict) -> tuple[bytes | None, str | None]:
    """Fetch an item thumbnail once from the Tarkov.dev asset CDN and cache it locally."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", item_id):
        return None, None

    for extension, mime in ((".webp", "image/webp"), (".png", "image/png"), (".jpg", "image/jpeg"), (".jpeg", "image/jpeg")):
        cached = ICON_DIR / f"{item_id}{extension}"
        if cached.is_file():
            return cached.read_bytes(), mime

    missing_marker = ICON_DIR / f"{item_id}.missing"
    if missing_marker.is_file() and time.time() - missing_marker.stat().st_mtime < 6 * 60 * 60:
        return None, None

    info = items.get(item_id, {}) if isinstance(items, dict) else {}
    urls = []
    supplied = info.get("baseImageLink") or info.get("iconLink") or info.get("imageLink")
    if isinstance(supplied, str):
        parsed = urllib.parse.urlsplit(supplied)
        if parsed.scheme == "https" and parsed.hostname == "assets.tarkov.dev":
            urls.append(supplied)
    urls.extend([
        f"https://assets.tarkov.dev/{item_id}-base-image.webp",
        f"https://assets.tarkov.dev/{item_id}-base-image.png",
    ])

    for url in dict.fromkeys(urls):
        try:
            data, content_type = fetch(url, limit=3_000_000, timeout=12)
            if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
                mime, extension = "image/webp", ".webp"
            elif data.startswith(b"\x89PNG\r\n\x1a\n"):
                mime, extension = "image/png", ".png"
            elif data.startswith(b"\xff\xd8\xff"):
                mime, extension = "image/jpeg", ".jpg"
            else:
                continue
            atomic(ICON_DIR / f"{item_id}{extension}", data)
            try:
                missing_marker.unlink()
            except OSError:
                pass
            return data, mime
        except Exception:
            continue

    try:
        atomic(missing_marker, str(int(time.time())).encode("ascii"))
    except OSError:
        pass
    return None, None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        if self.server.verbose:
            super().log_message(fmt, *args)

    def send(self, data: bytes, content="application/json; charset=utf-8", status=200, cache=False):
        self.send_response(status)
        self.send_header("Content-Type", content)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "private, max-age=86400" if cache else "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Access-Control-Allow-Origin", "null")
        self.end_headers()
        self.wfile.write(data)

    def js(self, obj, status=200):
        self.send(json.dumps(obj, ensure_ascii=False).encode("utf-8"), status=status)

    def authorized(self, query):
        supplied = query.get("token", [""])[0]
        return secrets.compare_digest(supplied, self.server.token)

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        path = u.path
        q = urllib.parse.parse_qs(u.query)
        try:
            if path in ("/", "/app.js", "/style.css", "/geometry.js"):
                name = {"/": "index.html", "/app.js": "app.js", "/style.css": "style.css", "/geometry.js": "geometry.js"}[path]
                content = {"/": "text/html; charset=utf-8", "/app.js": "application/javascript; charset=utf-8", "/geometry.js": "application/javascript; charset=utf-8", "/style.css": "text/css; charset=utf-8"}[path]
                return self.send((WEB / name).read_bytes(), content)

            if not self.authorized(q):
                return self.js({"error": "Invalid token. Open the full URL printed by START.cmd."}, 403)

            if path == "/api/maps":
                result = {}
                for key, entry in MAPS.items():
                    local = map_svg_path(key)
                    viewbox = svg_viewbox(local) if local else None
                    result[key] = {
                        "name": entry["name"], "file": entry["file"],
                        "rotation": entry["rotation"], "bounds": entry["bounds"],
                        "floors": entry["floors"], "defaultFloor": entry["defaultFloor"],
                        "viewBox": viewbox, "imageReady": bool(local),
                        "source": "Пользовательский SVG · координатные данные Tarkov.dev",
                    }
                return self.js(result)

            if path == "/api/items":
                # Catalogue is independent of the raid snapshot and uses the same IDs.
                return self.js([
                    {
                        "id": item_id,
                        "name": item.get("shortName") or item.get("name") or item_id,
                        "shortName": item.get("shortName"),
                        "fullName": item.get("name"),
                        "group": item.get("group", "other"),
                        "groupLabel": item.get("groupLabel", "Прочее"),
                        "subcategory": item.get("subcategory"),
                        "categories": item.get("categoryPath") or [],
                        "caliberLabel": item.get("caliberLabel"),
                        "price": item.get("price"),
                    }
                    for item_id, item in self.server.items.items()
                ])

            if path == "/api/state":
                if self.server.demo:
                    return self.js(enrich(
                        demo(), self.server.items, self.server.tasks,
                        self.server.map_data, self.server.hideout
                    ))
                try:
                    stale = time.time() - SNAP.stat().st_mtime > 3.0
                except OSError:
                    stale = True
                if stale:
                    state = {"active": False, "error": "Нет свежего snapshot от игрового мода. Проверь BepInEx/LogOutput.log."}
                else:
                    state = read_json(SNAP, {"active": False, "error": "Snapshot unavailable"})
                return self.js(enrich(
                    state, self.server.items, self.server.tasks,
                    self.server.map_data, self.server.hideout
                ))

            parts = path.strip("/").split("/")
            if len(parts) == 3 and parts[0] == "api" and parts[1] == "item-icon":
                item_id = urllib.parse.unquote(parts[2])
                data, mime = item_icon_response(item_id, self.server.items)
                if data is None or mime is None:
                    return self.js({"error": "Item icon not available; run SYNC.cmd and check internet access."}, 404)
                return self.send(data, mime, cache=True)

            parts = path.strip("/").split("/")
            if len(parts) == 2 and parts[0] == "map-svg":
                key = parts[1]
                file_path = map_svg_path(key)
                if file_path is None:
                    return self.js({"error": f"SVG map not found for '{key}'. Check maps/ folder."}, 404)
                return self.send(file_path.read_bytes(), "image/svg+xml; charset=utf-8", cache=True)

            return self.js({"error": "Not found"}, 404)
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception as exc:
            try:
                self.js({"error": str(exc)}, 502)
            except OSError:
                pass

    def do_POST(self):
        u = urllib.parse.urlsplit(self.path)
        q = urllib.parse.parse_qs(u.query)
        if not self.authorized(q):
            return self.js({"error": "Invalid token"}, 403)
        return self.js({"error": "This endpoint is not used in automatic-map mode."}, 404)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lan", action="store_true")
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--sync", action="store_true")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    if args.sync:
        sync()
        return

    server = ThreadingHTTPServer(("0.0.0.0" if args.lan else "127.0.0.1", args.port), Handler)
    server.token = secrets.token_urlsafe(18)
    server.demo = args.demo
    local_items, _ = load_local_items()
    cached_items = read_json(CATALOG_FILE, read_json(ITEMS_FILE, {}))
    if isinstance(cached_items, dict) and len(cached_items) < 1000 and not local_items:
        print(f"Ignoring incomplete item cache ({len(cached_items)} rows); run SYNC.cmd to download the full catalogue.")
        cached_items = {}
    server.items = dict(cached_items) if isinstance(cached_items, dict) else {}
    for item_id, local_info in local_items.items():
        merged = dict(server.items.get(item_id, {}))
        merged.update({k: v for k, v in local_info.items() if v not in (None, "", [], {})})
        # Keep the local SPT handbook category hierarchy when it is available;
        # keep API prices and image URLs from the cached public item catalogue.
        server.items[item_id] = merged
    server.items = build_item_catalog(server.items)
    local_tasks, _ = load_local_tasks()
    cached_tasks = read_json(TASKS_FILE, {})
    server.tasks = dict(cached_tasks if isinstance(cached_tasks, dict) else {})
    if local_tasks and any(task.get("items") for task in local_tasks.values()):
        for quest_id, local_task in local_tasks.items():
            existing = dict(server.tasks.get(quest_id, {}))
            if not existing:
                server.tasks[quest_id] = local_task
                continue
            existing.setdefault("name", local_task.get("name"))
            combined = list(existing.get("items") or [])
            known = {
                (str(item.get("id") or ""), str(item.get("conditionId") or ""))
                for item in combined if isinstance(item, dict)
            }
            for item in local_task.get("items") or []:
                marker = (str(item.get("id") or ""), str(item.get("conditionId") or ""))
                if marker not in known:
                    combined.append(item)
                    known.add(marker)
            existing["items"] = combined
            server.tasks[quest_id] = existing
    cached_maps = read_json(MAP_DATA_FILE, {})
    server.map_data = dict(cached_maps) if isinstance(cached_maps, dict) else {}
    cached_hideout = read_json(HIDEOUT_FILE, {})
    server.hideout = dict(cached_hideout) if isinstance(cached_hideout, dict) else {}
    server.verbose = args.verbose
    print("DEMO: synthetic data" if args.demo else f"SPT snapshot: {SNAP}", flush=True)
    print(f"PC: http://127.0.0.1:{args.port}/?token={server.token}&layout=desktop", flush=True)
    if args.lan:
        ips = set()
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.connect(("192.0.2.1", 80))
                ips.add(sock.getsockname()[0])
        except OSError:
            pass
        try:
            ips.update(socket.gethostbyname_ex(socket.gethostname())[2])
        except OSError:
            pass
        for ip in sorted(ips):
            if not ip.startswith("127."):
                print(f"PHONE: http://{ip}:{args.port}/?token={server.token}&layout=mobile", flush=True)
        print("Only use a trusted private Wi-Fi network. Do not forward this port on your router.", flush=True)
    print(f"Map cache: {MAP_DIR}", flush=True)
    print(
        f"Items loaded: {len(server.items)} | tasks loaded: {len(server.tasks)} | "
        f"maps with exits: {len(server.map_data)} | hideout stations: {len(server.hideout)}",
        flush=True
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
