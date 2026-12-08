"""Wikipedia実在検証つき・地理歴史ミステリートピック自動補充エンジン

未使用トピック残数が閾値（デフォルト3件）以下になった際、重複のない実在ミステリー候補をAIで企画し、
1. English Wikipedia API で全参照記事の実在・十分な本文量を決定論的に検証
2. Linter の Beat 1 スクロール・ストッパー基準で hook_paradox の品質を検証
を通過したトピックのみを topics.json へ自動追加し、Muse司令塔へ補充レポートを送信する。
"""

import argparse
import json
import os
import re
import time
from pathlib import Path
from typing import Literal

import requests
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel

from linter import BANNED_DRY_HOOK_NOUNS, HOOK_CURIOSITY_TRIGGERS, SPOILER_PATTERNS
from notifier import send_management_report
from schemas import BgmMood, VisualTheme

load_dotenv()

ROOT = Path(__file__).parent
TOPICS_PATH = ROOT / "topics.json"
MEMORY_PATH = ROOT / "series_memory.json"

WIKI_HEADERS = {
    "User-Agent": "TomGeoMysteryPipeline/3.0 (https://github.com/satsumanian/tom-history-pipeline)"
}

TopicCategory = Literal[
    "border_anomaly",
    "time_anomaly",
    "isolated_settlement",
    "forbidden_place",
    "engineering_mystery",
    "phantom_geography",
]


# Gemini構造化出力のHTTP 400防止のため Pydantic 数値・文字数制約は一切付与しない
class ProposedTopic(BaseModel):
    """新規補充トピックのスキーマ定義"""

    id: str
    category: TopicCategory
    region_label: str
    preferred_theme: VisualTheme
    preferred_bgm: BgmMood
    center_lat: float
    center_lon: float
    default_zoom: float
    primary_countries: list[str]
    wiki_titles: list[str]
    image_queries: list[str]
    hook_paradox: str
    locked_payoff: str
    human_wildcard: str


class ProposedTopicBatch(BaseModel):
    """複数トピック一括提案スキーマ"""

    candidates: list[ProposedTopic]


REPLENISH_SYSTEM_PROMPT = """You are the Lead Geography & History Mystery Researcher for a viral English short-form documentary channel (modeled after RealLifeLore, Zack D. Films, MapPack).

Propose real, 100% factual, mind-blowing geographical or historical map anomalies that are NOT in the excluded list.
Great topic archetypes:
- Bizarre enclaves / exclaves / split islands / accidental borders (e.g., Pheasant Island, Baarle-Hertog, Point Roberts, Market Island, Vennbahn)
- Extreme settlements & strange local laws/realities (e.g., Whittier Alaska in one building, Coober Pedy underground town, La Rinconada, Tristan da Cunha)
- Geopolitical / engineering anomalies (e.g., Neutral Moresnet, Kowloon Walled City, Hashima Island, Door to Hell Darvaza, Centralia underground fire)

STRICT RULES:
1. `wiki_titles`: Provide 2 or 3 EXACT, canonical English Wikipedia article titles that genuinely exist.
2. `hook_paradox`: Must be a 9-14 word universal Scroll-Stopper riddle in Grade 6-7 everyday English.
   - Do NOT name obscure treaties or dry administrative words (`tract`, `parcel`, `municipality`, `jurisdiction`, `territory`).
   - Do NOT explain `because` / `due to` in `hook_paradox`.
   - MUST include at least one curiosity trigger word (`ONE`, `NO`, `ONLY`, `illegal`, `banned`, `free`, `entire`, `underground`, `switches`, `this`, `inside`, `split`, `hidden`, `trapped`).
   - Example: "In this tiny Alaskan town, EVERY single resident lives inside ONE building."
3. `locked_payoff`: 1-2 sentences explaining the true historical/geographical reason behind the riddle (for the 65% twist).
4. `human_wildcard`: 1-2 sentences describing a specific, fascinating real-life human detail or true story for the TikTok bonus chapter.
5. `center_lat`, `center_lon`: Accurate decimal coordinates of the location. `default_zoom`: between 4.5 and 7.5.
"""


