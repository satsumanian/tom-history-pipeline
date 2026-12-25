"""Wikipedia実在検証つき・マルチチャンネル対応トピック自動補充エンジン

未使用トピック残数が閾値（デフォルト3件）以下になった際、チャンネル固有のニッチに沿った
重複のない実在ミステリー・企業失敗・設計事故候補をAIで企画し、
1. English Wikipedia API で全参照記事の実在・十分な本文量を決定論的に検証
2. Linter の Beat 1 スクロール・ストッパー基準で hook_paradox の品質を検証
を通過したトピックのみをチャンネル別 topics.json へ自動追加し、Muse司令塔へ補充レポートを送信する。
"""

import argparse
import json
import os
import re
import time

import requests
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel

from channels import ChannelConfig, get_channel
from linter import BANNED_DRY_HOOK_NOUNS, HOOK_CURIOSITY_TRIGGERS, SPOILER_PATTERNS
from notifier import send_management_report
from schemas import BgmMood, VisualTheme

load_dotenv()

WIKI_HEADERS = {
    "User-Agent": "AtlasCastDocumentaryPipeline/3.0 (educational documentary project)"
}


# Gemini構造化出力のHTTP 400防止のため Pydantic 数値・文字数制約は一切付与しない
class ProposedTopic(BaseModel):
    """新規補充トピックのスキーマ定義"""

    id: str
    category: str
    region_label: str
    preferred_theme: VisualTheme
    preferred_bgm: BgmMood
    center_lat: float
    center_lon: float
    default_zoom: float
    primary_countries: list[str]
    wiki_titles: list[str]
    media_queries: list[str]
    hook_paradox: str
    comparison_anchor: str
    locked_payoff: str
    human_wildcard: str
    debate_seed: str


class ProposedTopicBatch(BaseModel):
    """複数トピック一括提案スキーマ"""

    candidates: list[ProposedTopic]


REPLENISH_PROMPTS: dict[str, str] = {
    "geo_mystery": """You are the Lead Geography & History Mystery Researcher for a viral US YouTube Shorts documentary channel.
Propose real, 100% factual, mind-blowing geographical or historical map anomalies NOT in the excluded list.
Allowed categories: border_anomaly, time_anomaly, isolated_settlement, forbidden_place, engineering_mystery, phantom_geography.
Allowed themes: tactical_dark, vintage_parchment, satellite_earth, editorial_vox, cold_alert.
Allowed bgms: mystery_pulse, tense_geopolitics, cinematic_discovery, quirky_investigative, arctic_ambient.
Great archetypes: bizarre exclaves/enclaves, split islands, accidental borders, extreme towns (e.g. Whittier Alaska, Coober Pedy, Kowloon Walled City, Neutral Moresnet, Centralia, Tristan da Cunha).
RULES:
1. `wiki_titles`: 1-3 EXACT canonical English Wikipedia article titles that genuinely exist.
2. `hook_paradox`: 8-13 word scroll-stopper riddle (Grade 6-7 everyday English, ZERO `"because"` spoilers, must include strong curiosity trigger word).
3. `comparison_anchor`: 1 vivid visual scale comparison (e.g., vs Manhattan / football fields).
4. `locked_payoff`: 1-2 sentences explaining the true historical/geographical reason behind the riddle.
5. `human_wildcard`: 1-2 sentences describing an unforgettable real human story/stunt tied to this place.
6. `debate_seed`: 1 short polarizing A/B question for YouTube comments.
""",
    "money_loopholes": """You are the Lead Investigative Business & Legal Researcher for "Vault & Loophole", a viral US YouTube Shorts channel about corporate downfalls, bizarre pricing/promo disasters, and real legal loopholes.
Propose real, 100% factual corporate/legal/money case studies NOT in the excluded list.
Allowed categories: legal_loophole, corporate_collapse, pricing_trap, promo_disaster, financial_scandal, contract_backfire.
Allowed themes: wallstreet_noir, legal_ivory, ledger_slate, vault_crimson.
Allowed bgms: boardroom_tension, corporate_pulse, courtroom_dossier.
Great archetypes: botched corporate promotions (e.g. 1984 McDonald's Olympics promo, Pizza Hut loopholes), legendary court battles, billion-dollar corporate blunders (Kodak digital camera, Quibi, Theranos, WeWork, Pan Am, Sears), consumer fine-print wins.
STRICT POLICY: Historical documentary case studies ONLY — zero financial/investment advice.
RULES:
1. `wiki_titles`: 1-3 EXACT canonical English Wikipedia article titles that genuinely exist.
2. `hook_paradox`: 8-13 word scroll-stopper with shocking dollar/stakes contrast (ZERO `"because"` spoilers).
3. `comparison_anchor`: 1 jaw-dropping dollar comparison.
4. `locked_payoff`: 1-2 sentences revealing the hidden contract clause, loophole, or corporate scheme.
5. `human_wildcard`: 1-2 sentences describing the unforgettable real person/verdict/corporate humiliation.
6. `debate_seed`: 1 sharp polarizing A/B question for US YouTube viewers to debate in comments.
""",
    "extreme_science": """You are the Lead Forensic Science, Engineering & Extreme Survival Researcher for "Edge of Failure", a viral US YouTube Shorts channel about tiny design mistakes, space rescues, extreme survival, and science anomalies.
Propose real, 100% factual engineering/science/survival incidents NOT in the excluded list (strictly advertiser-friendly, zero gore).
Allowed categories: unit_conversion_disaster, structural_crisis, space_emergency, extreme_survival, experiment_anomaly, software_catastrophe.
Allowed themes: blueprint_cyan, hazard_amber, orbital_void, lab_sterile.
Allowed bgms: telemetry_pulse, structural_warning, deep_frontier.
Great archetypes: tiny math/software bugs with massive stakes (e.g. Patriot missile clock drift, Y2K / Boeing / Hubble mirror flaw), miraculous rescues (Apollo 13, Miracle on the Hudson, Tham Luang cave), extreme survival (Juliane Koepcke, Ernest Shackleton, Poon Lim), wild physics anomalies (Lake Peigneur sinkhole, Great Molasses Flood).
RULES:
1. `wiki_titles`: 1-3 EXACT canonical English Wikipedia article titles that genuinely exist.
2. `hook_paradox`: 8-13 word scroll-stopper with high physical stakes (ZERO `"because"` spoilers).
3. `comparison_anchor`: 1 vivid physical/scale/limit comparison.
4. `locked_payoff`: 1-2 sentences explaining the exact physics, math, or engineering failure mechanism.
5. `human_wildcard`: 1-2 sentences describing the dramatic human ingenuity, whistleblower, or survival triumph.
6. `debate_seed`: 1 gripping A/B question for US YouTube comments ("Could you survive?" / "Who was at fault?").
""",
}


