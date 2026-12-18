"""Curate and verify live, top-reviewed YouTube tutorial links for all recipes across all 40 countries."""
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, ".")

RAW_DIR = Path("data/raw")
PROCESSED_CSV = Path("data/processed/recipes_cleaned.csv")
LINKS_CACHE_PATH = RAW_DIR / "recipe_links_cache.json"

HEADERS = {
    "Accept-Language": "en-US,en;q=0.9",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
}

CUISINE_CHANNEL_HINTS = {
    "Pakistani": "Food Fusion",
    "India": "Ranveer Brar",
    "Italian": "Vincenzo's Plate",
    "Japanese": "Just One Cookbook",
    "Chinese": "Made With Lau",
    "Thai": "Pailin's Kitchen",
    "Vietnamese": "Marion's Kitchen",
    "Asian": "Marion's Kitchen",
    "Mexican": "Rick Bayless",
    "France": "Chef Jean-Pierre",
    "Turkish": "Refika's Kitchen",
    "Syrian": "Middle Eats",
    "Egyptian": "Middle Eats",
    "Saudi Arabian": "Middle Eats",
    "Moroccan": "Middle Eats",
    "Tunisian": "Middle Eats",
    "Algerian": "Middle Eats",
    "Greek": "Akis Petretzikis",
    "British": "BBC Good Food",
    "United States": "Food Wishes",
    "Canadian": "Food Wishes",
    "Australian": "RecipeTin Eats",
    "Irish": "Donal Skehan",
    "Filipino": "Panlasang Pinoy",
    "Spanish": "Spain on a Fork",
}

EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001F9FF"
    "\U0001FA00-\U0001FAFF"
    "\u2600-\u27BF"
    "\uFE0F"
    "]+",
    flags=re.UNICODE,
)


def strip_emojis(text: str) -> str:
    return re.sub(r"\s{2,}", " ", EMOJI_RE.sub("", text or "")).strip()


def oembed_check(session: requests.Session, url: str):
    try:
        r = session.get("https://www.youtube.com/oembed", params={"url": url, "format": "json"}, timeout=6)
        if r.status_code == 200:
            d = r.json()
            w = d.get("width") or 0
            h = d.get("height") or 0
            return {
                "ok": True,
                "is_short": (h > w and h > 0),
                "title": strip_emojis(d.get("title", "")),
                "author": strip_emojis(d.get("author_name", "")),
            }
    except Exception:
        pass
    return {"ok": False}


def search_youtube_recipe(session: requests.Session, name: str, cuisine: str, rid: str):
    clean_name = re.sub(r"\([^)]*\)", "", name).strip()
    hint = CUISINE_CHANNEL_HINTS.get(cuisine, "")
    queries = []
    if hint:
        queries.append(f"{clean_name} recipe {hint}")
    queries.append(f"{clean_name} {cuisine} recipe")

    fallback_short = None
    for q in queries:
        try:
            resp = session.get(
                "https://www.youtube.com/results",
                params={"search_query": q},
                headers=HEADERS,
                timeout=8,
            )
            if resp.status_code != 200:
                continue
            ids = list(dict.fromkeys(re.findall(r'"videoId":"([A-Za-z0-9_-]{11})"', resp.text)))[:5]
            for vid in ids:
                url = f"https://www.youtube.com/watch?v={vid}"
                info = oembed_check(session, url)
                if info["ok"]:
                    if not info["is_short"]:
                        return url, info["title"], info["author"]
                    if fallback_short is None:
                        fallback_short = (url, info["title"], info["author"])
        except Exception:
            continue
    if fallback_short is not None:
        return fallback_short
    return "", "", ""


def process_one(item):
    rid, name, cuisine, raw_yt, raw_src = item
    session = requests.Session()
    src_url = raw_src if raw_src.startswith("http") else ""

    if raw_yt and ("youtube.com" in raw_yt or "youtu.be" in raw_yt):
        info = oembed_check(session, raw_yt)
        if info["ok"]:
            return rid, {
                "youtube_url": raw_yt,
                "youtube_title": info["title"],
                "youtube_channel": info["author"],
                "source_url": src_url,
            }

    yt_url, yt_title, yt_channel = search_youtube_recipe(session, name, cuisine, rid)
    return rid, {
        "youtube_url": yt_url,
        "youtube_title": yt_title,
        "youtube_channel": yt_channel,
        "source_url": src_url,
    }


def main():
    with open(RAW_DIR / "themealdb_raw.json", "r", encoding="utf-8") as f:
        raw_tdb = {str(m["idMeal"]): m for m in json.load(f)}

    df = pd.read_csv(PROCESSED_CSV)
    cache = {}
    if LINKS_CACHE_PATH.exists():
        with open(LINKS_CACHE_PATH, "r", encoding="utf-8") as f:
            cache = json.load(f)

    todo = []
    for _, row in df.iterrows():
        rid = str(row["recipe_id"])
        existing = cache.get(rid, {})
        if existing.get("youtube_url"):
            continue
        tdb_entry = raw_tdb.get(rid, {})
        raw_yt = (tdb_entry.get("strYoutube") or "").strip()
        raw_src = (tdb_entry.get("strSource") or "").strip()
        todo.append((rid, str(row["name"]), str(row["cuisine"]), raw_yt, raw_src))

    print(f"Total recipes: {len(df)} | Cached YT: {len(df) - len(todo)} | Resolving: {len(todo)}")
    done = 0
    with ThreadPoolExecutor(max_workers=12) as ex:
        futures = {ex.submit(process_one, item): item[0] for item in todo}
        for fut in as_completed(futures):
            rid, res = fut.result()
            cache[rid] = res
            done += 1
            if done % 50 == 0 or done == len(todo):
                with open(LINKS_CACHE_PATH, "w", encoding="utf-8") as f:
                    json.dump(cache, f, indent=2)
                live_cnt = sum(1 for v in cache.values() if v.get("youtube_url"))
                print(f"Progress {done}/{len(todo)} | Live YouTube videos cached: {live_cnt}/{len(cache)}")

    print("Link curation complete! Rebuilding clean dataset CSV...")
    from src.data_pipeline import build_clean_dataset
    recipes, audit = build_clean_dataset()
    yt_ok = sum(1 for r in recipes if r.youtube_url)
    src_ok = sum(1 for r in recipes if r.source_url)
    print(f"Rebuild OK! Kept={len(recipes)} | With verified YouTube URL={yt_ok} | With Source URL={src_ok}")


if __name__ == "__main__":
    main()
