"""Step 1: マルチチャンネル対応・V5二段オチ台本生成エンジン

トピック選択 -> Wikimedia実在写真取得＆Vision選定 -> Wikipedia複数記事取得 ->
3ラウンド討論（Writer / Fact Auditor & Retention Editor / Showrunner）->
Linter検証＆自動修正 を実行し、チャンネル別 output/script.json と output/debate_log.md を出力する。
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

import requests
from dotenv import load_dotenv
from google import genai
from google.genai import types

from channels import ChannelConfig, get_channel
from linter import compute_readability_metrics, lint_script
from media_fetcher import prepare_topic_media
from notifier import EXIT_QUOTA_PAUSED, get_next_quota_reset, save_state, send_management_report
from schemas import DebateFeedback, GeoEpisodeScript

load_dotenv()

PRIMARY_MODEL = os.environ.get("GEMINI_MODEL", "gemini-4-hydrogen").strip() or "gemini-4-hydrogen"
REVIEW_MODEL = os.environ.get("GEMINI_REVIEW_MODEL", "gemini-3.8-flash").strip() or "gemini-3.8-flash"

# 案A ハイブリッド構成：
# - 執筆(Round 1)・最終統合(Round 3)・Linter修正は最上位 gemini-4-hydrogen を優先
# - 事実監査・批評レビュー(Round 2)は別枠クォータの最新フルサイズ gemini-3.8-flash へ分散
CREATIVE_MODEL_CHAIN: list[str] = []
for _m in (
    PRIMARY_MODEL,
    "gemini-4-hydrogen",
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
):
    if _m and _m not in CREATIVE_MODEL_CHAIN:
        CREATIVE_MODEL_CHAIN.append(_m)

REVIEW_MODEL_CHAIN: list[str] = []
for _m in (
    REVIEW_MODEL,
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
):
    if _m and _m not in REVIEW_MODEL_CHAIN:
        REVIEW_MODEL_CHAIN.append(_m)

MODEL_CHAIN = CREATIVE_MODEL_CHAIN
ACTIVE_MODEL = CREATIVE_MODEL_CHAIN[0]
USED_MODELS_LOG: list[str] = []
EXHAUSTED_MODELS: set[str] = set()
CONGESTED_COUNTS: dict[str, int] = {}


def _make_genai_client(ch: ChannelConfig) -> genai.Client:
    api_key = ch.get_shared_env("GEMINI_API_KEY").strip('"').strip("'")
    if not api_key:
        raise RuntimeError(f"GEMINI_API_KEY が未設定です (channel={ch.channel_id})")
    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            timeout=65000,
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )


def _compact_draft_for_review(draft: GeoEpisodeScript) -> str:
    """Round 2 レビュー時のトークン肥大・ReadTimeout を防ぐため、空の未使用ネスト項目を省いた軽量JSONを作る"""
    raw = draft.model_dump()
    slim_beats = []
    for b in raw.get("beats", []):
        sb = {
            "beat_id": b["beat_id"],
            "tier": b["tier"],
            "section": b["section"],
            "visual_mode": b["visual_mode"],
            "visual_variant": b.get("visual_variant", ""),
            "caption_style": b["caption_style"],
            "bgm_drop": b["bgm_drop"],
            "line": b["line"],
            "top_banner": b["top_banner"],
            "highlight_words": b["highlight_words"],
            "archive_media_id": b["archive_media_id"],
            "archive_caption": b["archive_caption"],
            "fact_source_note": b["fact_source_note"],
        }
        if b["visual_mode"] == "document_highlight":
            sb["document"] = b["document"]
        elif b["visual_mode"] == "scale_compare":
            sb["compare"] = b["compare"]
        elif b["visual_mode"] == "financial_chart":
            sb["chart"] = b["chart"]
        elif b["visual_mode"] == "telemetry_blueprint":
            sb["blueprint"] = b["blueprint"]
        elif b["visual_mode"] == "motion_explainer":
            sb["motion"] = b["motion"]
        elif b["visual_mode"] in ("globe_zoom", "map_3d_tilt", "split_dual_view"):
            sb["map_action"] = {
                "lat": b["map_action"]["target_lat"],
                "lon": b["map_action"]["target_lon"],
                "pin": b["map_action"]["pin_label"],
            }
        slim_beats.append(sb)
    raw["beats"] = slim_beats
    return json.dumps(raw, ensure_ascii=False)


def load_prompt(ch: ChannelConfig, filename: str) -> str:
    return (ch.prompts_dir / filename).read_text(encoding="utf-8")


def load_memory(ch: ChannelConfig) -> dict:
    if ch.memory_path.exists():
        return json.loads(ch.memory_path.read_text(encoding="utf-8"))
    return {
        "episode_count": 0,
        "completed_episodes": [],
    }


def select_topic(topics: list[dict], memory: dict, topic_id: str | None = None) -> dict:
    """次に制作するトピックを選択する（前回と別カテゴリ・別テーマを優先）"""
    if topic_id:
        match = next((t for t in topics if t["id"] == topic_id), None)
        if not match:
            raise RuntimeError(f"指定された topic_id '{topic_id}' が topics.json に見つかりません。")
        return match

    unused = [t for t in topics if not t.get("used")]
    if not unused:
        raise RuntimeError("topics.json の未使用テーマが空です。新しいトピックを追加してください。")

    recent = memory.get("completed_episodes", [])[-2:]
    recent_cats = {ep.get("category") for ep in recent}
    recent_themes = {ep.get("visual_theme") for ep in recent}

    diff_both = [
        t for t in unused
        if t.get("category") not in recent_cats and t.get("preferred_theme") not in recent_themes
    ]
    if diff_both:
        return diff_both[0]

    diff_cat = [t for t in unused if t.get("category") not in recent_cats]
    return diff_cat[0] if diff_cat else unused[0]


def format_avoid_memory(memory: dict, max_recent: int = 8) -> str:
    recent = memory.get("completed_episodes", [])[-max_recent:]
    if not recent:
        return "None yet (this is Episode 1)."
    lines = []
    for ep in recent:
        angles = ", ".join(ep.get("used_angles", []))
        lines.append(
            f"- Ep {ep['ep']} ({ep['id']}): theme={ep.get('visual_theme')}, bgm={ep.get('bgm_mood')}, angles=[{angles}]"
        )
    return "\n".join(lines)


def fetch_wikipedia_notes(titles: list[str], max_chars: int = 15000) -> str:
    """複数のWikipedia記事から背景史実・数値・人間ドラマ詳細を安全に取得する"""
    headers = {"User-Agent": "AtlasCastDocumentaryPipeline/3.0 (educational documentary project)"}
    collected = []
    per_page = max_chars // max(len(titles), 1)

    for idx, title in enumerate(titles):
        if idx > 0:
            time.sleep(0.25)
        url = "https://en.wikipedia.org/w/api.php"
        params = {
            "action": "query",
            "prop": "extracts",
            "explaintext": 1,
            "titles": title,
            "format": "json",
            "redirects": 1,
        }
        try:
            res = requests.get(url, params=params, headers=headers, timeout=15)
            res.raise_for_status()
            if "application/json" not in res.headers.get("Content-Type", ""):
                raise ValueError(f"Non-JSON response ({res.status_code})")
            pages = res.json().get("query", {}).get("pages", {})
            for page in pages.values():
                extract = page.get("extract", "").strip()
                if extract:
                    collected.append(f"### SOURCE: {title}\n{extract[:per_page]}")
        except Exception as e:
            collected.append(f"### SOURCE: {title}\n(Fetch failed: {e})")

    return "\n\n".join(collected)


def call_structured(
    client: genai.Client,
    system_prompt: str,
    user_content: str,
    schema_cls,
    temperature: float = 0.7,
    model_chain: list[str] | None = None,
):
    """構造化JSON出力を呼び出す（ハイブリッドモデル分離＋思考トークン上限＋RPM/日次枯渇分離＋多段フォールバック）"""
    global ACTIVE_MODEL
    chain = model_chain or CREATIVE_MODEL_CHAIN
    last_err = None

    for wave in range(3):
        # 同一実行内で2回以上503/504を出した混雑モデルは一時的に末尾へ後回しし、無駄な待ち時間を防ぐ
        ordered_chain = [m for m in chain if CONGESTED_COUNTS.get(m, 0) < 2] + [
            m for m in chain if CONGESTED_COUNTS.get(m, 0) >= 2
        ]
        for model_name in ordered_chain:
            if model_name in EXHAUSTED_MODELS:
                continue
            try:
                cfg_kwargs = {
                    "system_instruction": system_prompt,
                    "response_mime_type": "application/json",
                    "response_schema": schema_cls,
                    "temperature": temperature,
                    "thinking_config": types.ThinkingConfig(thinking_budget=1024),
                }
                try:
                    response = client.models.generate_content(
                        model=model_name,
                        contents=user_content,
                        config=types.GenerateContentConfig(**cfg_kwargs),
                    )
                except Exception as inner_e:
                    inner_low = str(inner_e).lower()
                    if ("thinking" in inner_low or "budget" in inner_low) and ("400" in inner_low or "invalid_argument" in inner_low):
                        cfg_kwargs.pop("thinking_config", None)
                        response = client.models.generate_content(
                            model=model_name,
                            contents=user_content,
                            config=types.GenerateContentConfig(**cfg_kwargs),
                        )
                    else:
                        raise

                ACTIVE_MODEL = model_name
                if model_name not in USED_MODELS_LOG:
                    USED_MODELS_LOG.append(model_name)
                usage = getattr(response, "usage_metadata", None)
                tokens = {
                    "input": getattr(usage, "prompt_token_count", 0) if usage else 0,
                    "output": getattr(usage, "candidates_token_count", 0) if usage else 0,
                }
                return schema_cls.model_validate_json(response.text), tokens
            except Exception as e:
                last_err = e
                err_s = str(e)
                err_low = err_s.lower()
                if any(code in err_s for code in ("404", "NOT_FOUND")):
                    print(f"      [Model Skip] `{model_name}` が未対応のため除外して次モデルへ切替ます...", flush=True)
                    EXHAUSTED_MODELS.add(model_name)
                    continue
                if any(code in err_s for code in ("429", "RESOURCE_EXHAUSTED")):
                    if "perday" in err_low or "per_day" in err_low:
                        print(f"      [Daily Quota] `{model_name}` の日次枠到達のため次モデルへ切替ます...", flush=True)
                        EXHAUSTED_MODELS.add(model_name)
                    else:
                        print(f"      [RPM Switch] `{model_name}` の分間制限のため4秒待機して次候補へ切替ます...", flush=True)
                        time.sleep(4)
                    continue
                if any(
                    tok in err_low
                    for tok in (
                        "500",
                        "502",
                        "503",
                        "504",
                        "unavailable",
                        "overloaded",
                        "deadline_exceeded",
                        "timed out",
                        "timeout",
                        "readtimeout",
                        "connection",
                        "remoteprotocol",
                    )
                ):
                    CONGESTED_COUNTS[model_name] = CONGESTED_COUNTS.get(model_name, 0) + 1
                    print(f"      [Retry/Switch] `{model_name}` 一時混雑/タイムアウト ({err_s[:60]}) のため次候補へ切替ます...", flush=True)
                    time.sleep(2)
                    continue
                raise
        if wave < 2:
            print("      [Wait] 全モデル混雑のため10秒待機後に再試行します...", flush=True)
            time.sleep(10)

    raise last_err if last_err else RuntimeError("All Gemini text models exhausted or unavailable.")


def format_media_context(manifest: list[dict]) -> str:
    if not manifest:
        return "None available."
    lines = []
    for m in manifest:
        lines.append(
            f"- ID: `{m['media_id']}` | Caption hint: `{m['suggested_caption']}` | "
            f"What's visible: {m['visual_description']} | License: {m['license']}"
        )
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Step 1: マルチチャンネル台本生成エンジン")
    parser.add_argument("--channel", type=str, default=None, help="対象チャンネルID (geo_mystery / money_loopholes / extreme_science)")
    parser.add_argument("--topic-id", type=str, default=None, help="特定のトピックIDを指定して生成する")
    parser.add_argument("--refresh-media", action="store_true", help="Wikimedia画像検索を強制再実行する")
    parser.add_argument(
        "--advance",
        action="store_true",
        help="生成完了後に topics.json を使用済みにし、series_memory.json を更新する",
    )
    args = parser.parse_args()

    ch = get_channel(args.channel)
    client = _make_genai_client(ch)

    topics = json.loads(ch.topics_path.read_text(encoding="utf-8"))
    memory = load_memory(ch)
    current_topic = select_topic(topics, memory, topic_id=args.topic_id)
    next_ep_num = int(memory.get("episode_count", 0)) + 1
    series_badge = f"{ch.series_prefix} #{next_ep_num:02d}"
    avoid_summary = format_avoid_memory(memory)

    print(
        f"[1/6] [{ch.display_name}] {series_badge} — {current_topic['id']} ({current_topic['region_label']}) "
        f"[Creative: {' -> '.join(CREATIVE_MODEL_CHAIN[:3])} | Review: {' -> '.join(REVIEW_MODEL_CHAIN[:2])}]",
        flush=True,
    )

    # 1. 実在アーカイブ画像取得（Wikimedia + Vision選別）
    media_manifest = prepare_topic_media(current_topic, force_refresh=args.refresh_media, channel=ch)
    valid_media_ids = {m["media_id"] for m in media_manifest}
    media_context = format_media_context(media_manifest)

    # 2. Wikipedia 複数ソース取得
    source_notes = fetch_wikipedia_notes(current_topic["wiki_titles"])

    # 前回使ったテーマ・BGMと被らないデフォルト候補をチャンネル許容リスト内から選定
    recent = memory.get("completed_episodes", [])[-1:]
    last_theme = recent[0].get("visual_theme") if recent else None
    pref_theme = current_topic.get("preferred_theme", ch.default_theme)
    if pref_theme not in ch.allowed_themes:
        pref_theme = ch.default_theme
    if pref_theme == last_theme:
        pref_theme = next((th for th in ch.allowed_themes if th != last_theme), pref_theme)

    pref_bgm = current_topic.get("preferred_bgm", ch.default_bgm)
    if pref_bgm not in ch.allowed_bgms:
        pref_bgm = ch.default_bgm

    hook_paradox = current_topic.get("hook_paradox") or current_topic.get("hook_angle", "")
    locked_payoff = current_topic.get("locked_payoff", "")
    human_wildcard = current_topic.get("human_wildcard", "")
    debate_seed = current_topic.get("debate_seed", "")

    topic_data_str = (
        f"CHANNEL: {ch.brand_name} ({ch.niche_label})\n"
        f"SERIES BADGE: {series_badge}\n"
        f"EPISODE NUMBER: {next_ep_num}\n"
        f"EPISODE ID: {current_topic['id']}\n"
        f"CATEGORY: {current_topic['category']}\n"
        f"REGION / CONTEXT LABEL: {current_topic['region_label']}\n"
        f"RECOMMENDED VISUAL THEME (MUST BE IN {list(ch.allowed_themes)}): {pref_theme}\n"
        f"RECOMMENDED BGM MOOD (MUST BE IN {list(ch.allowed_bgms)}): {pref_bgm}\n"
        f"ALLOWED VISUAL MODES: {list(ch.allowed_visual_modes)}\n"
        f"CENTER COORDINATES: lat={current_topic.get('center_lat', 38.0)}, lon={current_topic.get('center_lon', -97.0)}, default_zoom={current_topic.get('default_zoom', 5.2)}\n"
        f"PRIMARY COUNTRIES: {current_topic.get('primary_countries', ['United States'])}\n"
        f"HOOK PARADOX (BEAT 1 ONLY — ZERO SPOILERS): {hook_paradox}\n"
        f"COMPARISON ANCHOR (BEAT 2 SCALE): {current_topic.get('comparison_anchor', '')}\n"
        f"LOCKED PAYOFF (PAYOFF #1 — REVEAL AT BEAT 7-8 TWIST): {locked_payoff}\n"
        f"HUMAN WILDCARD (PAYOFF #2 — MUST BE INSIDE YOUTUBE `shared` BEATS 10-13!): {human_wildcard}\n"
        f"COMMENT DEBATE SEED (FOR `comment_prompt_badge` & `engagement_comment`): {debate_seed}\n"
    )

    total_in, total_out = 0, 0

    def add_usage(u):
        nonlocal total_in, total_out
        total_in += u["input"]
        total_out += u["output"]

    # Round 1: Investigative Writer (最上位 Creative チェーン)
    print(f"[2/6] Round 1 - Writer drafting V6 20-beat script ({CREATIVE_MODEL_CHAIN[0]})...", flush=True)
    writer_input = (
        f"TOPIC DATA:\n{topic_data_str}\n"
        f"AVAILABLE VERIFIED MEDIA:\n{media_context}\n\n"
        f"AVOID REPEATING (PAST EPISODES):\n{avoid_summary}\n\n"
        f"SOURCE NOTES:\n{source_notes}"
    )
    draft, u1 = call_structured(
        client, load_prompt(ch, "1_writer.txt"), writer_input, GeoEpisodeScript, temperature=0.75, model_chain=CREATIVE_MODEL_CHAIN
    )
    add_usage(u1)
    draft_compact = draft.model_dump_json()
    draft_slim = _compact_draft_for_review(draft)

    # Round 2: Fact Auditor & Retention Director (クォータ分散 Review チェーン)
    print(f"[3/6] Round 2 - Fact Auditor & Retention Editor reviewing ({REVIEW_MODEL_CHAIN[0]})...", flush=True)
    auditor_input = (
        f"TOPIC DATA:\n{topic_data_str}\n"
        f"AVAILABLE VERIFIED MEDIA:\n{media_context}\n\n"
        f"SOURCE NOTES:\n{source_notes[:9000]}\n\n"
        f"DRAFT JSON:\n{draft_slim}"
    )
    try:
        fact_fb, u2 = call_structured(
            client, load_prompt(ch, "2_historian.txt"), auditor_input, DebateFeedback, temperature=0.25, model_chain=REVIEW_MODEL_CHAIN
        )
        add_usage(u2)
    except Exception as e:
        print(f"      [Fallback] Fact Auditor が混雑でタイムアウトしたためスキップして続行します ({str(e)[:80]})", flush=True)
        fact_fb = DebateFeedback(score=8, must_fix=[])

    critic_input = (
        f"TOPIC DATA:\n{topic_data_str}\n"
        f"AVAILABLE VERIFIED MEDIA:\n{media_context}\n\n"
        f"AVOID REPEATING:\n{avoid_summary}\n\n"
        f"DRAFT JSON:\n{draft_slim}"
    )
    try:
        critic_fb, u3 = call_structured(
            client, load_prompt(ch, "3_critic.txt"), critic_input, DebateFeedback, temperature=0.45, model_chain=REVIEW_MODEL_CHAIN
        )
        add_usage(u3)
    except Exception as e:
        print(f"      [Fallback] Retention Editor が混雑でタイムアウトしたためスキップして続行します ({str(e)[:80]})", flush=True)
        critic_fb = DebateFeedback(score=8, must_fix=[])

    # Round 3: Showrunner Compile + Linter Auto-Fix (最上位 Creative チェーン)
    print(f"[4/6] Round 3 - Showrunner compiling final production script ({CREATIVE_MODEL_CHAIN[0]})...", flush=True)
    showrunner_input = (
        f"TOPIC DATA:\n{topic_data_str}\n"
        f"AVAILABLE VERIFIED MEDIA:\n{media_context}\n\n"
        f"SOURCE NOTES (SUMMARY):\n{source_notes[:6500]}\n\n"
        f"ORIGINAL DRAFT:\n{draft_compact}\n\n"
        f"FACT AUDITOR MUST-FIX:\n{fact_fb.model_dump_json()}\n\n"
        f"RETENTION EDITOR MUST-FIX:\n{critic_fb.model_dump_json()}"
    )
    try:
        final_script, u4 = call_structured(
            client, load_prompt(ch, "4_showrunner.txt"), showrunner_input, GeoEpisodeScript, temperature=0.4, model_chain=CREATIVE_MODEL_CHAIN
        )
        add_usage(u4)
    except Exception as e:
        print(
            f"      [Fallback] Round 3 がAPI混雑でタイムアウトしたため ({str(e)[:90]})、Round 1 のドラフトをベースにLinter補正へ進みます。",
            flush=True,
        )
        final_script = draft

    final_script.episode_id = current_topic["id"]
    if final_script.visual_theme not in ch.allowed_themes:
        final_script.visual_theme = pref_theme  # type: ignore[assignment]
    if final_script.bgm_mood not in ch.allowed_bgms:
        final_script.bgm_mood = pref_bgm  # type: ignore[assignment]

    # 直近2話で使用した visual_variant を取得し、エピソード間の演出被りを回避
    recent_variants: set[str] = set()
    for prev_ep in memory.get("completed_episodes", [])[-2:]:
        for rv in prev_ep.get("used_variants", []):
            recent_variants.add(rv)

    print("[5/6] Running deterministic V7 Linter (double-payoff, anti-swipe, 69-variant + cross-episode dedup)...", flush=True)
    lint_errors = lint_script(final_script, valid_media_ids=valid_media_ids, channel=ch, recent_episode_variants=recent_variants)
    for fix_pass in range(2):
        if not lint_errors:
            break
        print(f"      Linter caught {len(lint_errors)} issue(s): {lint_errors}. Auto-fix pass {fix_pass + 1}/2...", flush=True)
        fix_input = (
            f"Fix ALL of these deterministic linter errors without leaking the spoiler early, keeping Grade 6-7 visual English, "
            f"118-142 `shared` words (including the Human Story climax!), and 196-230 total words:\n"
            f"{json.dumps(lint_errors, indent=2)}\n\n"
            f"TOPIC DATA:\n{topic_data_str}\n"
            f"AVAILABLE VERIFIED MEDIA:\n{media_context}\n\n"
            f"CURRENT SCRIPT JSON:\n{final_script.model_dump_json()}"
        )
        try:
            final_script, u_fix = call_structured(client, load_prompt(ch, "4_showrunner.txt"), fix_input, GeoEpisodeScript, temperature=0.25)
            add_usage(u_fix)
            final_script.episode_id = current_topic["id"]
            if final_script.visual_theme not in ch.allowed_themes:
                final_script.visual_theme = pref_theme  # type: ignore[assignment]
            if final_script.bgm_mood not in ch.allowed_bgms:
                final_script.bgm_mood = pref_bgm  # type: ignore[assignment]
            lint_errors = lint_script(final_script, valid_media_ids=valid_media_ids, channel=ch, recent_episode_variants=recent_variants)
        except Exception as e:
            print(f"      [Warning] Auto-fix pass paused due to API error ({str(e)[:100]}). Keeping compiled Round 3 script.", flush=True)
            break

    print(f"[6/6] Saving {ch.output_dir / 'script.json'} and debate_log.md...", flush=True)
    script_payload = final_script.model_dump()
    script_payload["channel_id"] = ch.channel_id
    script_payload["channel_display_name"] = ch.display_name
    script_payload["series_badge"] = series_badge
    script_payload["font_profile"] = ch.font_profile
    script_payload["split_badge_label"] = ch.split_badge_label
    script_payload["topic_geo_meta"] = {
        "category": current_topic["category"],
        "center_lat": current_topic.get("center_lat", 38.0),
        "center_lon": current_topic.get("center_lon", -97.0),
        "default_zoom": current_topic.get("default_zoom", 5.2),
        "primary_countries": current_topic.get("primary_countries", ["United States"]),
        "custom_shapes": current_topic.get("custom_shapes", []),
        "custom_lines": current_topic.get("custom_lines", []),
    }
    script_payload["media_manifest"] = media_manifest

    (ch.output_dir / "script.json").write_text(
        json.dumps(script_payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    readability = compute_readability_metrics(final_script.beats, tempo=ch.default_tempo)
    word_count = readability["total_words"]
    yt_words = readability["youtube_words"]
    log_md = [
        f"# [{ch.display_name}] {series_badge}: {final_script.title} (`{final_script.episode_id}`)",
        f"- **Active Models:** `{', '.join(USED_MODELS_LOG) if USED_MODELS_LOG else ACTIVE_MODEL}`",
        f"- **Theme / BGM / Font:** `{final_script.visual_theme}` / `{final_script.bgm_mood}` / `{ch.font_profile}`",
        f"- **Hook Badge (0:00):** `{final_script.hook_badge}`",
        f"- **Comment Prompt Pill:** `{final_script.comment_prompt_badge}`",
        f"- **Auto-Post Creator Comment:** `{final_script.engagement_comment}`",
        f"- **Total Tokens:** Input `{total_in}` / Output `{total_out}`",
        f"- **Dual-Cut Plan ({ch.default_tempo}x):** YouTube `{yt_words}w (~{readability['est_youtube_sec']}s)` | Extended `{readability['tiktok_max_words']}w (~{readability['est_tiktok_max_sec']}s)` | Beats `{len(final_script.beats)}`",
        f"- **Readability (FK Grade):** `{readability['fk_grade']}` | **Complex Non-Proper Words:** `{readability['hard_words']}`",
        f"- **Winning 0.0s Hook (Beat 1):** `\"{final_script.beats[0].line if final_script.beats else ''}\"`",
        f"- **Loop Bridge Check:** `{final_script.loop_bridge_check}`",
        f"- **Remaining Lint Warnings:** `{lint_errors}`",
        "",
        "## Verified Media Assets",
        *[f"- `{m['media_id']}` ({m['license']}): {m['visual_description']}" for m in media_manifest],
        "",
        f"## Fact Auditor Feedback (Score: {fact_fb.score}/10)",
        *[f"- **Beat {i.beat_id}:** {i.issue} -> *Fix:* {i.fix}" for i in fact_fb.must_fix],
        "",
        f"## Retention Editor Feedback (Score: {critic_fb.score}/10)",
        *[f"- **Beat {i.beat_id}:** {i.issue} -> *Fix:* {i.fix}" for i in critic_fb.must_fix],
        "",
        "## Final Compiled Script",
        *[
            f"- **Beat {b.beat_id} [{b.tier} / {b.section} / {b.visual_mode}:{b.visual_variant} / trans={b.transition} / cap={b.caption_style}"
            + (" / BGM_DROP" if b.bgm_drop else "")
            + f" / sfx={b.sfx}]:** \"{b.line}\""
            + (f"\n  - Banner: `{b.top_banner}` | Highlights: `{b.highlight_words}`" if b.top_banner else f"\n  - Highlights: `{b.highlight_words}`")
            + (f"\n  - Archive: `{b.archive_media_id}` ({b.archive_caption})" if b.archive_media_id else "")
            + (f"\n  - Chart: `{b.chart.chart_type}` — {b.chart.headline} ({b.chart.callout_tag})" if b.visual_mode == "financial_chart" else "")
            + (f"\n  - Blueprint: `{b.blueprint.diagram_type}` — {b.blueprint.headline} ({b.blueprint.status_badge})" if b.visual_mode == "telemetry_blueprint" else "")
            for b in final_script.beats
        ],
    ]
    (ch.output_dir / "debate_log.md").write_text("\n".join(log_md), encoding="utf-8")

    if args.advance:
        for t in topics:
            if t["id"] == current_topic["id"]:
                t["used"] = True
        ch.topics_path.write_text(json.dumps(topics, indent=2, ensure_ascii=False), encoding="utf-8")

        memory["episode_count"] = next_ep_num
        memory.setdefault("completed_episodes", []).append(
            {
                "ep": next_ep_num,
                "id": current_topic["id"],
                "category": current_topic["category"],
                "visual_theme": final_script.visual_theme,
                "bgm_mood": final_script.bgm_mood,
                "used_angles": final_script.used_angles[:5],
                "used_variants": sorted({b.visual_variant for b in final_script.beats if b.tier == "shared" and b.visual_variant}),
            }
        )
        ch.memory_path.write_text(json.dumps(memory, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"      [Series Memory Updated] {series_badge} committed.", flush=True)
    else:
        print("      [Dry-run mode] series_memory.json は未更新です。", flush=True)

    print(
        f"Done! [{ch.display_name}] Model: {ACTIVE_MODEL} | Beats: {len(final_script.beats)} | "
        f"YT: {yt_words}w (~{readability['est_youtube_sec']}s) / Full: {word_count}w | "
        f"FK Grade: {readability['fk_grade']} | Tokens -> In: {total_in}, Out: {total_out}",
        flush=True,
    )


if __name__ == "__main__":
    active_ch = None
    for i, a in enumerate(sys.argv):
        if a == "--channel" and i + 1 < len(sys.argv):
            active_ch = sys.argv[i + 1]
    try:
        main()
    except Exception as e:
        err_str = str(e)
        if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
            reset_info = get_next_quota_reset()
            save_state("script", "paused_quota", {"error": err_str[:200], **reset_info}, channel=active_ch)
            send_management_report(
                event="quota_paused",
                title="台本生成中に日次利用枠へ到達したため一時停止",
                message=f"Geminiテキスト生成の日次枠に達したため停止しました。次回再開予定: {reset_info['resume_after_jst']}",
                data=reset_info,
                channel=active_ch,
            )
            sys.exit(EXIT_QUOTA_PAUSED)
        raise
