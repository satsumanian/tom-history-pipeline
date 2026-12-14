"""Step 1: 地理・歴史ミステリー台本生成エンジン

トピック選択 -> Wikimedia実在写真取得＆Vision選定 -> Wikipedia複数記事取得 ->
3ラウンド討論（Writer / Fact Auditor & Retention Editor / Showrunner）->
Linter検証＆自動修正 を実行し、output/script.json と output/debate_log.md を出力する。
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

from linter import compute_readability_metrics, lint_script, strip_vocal_tags
from media_fetcher import prepare_topic_media
from notifier import EXIT_QUOTA_PAUSED, get_next_quota_reset, save_state, send_management_report
from schemas import DebateFeedback, GeoEpisodeScript

load_dotenv()

API_KEY = (os.environ.get("GEMINI_API_KEY") or "").strip().strip('"').strip("'")
if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing in .env")

PRIMARY_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
MODEL_CHAIN = [PRIMARY_MODEL]
for fallback_m in (
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3-flash-preview",
):
    if fallback_m not in MODEL_CHAIN:
        MODEL_CHAIN.append(fallback_m)

ACTIVE_MODEL = MODEL_CHAIN[0]
EXHAUSTED_MODELS: set[str] = set()

# 20ビートJSON生成時の思考トークン肥大化による504を防ぐため180秒確保し、SDK内部リトライを抑えて即座に別モデルへ切り替える
client = genai.Client(
    api_key=API_KEY,
    http_options=types.HttpOptions(
        timeout=180000,
        retry_options=types.HttpRetryOptions(attempts=1),
    ),
)

ROOT = Path(__file__).parent
PROMPTS_DIR = ROOT / "prompts"
OUTPUT_DIR = ROOT / "output"
TOPICS_PATH = ROOT / "topics.json"
MEMORY_PATH = ROOT / "series_memory.json"
OUTPUT_DIR.mkdir(exist_ok=True)

ALL_THEMES = ["tactical_dark", "vintage_parchment", "satellite_earth", "editorial_vox", "cold_alert"]
ALL_BGMS = ["mystery_pulse", "tense_geopolitics", "cinematic_discovery", "quirky_investigative", "arctic_ambient"]


def load_prompt(filename: str) -> str:
    return (PROMPTS_DIR / filename).read_text(encoding="utf-8")


def load_memory() -> dict:
    if MEMORY_PATH.exists():
        return json.loads(MEMORY_PATH.read_text(encoding="utf-8"))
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
    headers = {"User-Agent": "GeoMysteryPipeline/2.0 (educational documentary project)"}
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


def call_structured(system_prompt: str, user_content: str, schema_cls, temperature: float = 0.7):
    """構造化JSON出力を呼び出す（思考トークン上限1024＋一時RPM制限と日次枯渇の分離＋8モデル巡回フォールバック）"""
    global ACTIVE_MODEL
    last_err = None

    for wave in range(3):
        for model_name in MODEL_CHAIN:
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
                    # thinking_config 非対応モデルの場合は思考設定を外して即座に再実行
                    if "thinking" in str(inner_e).lower() and "400" in str(inner_e):
                        cfg_kwargs.pop("thinking_config", None)
                        response = client.models.generate_content(
                            model=model_name,
                            contents=user_content,
                            config=types.GenerateContentConfig(**cfg_kwargs),
                        )
                    else:
                        raise

                ACTIVE_MODEL = model_name
                usage = getattr(response, "usage_metadata", None)
                tokens = {
                    "input": getattr(usage, "prompt_token_count", 0) if usage else 0,
                    "output": getattr(usage, "candidates_token_count", 0) if usage else 0,
                }
                return schema_cls.model_validate_json(response.text), tokens
            except Exception as e:
                last_err = e
                err_s = str(e)
                if any(code in err_s for code in ("404", "NOT_FOUND")):
                    print(f"      [Model Skip] `{model_name}` が未対応のため除外して次モデルへ切替ます...", flush=True)
                    EXHAUSTED_MODELS.add(model_name)
                    continue
                if any(code in err_s for code in ("429", "RESOURCE_EXHAUSTED")):
                    if "PerDay" in err_s or "per_day" in err_s.lower():
                        print(f"      [Daily Quota] `{model_name}` の日次枠到達のため次モデルへ切替ます...", flush=True)
                        EXHAUSTED_MODELS.add(model_name)
                    else:
                        # 1分あたりRPM制限の場合はモデルを永久除外せず、次ラウンドでも再利用できるようにする
                        print(f"      [RPM Switch] `{model_name}` の分間制限のため4秒待機して次候補へ切替ます...", flush=True)
                        time.sleep(4)
                    continue
                if any(code in err_s for code in ("500", "502", "503", "504", "UNAVAILABLE", "overloaded", "DEADLINE_EXCEEDED")):
                    print(f"      [Retry/Switch] `{model_name}` 一時混雑/タイムアウトのため次候補へ切替ます...", flush=True)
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
    parser = argparse.ArgumentParser()
    parser.add_argument("--topic-id", type=str, default=None, help="特定のトピックIDを指定して生成する")
    parser.add_argument("--refresh-media", action="store_true", help="Wikimedia画像検索を強制再実行する")
    parser.add_argument(
        "--advance",
        action="store_true",
        help="生成完了後に topics.json を使用済みにし、series_memory.json を更新する",
    )
    args = parser.parse_args()

    topics = json.loads(TOPICS_PATH.read_text(encoding="utf-8"))
    memory = load_memory()
    current_topic = select_topic(topics, memory, topic_id=args.topic_id)
    next_ep_num = memory["episode_count"] + 1
    avoid_summary = format_avoid_memory(memory)

    print(
        f"[1/6] Ep {next_ep_num}: {current_topic['id']} ({current_topic['region_label']}) "
        f"[Models: {' -> '.join(MODEL_CHAIN)}]",
        flush=True,
    )

    # 1. 実在アーカイブ画像取得（Wikimedia + Vision選別）
    media_manifest = prepare_topic_media(current_topic, force_refresh=args.refresh_media)
    valid_media_ids = {m["media_id"] for m in media_manifest}
    media_context = format_media_context(media_manifest)

    # 2. Wikipedia 複数ソース取得
    source_notes = fetch_wikipedia_notes(current_topic["wiki_titles"])

    # 前回使ったテーマ・BGMと被らないデフォルト候補を提示
    recent = memory.get("completed_episodes", [])[-1:]
    last_theme = recent[0].get("visual_theme") if recent else None
    pref_theme = current_topic.get("preferred_theme", "tactical_dark")
    if pref_theme == last_theme:
        pref_theme = next((th for th in ALL_THEMES if th != last_theme), pref_theme)
    pref_bgm = current_topic.get("preferred_bgm", "mystery_pulse")

    hook_paradox = current_topic.get("hook_paradox") or current_topic.get("hook_angle", "")
    locked_payoff = current_topic.get("locked_payoff", "")
    human_wildcard = current_topic.get("human_wildcard", "")

    topic_data_str = (
        f"EPISODE NUMBER: {next_ep_num}\n"
        f"EPISODE ID: {current_topic['id']}\n"
        f"CATEGORY: {current_topic['category']}\n"
        f"REGION LABEL: {current_topic['region_label']}\n"
        f"RECOMMENDED VISUAL THEME: {pref_theme}\n"
        f"RECOMMENDED BGM MOOD: {pref_bgm}\n"
        f"CENTER COORDINATES: lat={current_topic['center_lat']}, lon={current_topic['center_lon']}, default_zoom={current_topic['default_zoom']}\n"
        f"PRIMARY COUNTRIES: {current_topic['primary_countries']}\n"
        f"HOOK PARADOX (BEAT 1 ONLY — ZERO SPOILERS): {hook_paradox}\n"
        f"COMPARISON ANCHOR (BEAT 2 SCALE): {current_topic['comparison_anchor']}\n"
        f"LOCKED PAYOFF (DO NOT REVEAL UNTIL BEAT 8-9 / ~65% TWIST): {locked_payoff}\n"
        f"HUMAN WILDCARD (LATE SECOND PEAK IN BEATS 10-12): {human_wildcard}\n"
    )

    total_in, total_out = 0, 0

    def add_usage(u):
        nonlocal total_in, total_out
        total_in += u["input"]
        total_out += u["output"]

    # Round 1: Investigative Writer
    print("[2/6] Round 1 - Writer drafting 18-beat Dual-Cut (YouTube ~42s + TikTok 64s+) script...", flush=True)
    writer_input = (
        f"TOPIC DATA:\n{topic_data_str}\n"
        f"AVAILABLE VERIFIED MEDIA:\n{media_context}\n\n"
        f"AVOID REPEATING (PAST EPISODES):\n{avoid_summary}\n\n"
        f"SOURCE NOTES:\n{source_notes}"
    )
    draft, u1 = call_structured(load_prompt("1_writer.txt"), writer_input, GeoEpisodeScript, temperature=0.75)
    add_usage(u1)
    draft_compact = draft.model_dump_json()

    # Round 2: Geo Fact Auditor & Retention Director
    print("[3/6] Round 2 - Fact Auditor & Retention Editor reviewing script...", flush=True)
    auditor_input = (
        f"TOPIC DATA:\n{topic_data_str}\n"
        f"AVAILABLE VERIFIED MEDIA:\n{media_context}\n\n"
        f"SOURCE NOTES:\n{source_notes}\n\n"
        f"DRAFT JSON:\n{draft_compact}"
    )
    fact_fb, u2 = call_structured(load_prompt("2_historian.txt"), auditor_input, DebateFeedback, temperature=0.25)
    add_usage(u2)

    critic_input = (
        f"TOPIC DATA:\n{topic_data_str}\n"
        f"AVAILABLE VERIFIED MEDIA:\n{media_context}\n\n"
        f"AVOID REPEATING:\n{avoid_summary}\n\n"
        f"DRAFT JSON:\n{draft_compact}"
    )
    critic_fb, u3 = call_structured(load_prompt("3_critic.txt"), critic_input, DebateFeedback, temperature=0.45)
    add_usage(u3)

    # Round 3: Showrunner Compile + Linter Auto-Fix
    print("[4/6] Round 3 - Showrunner compiling final production script...", flush=True)
    showrunner_input = (
        f"TOPIC DATA:\n{topic_data_str}\n"
        f"AVAILABLE VERIFIED MEDIA:\n{media_context}\n\n"
        f"SOURCE NOTES (SUMMARY):\n{source_notes[:6500]}\n\n"
        f"ORIGINAL DRAFT:\n{draft_compact}\n\n"
        f"FACT AUDITOR MUST-FIX:\n{fact_fb.model_dump_json()}\n\n"
        f"RETENTION EDITOR MUST-FIX:\n{critic_fb.model_dump_json()}"
    )
    try:
        final_script, u4 = call_structured(load_prompt("4_showrunner.txt"), showrunner_input, GeoEpisodeScript, temperature=0.4)
        add_usage(u4)
    except Exception as e:
        print(
            f"      [Fallback] Round 3 がAPI混雑でタイムアウトしたため ({str(e)[:90]})、Round 1 の完成ドラフトをベースにLinter補正へ進みます。",
            flush=True,
        )
        final_script = draft

    # 座標・ID・テーマの整合性最終保証
    final_script.episode_id = current_topic["id"]
    if not final_script.visual_theme:
        final_script.visual_theme = pref_theme

    print("[5/6] Running deterministic V4 Linter (1min+ length, anti-spoiler, FK Grade 6-7 guard)...", flush=True)
    lint_errors = lint_script(final_script, valid_media_ids=valid_media_ids)
    for fix_pass in range(2):
        if not lint_errors:
            break
        print(f"      Linter caught {len(lint_errors)} issue(s): {lint_errors}. Auto-fix pass {fix_pass + 1}/2...", flush=True)
        fix_input = (
            f"Fix ALL of these deterministic linter errors without leaking the spoiler early, keeping Grade 6.0-7.5 visual English and 184-206 total spoken words:\n"
            f"{json.dumps(lint_errors, indent=2)}\n\n"
            f"TOPIC DATA:\n{topic_data_str}\n"
            f"AVAILABLE VERIFIED MEDIA:\n{media_context}\n\n"
            f"CURRENT SCRIPT JSON:\n{final_script.model_dump_json()}"
        )
        try:
            final_script, u_fix = call_structured(load_prompt("4_showrunner.txt"), fix_input, GeoEpisodeScript, temperature=0.25)
            add_usage(u_fix)
            final_script.episode_id = current_topic["id"]
            if not final_script.visual_theme:
                final_script.visual_theme = pref_theme
            lint_errors = lint_script(final_script, valid_media_ids=valid_media_ids)
        except Exception as e:
            print(f"      [Warning] Auto-fix pass paused due to API error ({str(e)[:100]}). Keeping compiled Round 3 script.", flush=True)
            break

    print("[6/6] Saving output/script.json and output/debate_log.md...", flush=True)
    script_payload = final_script.model_dump()
    script_payload["topic_geo_meta"] = {
        "category": current_topic["category"],
        "center_lat": current_topic["center_lat"],
        "center_lon": current_topic["center_lon"],
        "default_zoom": current_topic["default_zoom"],
        "primary_countries": current_topic["primary_countries"],
        "custom_shapes": current_topic.get("custom_shapes", []),
        "custom_lines": current_topic.get("custom_lines", []),
    }
    script_payload["media_manifest"] = media_manifest

    (OUTPUT_DIR / "script.json").write_text(
        json.dumps(script_payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    readability = compute_readability_metrics(final_script.beats)
    word_count = readability["total_words"]
    yt_words = readability["youtube_words"]
    log_md = [
        f"# Ep {next_ep_num} Geo Mystery Log: {final_script.title} (`{final_script.episode_id}`)",
        f"- **Active Model:** `{ACTIVE_MODEL}`",
        f"- **Theme / BGM Mood:** `{final_script.visual_theme}` / `{final_script.bgm_mood}`",
        f"- **Hook Badge (0:00):** `{final_script.hook_badge}`",
        f"- **Total Tokens:** Input `{total_in}` / Output `{total_out}`",
        f"- **Dual-Cut Plan (1.14x):** YouTube `{yt_words}w (~{readability['est_youtube_sec']}s)` | TikTok `{readability['tiktok_base_words']}-{readability['tiktok_max_words']}w (~{readability['est_tiktok_sec']}-{readability['est_tiktok_max_sec']}s)` | Total Beats `{len(final_script.beats)}`",
        f"- **Readability (FK Grade):** `{readability['fk_grade']}` ({readability['words_per_sentence']} w/sent, {readability['syllables_per_word']} syl/w) | **Complex Non-Proper Words:** `{readability['hard_words']}`",
        f"- **Hook Shootout Candidates:** `{final_script.hook_candidates}`",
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
            f"- **Beat {b.beat_id} [{b.tier} / {b.section} / {b.visual_mode} / trans={b.transition} / cap={b.caption_style}"
            + (" / BGM_DROP" if b.bgm_drop else "")
            + f" / sfx={b.sfx}]:** \"{b.line}\""
            + (f"\n  - Banner: `{b.top_banner}`" if b.top_banner else "")
            + (f"\n  - Archive: `{b.archive_media_id}` ({b.archive_caption})" if b.archive_media_id else "")
            + (f"\n  - Document: `{b.document.doc_header}` [{b.document.highlighted_phrase}]" if b.visual_mode == "document_highlight" else "")
            + (f"\n  - Compare: `{b.compare.compare_type}` — {b.compare.headline}" if b.visual_mode == "scale_compare" else "")
            for b in final_script.beats
        ],
    ]
    (OUTPUT_DIR / "debate_log.md").write_text("\n".join(log_md), encoding="utf-8")

    if args.advance:
        for t in topics:
            if t["id"] == current_topic["id"]:
                t["used"] = True
        TOPICS_PATH.write_text(json.dumps(topics, indent=2, ensure_ascii=False), encoding="utf-8")

        memory["episode_count"] = next_ep_num
        memory["completed_episodes"].append(
            {
                "ep": next_ep_num,
                "id": current_topic["id"],
                "category": current_topic["category"],
                "visual_theme": final_script.visual_theme,
                "bgm_mood": final_script.bgm_mood,
                "used_angles": final_script.used_angles[:5],
            }
        )
        MEMORY_PATH.write_text(json.dumps(memory, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"      [Series Memory Updated] Ep {next_ep_num} committed.", flush=True)
    else:
        print("      [Dry-run mode] series_memory.json は未更新です。", flush=True)

    print(
        f"Done! Active Model: {ACTIVE_MODEL} | Beats: {len(final_script.beats)} | "
        f"YT: {yt_words}w (~{readability['est_youtube_sec']}s) / TT: {word_count}w (~{readability['est_tiktok_max_sec']}s) | "
        f"FK Grade: {readability['fk_grade']} | Tokens -> In: {total_in}, Out: {total_out}",
        flush=True,
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        err_str = str(e)
        if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
            reset_info = get_next_quota_reset()
            save_state("script", "paused_quota", {"error": err_str[:200], **reset_info})
            send_management_report(
                event="quota_paused",
                title="台本生成中に日次利用枠へ到達したため一時停止",
                message=f"Geminiテキスト生成の日次枠に達したため停止しました。次回再開予定: {reset_info['resume_after_jst']}",
                data=reset_info,
            )
            sys.exit(EXIT_QUOTA_PAUSED)
        raise