def verify_wikipedia_titles(titles: list[str]) -> list[str]:
    """指定されたWikipedia記事タイトルが実在し、十分な本文があるものだけを返す"""
    valid: list[str] = []
    for title in titles[:3]:
        try:
            res = requests.get(
                "https://en.wikipedia.org/w/api.php",
                params={
                    "action": "query",
                    "prop": "extracts",
                    "explaintext": 1,
                    "redirects": 1,
                    "titles": title,
                    "format": "json",
                },
                headers=WIKI_HEADERS,
                timeout=15,
            )
            if res.status_code == 200 and "json" in res.headers.get("Content-Type", "").lower():
                pages = res.json().get("query", {}).get("pages", {})
                for pid, pdata in pages.items():
                    if pid != "-1" and len(pdata.get("extract", "")) >= 400:
                        canonical = pdata.get("title", title)
                        if canonical not in valid:
                            valid.append(canonical)
        except Exception:
            pass
        time.sleep(0.25)
    return valid


def is_valid_hook_paradox(hook: str) -> bool:
    """LinterのBeat 1ゲートと同一基準で hook_paradox が強い引きを持つか検査する"""
    clean = hook.strip()
    words = clean.split()
    if not (7 <= len(words) <= 16):
        return False
    low = clean.lower()
    if any(re.search(dry_pat, low) for dry_pat in BANNED_DRY_HOOK_NOUNS):
        return False
    if re.match(r"^(?:[Bb]oth\s+[A-Z][a-z]+|[Tt]he\s+(?:government|republic|kingdom|state)\s+of\b)", clean) and not re.search(
        r"\b(on\s+earth|in\s+the\s+world|one\b|only\b|literally\b)", low
    ):
        return False
    if not HOOK_CURIOSITY_TRIGGERS.search(low):
        return False
    if any(re.search(pat, low) for pat in SPOILER_PATTERNS):
        return False
    return True