def verify_wikipedia_titles(titles: list[str]) -> list[str]:
    """指定されたWikipedia記事タイトル群を一括バッチクエリで検証し、実在かつ十分な本文があるものだけを返す"""
    clean_titles = [t.strip() for t in titles[:10] if t and t.strip()]
    if not clean_titles:
        return []

    valid: list[str] = []
    for attempt in range(3):
        try:
            res = requests.get(
                "https://en.wikipedia.org/w/api.php",
                params={
                    "action": "query",
                    "prop": "extracts",
                    "explaintext": 1,
                    "exintro": 1,
                    "redirects": 1,
                    "titles": "|".join(clean_titles),
                    "format": "json",
                },
                headers=WIKI_HEADERS,
                timeout=15,
            )
            if res.status_code == 429:
                time.sleep(2.0 * (attempt + 1))
                continue
            if res.status_code == 200 and "json" in res.headers.get("Content-Type", "").lower():
                pages = res.json().get("query", {}).get("pages", {})
                for pid, pdata in pages.items():
                    if pid != "-1" and len(pdata.get("extract", "")) >= 180:
                        canonical = pdata.get("title", "")
                        if canonical and canonical not in valid:
                            valid.append(canonical)
                return valid
        except Exception:
            time.sleep(1.0)
    return valid


def is_valid_hook_paradox(hook: str) -> bool:
    """LinterのBeat 1ゲートと同一基準で hook_paradox が強い引きを持つか検査する"""
    clean = hook.strip()
    words = clean.split()
    if not (7 <= len(words) <= 17):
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


def replenish_if_needed(
    threshold: int | None = None,
    add_count: int | None = None,
    force: bool = False,
    channel: str | ChannelConfig | None = None,
) -> list[dict]:
    """未使用トピックが閾値以下の場合に新トピックを生成・検証・追加する"""
    ch = channel if isinstance(channel, ChannelConfig) else get_channel(channel)
    if threshold is None:
        threshold = int(os.environ.get("AUTO_REPLENISH_THRESHOLD", "3"))
    if add_count is None:
        add_count = int(os.environ.get("AUTO_REPLENISH_COUNT", "5"))

    topics: list[dict] = json.loads(ch.topics_path.read_text(encoding="utf-8")) if ch.topics_path.exists() else []
    unused = [t for t in topics if not t.get("used")]

    if not force and len(unused) > threshold:
        return []

    api_key = ch.get_shared_env("GEMINI_API_KEY")
    if not api_key:
        print(f"[Replenish/{ch.channel_id}] GEMINI_API_KEY 未設定のため自動補充をスキップします。", flush=True)
        return []

    existing_ids = {t["id"] for t in topics}
    existing_wikis = {w.lower() for t in topics for w in t.get("wiki_titles", [])}
    if ch.memory_path.exists():
        mem = json.loads(ch.memory_path.read_text(encoding="utf-8"))
        for ep in mem.get("completed_episodes", []):
            if ep.get("id"):
                existing_ids.add(ep["id"])

    exclude_summary = ", ".join(sorted(existing_ids))
    user_prompt = (
        f"Propose {add_count + 3} distinct new factual topics for channel `{ch.brand_name}` ({ch.niche_label}).\n"
        f"DO NOT repeat or overlap with any of these existing topic IDs:\n{exclude_summary}\n"
        f"Also avoid these Wikipedia articles already used:\n{', '.join(sorted(list(existing_wikis))[:60])}"
    )

    print(
        f"[Replenish/{ch.channel_id}] 未使用トピック残数={len(unused)}件 (閾値={threshold}) -> 新規トピックを自動発掘・検証します...",
        flush=True,
    )
    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=120000, retry_options=types.HttpRetryOptions(attempts=1)),
    )

    primary = os.environ.get("GEMINI_MODEL", "gemini-4-hydrogen").strip() or "gemini-4-hydrogen"
    models: list[str] = []
    for _m in (primary, "gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"):
        if _m and _m not in models:
            models.append(_m)
    sys_prompt = REPLENISH_PROMPTS.get(ch.channel_id, REPLENISH_PROMPTS["geo_mystery"])

    batch_result = None
    for m_name in models:
        try:
            resp = client.models.generate_content(
                model=m_name,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=sys_prompt,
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

        pref_theme = cand.preferred_theme if cand.preferred_theme in ch.allowed_themes else ch.default_theme
        pref_bgm = cand.preferred_bgm if cand.preferred_bgm in ch.allowed_bgms else ch.default_bgm
        cat = cand.category if (not ch.topic_categories or cand.category in ch.topic_categories) else ch.topic_categories[0]

        new_entry = {
            "id": clean_id,
            "category": cat,
            "region_label": cand.region_label.upper(),
            "preferred_theme": pref_theme,
            "preferred_bgm": pref_bgm,
            "center_lat": round(max(-85.0, min(85.0, cand.center_lat)), 4),
            "center_lon": round(max(-180.0, min(180.0, cand.center_lon)), 4),
            "default_zoom": round(max(3.5, min(8.5, cand.default_zoom)), 1),
            "primary_countries": cand.primary_countries[:3] or ["United States"],
            "custom_shapes": [],
            "custom_lines": [],
            "wiki_titles": verified_wikis,
            "media_queries": (cand.media_queries or verified_wikis)[:3],
            "hook_paradox": cand.hook_paradox.strip(),
            "comparison_anchor": cand.comparison_anchor.strip(),
            "locked_payoff": cand.locked_payoff.strip(),
            "human_wildcard": cand.human_wildcard.strip(),
            "debate_seed": cand.debate_seed.strip(),
            "used": False,
        }
        topics.append(new_entry)
        added.append(new_entry)
        existing_ids.add(clean_id)
        for w in verified_wikis:
            existing_wikis.add(w.lower())
        print(f"  [Added ✅] `{clean_id}` ({new_entry['region_label']}): {new_entry['hook_paradox']}", flush=True)

    if added:
        ch.topics_path.write_text(json.dumps(topics, indent=2, ensure_ascii=False), encoding="utf-8")
        total_unused = sum(1 for t in topics if not t.get("used"))
        send_management_report(
            event="topics_replenished",
            title=f"新トピック自動補充完了 (+{len(added)}件 / 残り計{total_unused}件)",
            message=f"チャンネル `{ch.display_name}` の未使用トピック残数が少なくなったため、Wikipedia実在検証を通過した新企画を自動補充しました。",
            data={
                "added_count": len(added),
                "total_unused": total_unused,
                "added_topics": [
                    {"id": a["id"], "region": a["region_label"], "hook": a["hook_paradox"], "wikis": a["wiki_titles"]}
                    for a in added
                ],
            },
            channel=ch,
        )

    return added


def main():
    parser = argparse.ArgumentParser(description="Wikipedia実在検証つきマルチチャンネルトピック自動補充ツール")
    parser.add_argument("--channel", type=str, default=None, help="対象チャンネルID")
    parser.add_argument("--count", type=int, default=3, help="追加するトピック数")
    parser.add_argument("--force", action="store_true", help="現在の未使用残数に関わらず今すぐ補充する")
    args = parser.parse_args()

    ch = get_channel(args.channel)
    added = replenish_if_needed(add_count=args.count, force=args.force, channel=ch)
    print(f"\n[Replenish Result ({ch.channel_id})] Added {len(added)} verified topic(s).", flush=True)


if __name__ == "__main__":
    main()