def replenish_if_needed(threshold: int | None = None, add_count: int | None = None, force: bool = False) -> list[dict]:
    """未使用トピックが閾値以下の場合に新トピックを生成・検証・追加する"""
    if threshold is None:
        threshold = int(os.environ.get("AUTO_REPLENISH_THRESHOLD", "3"))
    if add_count is None:
        add_count = int(os.environ.get("AUTO_REPLENISH_COUNT", "5"))

    topics: list[dict] = json.loads(TOPICS_PATH.read_text(encoding="utf-8")) if TOPICS_PATH.exists() else []
    unused = [t for t in topics if not t.get("used")]

    if not force and len(unused) > threshold:
        return []

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("[Replenish] GEMINI_API_KEY 未設定のため自動補充をスキップします。", flush=True)
        return []

    existing_ids = {t["id"] for t in topics}
    existing_wikis = {w.lower() for t in topics for w in t.get("wiki_titles", [])}
    if MEMORY_PATH.exists():
        mem = json.loads(MEMORY_PATH.read_text(encoding="utf-8"))
        for ep in mem.get("completed_episodes", []):
            if ep.get("id"):
                existing_ids.add(ep["id"])

    exclude_summary = ", ".join(sorted(existing_ids))
    user_prompt = (
        f"Propose {add_count + 3} distinct new geography/history anomaly topics.\n"
        f"DO NOT repeat or overlap with any of these existing topic IDs or places:\n{exclude_summary}\n"
        f"Also avoid these Wikipedia articles already used:\n{', '.join(sorted(list(existing_wikis))[:60])}"
    )

    print(f"[Replenish] 未使用トピック残数={len(unused)}件 (閾値={threshold}) -> 新規トピックを自動発掘・検証します...", flush=True)
    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=120000, retry_options=types.HttpRetryOptions(attempts=1)),
    )

    primary = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash").strip()
    models = [primary] + [
        m for m in ("gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-2.5-flash") if m != primary
    ]

    batch_result = None
    for m_name in models:
        try:
            resp = client.models.generate_content(
                model=m_name,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=REPLENISH_SYSTEM_PROMPT,
                    response_mime_type="application/json",
                    response_schema=ProposedTopicBatch,
                    temperature=0.7,
                ),
            )
            batch_result = ProposedTopicBatch.model_validate_json(resp.text)
            break
        except Exception as e:
            print(f"  [Replenish Switch] `{m_name}` エラーのため次候補へ切替: {str(e)[:90]}", flush=True)

    if not batch_result:
        print("  [Replenish Warning] モデル混雑のため今回の補充は見送ります。", flush=True)
        return []

    added: list[dict] = []
    for cand in batch_result.candidates:
        if len(added) >= add_count:
            break
        clean_id = re.sub(r"[^a-z0-9_]", "_", cand.id.lower().strip()).strip("_")
        if not clean_id or clean_id in existing_ids:
            continue
        if not is_valid_hook_paradox(cand.hook_paradox):
            print(f"  [Skip] `{clean_id}` のフック基準未達: {cand.hook_paradox}", flush=True)
            continue

        verified_wikis = verify_wikipedia_titles(cand.wiki_titles)
        if not verified_wikis:
            print(f"  [Skip] `{clean_id}` のWikipedia記事実在確認に失敗: {cand.wiki_titles}", flush=True)
            continue
        if any(w.lower() in existing_wikis for w in verified_wikis):
            continue

        new_entry = {
            "id": clean_id,
            "category": cand.category,
            "region_label": cand.region_label.upper(),
            "preferred_theme": cand.preferred_theme,
            "preferred_bgm": cand.preferred_bgm,
            "center_lat": round(max(-85.0, min(85.0, cand.center_lat)), 4),
            "center_lon": round(max(-180.0, min(180.0, cand.center_lon)), 4),
            "default_zoom": round(max(3.5, min(8.5, cand.default_zoom)), 1),
            "primary_countries": cand.primary_countries[:3],
            "custom_shapes": [],
            "custom_lines": [],
            "wiki_titles": verified_wikis,
            "image_queries": (cand.image_queries or verified_wikis)[:3],
            "hook_paradox": cand.hook_paradox.strip(),
            "locked_payoff": cand.locked_payoff.strip(),
            "human_wildcard": cand.human_wildcard.strip(),
            "used": False,
        }
        topics.append(new_entry)
        added.append(new_entry)
        existing_ids.add(clean_id)
        for w in verified_wikis:
            existing_wikis.add(w.lower())
        print(f"  [Added ✅] `{clean_id}` ({new_entry['region_label']}): {new_entry['hook_paradox']}", flush=True)

    if added:
        TOPICS_PATH.write_text(json.dumps(topics, indent=2, ensure_ascii=False), encoding="utf-8")
        total_unused = sum(1 for t in topics if not t.get("used"))
        send_management_report(
            event="topics_replenished",
            title=f"新トピック自動補充完了 (+{len(added)}件 / 残り計{total_unused}件)",
            message="未使用トピック残数が少なくなったため、Wikipedia実在検証を通過した新ミステリーを自動補充しました。",
            data={
                "added_count": len(added),
                "total_unused": total_unused,
                "added_topics": [
                    {"id": a["id"], "region": a["region_label"], "hook": a["hook_paradox"], "wikis": a["wiki_titles"]}
                    for a in added
                ],
            },
        )

    return added


def main():
    parser = argparse.ArgumentParser(description="Wikipedia実在検証つきトピック自動補充ツール")
    parser.add_argument("--count", type=int, default=3, help="追加するトピック数")
    parser.add_argument("--force", action="store_true", help="現在の未使用残数に関わらず今すぐ補充する")
    args = parser.parse_args()

    added = replenish_if_needed(add_count=args.count, force=args.force)
    print(f"\n[Replenish Result] Added {len(added)} verified topic(s).", flush=True)


if __name__ == "__main__":
    main()
