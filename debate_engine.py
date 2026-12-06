import sys
from notifier import EXIT_QUOTA_PAUSED, get_next_quota_reset, save_state, send_management_report
import argparse
import json
import os
from pathlib import Path
import requests
from dotenv import load_dotenv
from google import genai
from google.genai import types

from schemas import DebateFeedback, EpisodeScript
from linter import lint_script

load_dotenv()

API_KEY = os.environ.get("GEMINI_API_KEY")
if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing in .env")

MODEL_NAME = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
client = genai.Client(api_key=API_KEY)

ROOT = Path(__file__).parent
PROMPTS_DIR = ROOT / "prompts"
OUTPUT_DIR = ROOT / "output"
TOPICS_PATH = ROOT / "topics.json"
MEMORY_PATH = ROOT / "series_memory.json"
OUTPUT_DIR.mkdir(exist_ok=True)


def load_prompt(filename: str) -> str:
    return (PROMPTS_DIR / filename).read_text(encoding="utf-8")


def load_memory() -> dict:
    if MEMORY_PATH.exists():
        return json.loads(MEMORY_PATH.read_text(encoding="utf-8"))
    return {
        "episode_count": 0,
        "next_teased_topic_id": None,
        "next_teased_hook": "",
        "completed_episodes": [],
    }


def select_current_and_upcoming_topics(topics: list[dict], memory: dict) -> tuple[dict, dict | None]:
    """前回の次回予告に一致するテーマを確定し、さらに今回と別バイオームの次回予告先を選ぶ"""
    unused = [t for t in topics if not t.get("used")]
    if not unused:
        raise RuntimeError("topics.json の未使用テーマが空です。新しい時代テーマを追加してください。")

    # 1. 今回のテーマ決定（前回予告したIDがあれば最優先で一致させる）
    teased_id = memory.get("next_teased_topic_id")
    current = next((t for t in unused if t["id"] == teased_id), unused[0])

    # 2. 次回予告先の決定（今の時代とバイオームが違うテーマを優先して視覚的なメリハリを出す）
    remaining = [t for t in unused if t["id"] != current["id"]]
    if not remaining:
        upcoming = None
    else:
        diff_biome = [t for t in remaining if t["biome"] != current["biome"]]
        upcoming = diff_biome[0] if diff_biome else remaining[0]

    return current, upcoming


def format_avoid_memory(memory: dict, max_recent: int = 10) -> str:
    """トークン節約のため直近10話のネタタグと迷い込み方だけを極小テキスト化"""
    recent = memory.get("completed_episodes", [])[-max_recent:]
    if not recent:
        return "None yet (this is Episode 1)."
    lines = []
    for ep in recent:
        tropes = ", ".join(ep.get("used_tropes", []))
        lines.append(
            f"- Ep {ep['ep']} ({ep['era']}): entry='{ep.get('entry_transition', '')}' | used_tropes=[{tropes}]"
        )
    return "\n".join(lines)


def fetch_wikipedia_notes(titles: list[str], max_chars: int = 8000) -> str:
    headers = {"User-Agent": "TomHistoryPipeline/1.0 (personal educational project)"}
    collected = []
    per_page = max_chars // max(len(titles), 1)

    for title in titles:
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
            pages = res.json().get("query", {}).get("pages", {})
            for page in pages.values():
                extract = page.get("extract", "").strip()
                if extract:
                    collected.append(f"### SOURCE: {title}\n{extract[:per_page]}")
        except Exception as e:
            collected.append(f"### SOURCE: {title}\n(Fetch failed: {e})")

    return "\n\n".join(collected)


def call_structured(system_prompt: str, user_content: str, schema_cls, temperature: float = 0.7):
    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=user_content,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            response_mime_type="application/json",
            response_schema=schema_cls,
            temperature=temperature,
        ),
    )
    usage = getattr(response, "usage_metadata", None)
    tokens = {
        "input": getattr(usage, "prompt_token_count", 0) if usage else 0,
        "output": getattr(usage, "candidates_token_count", 0) if usage else 0,
    }
    return schema_cls.model_validate_json(response.text), tokens


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--advance",
        action="store_true",
        help="生成完了後に topics.json を使用済みにし、series_memory.json へ次回予告と使用ネタを記録する",
    )
    args = parser.parse_args()

    topics = json.loads(TOPICS_PATH.read_text(encoding="utf-8"))
    memory = load_memory()
    current_topic, upcoming_topic = select_current_and_upcoming_topics(topics, memory)

    next_ep_num = memory["episode_count"] + 1
    avoid_summary = format_avoid_memory(memory)
    prev_cliffhanger = memory.get("next_teased_hook") or "None (Episode 1: Tom simply takes a wrong turn in modern life)."
    upcoming_info = (
        f"{upcoming_topic['era_label']} (hint: {upcoming_topic.get('teaser_seed', '')})"
        if upcoming_topic
        else "A mystery historical era (ask viewers to vote in the comments!)"
    )

    print(f"[1/5] Ep {next_ep_num}: {current_topic['era_label']} -> Next Teaser: {upcoming_topic['era_label'] if upcoming_topic else 'TBD'}")
    source_notes = fetch_wikipedia_notes(current_topic["wiki_titles"])

    total_in, total_out = 0, 0
    def add_usage(u):
        nonlocal total_in, total_out
        total_in += u["input"]
        total_out += u["output"]

    # Round 1: Writer
    print("[2/5] Round 1 - Writer drafting fast-paced 90s script...")
    writer_input = (
        f"EPISODE NUMBER: {next_ep_num}\n"
        f"EPISODE ID: {current_topic['id']}\n"
        f"ERA: {current_topic['era_label']}\n"
        f"BIOME: {current_topic['biome']}\n"
        f"PREMISE: {current_topic['premise']}\n"
        f"PREVIOUS CLIFFHANGER TO CONTINUE FROM: {prev_cliffhanger}\n"
        f"UPCOMING TEASER ERA (MUST TEASE AT OUTRO): {upcoming_info}\n\n"
        f"AVOID REPEATING (PAST EPISODES):\n{avoid_summary}\n\n"
        f"SOURCE NOTES:\n{source_notes}"
    )
    draft, u1 = call_structured(load_prompt("1_writer.txt"), writer_input, EpisodeScript, temperature=0.8)
    add_usage(u1)

    draft_compact = draft.model_dump_json()

    # Round 2: Historian & Viral Critic
    print("[3/5] Round 2 - Historian & Viral Critic debating...")
    hist_input = f"SOURCE NOTES:\n{source_notes}\n\nDRAFT JSON:\n{draft_compact}"
    historian_fb, u2 = call_structured(load_prompt("2_historian.txt"), hist_input, DebateFeedback, temperature=0.3)
    add_usage(u2)

    critic_input = (
        f"ERA: {current_topic['era_label']}\n"
        f"UPCOMING TEASER ERA: {upcoming_info}\n"
        f"AVOID REPEATING:\n{avoid_summary}\n\n"
        f"DRAFT JSON:\n{draft_compact}"
    )
    critic_fb, u3 = call_structured(load_prompt("3_critic.txt"), critic_input, DebateFeedback, temperature=0.5)
    add_usage(u3)

    # Round 3: Showrunner Compile + Linter Auto-Fix
    print("[4/5] Round 3 - Showrunner compiling final script...")
    showrunner_input = (
        f"UPCOMING TEASER ERA (MUST TEASE AT OUTRO): {upcoming_info}\n"
        f"AVOID REPEATING:\n{avoid_summary}\n\n"
        f"SOURCE NOTES:\n{source_notes}\n\n"
        f"ORIGINAL DRAFT:\n{draft_compact}\n\n"
        f"HISTORIAN MUST-FIX:\n{historian_fb.model_dump_json()}\n\n"
        f"VIRAL CRITIC MUST-FIX:\n{critic_fb.model_dump_json()}"
    )
    final_script, u4 = call_structured(load_prompt("4_showrunner.txt"), showrunner_input, EpisodeScript, temperature=0.5)
    add_usage(u4)

    upcoming_label = upcoming_topic["era_label"] if upcoming_topic else ""
    lint_errors = lint_script(final_script, upcoming_label)
    if lint_errors:
        print(f"      Linter caught {len(lint_errors)} issue(s). Running auto-fix pass...")
        fix_input = (
            f"Fix ONLY these deterministic linter errors without losing comedic punch or historical accuracy:\n"
            f"{json.dumps(lint_errors, indent=2)}\n\n"
            f"UPCOMING TEASER ERA: {upcoming_info}\n\n"
            f"CURRENT SCRIPT JSON:\n{final_script.model_dump_json()}"
        )
        final_script, u5 = call_structured(load_prompt("4_showrunner.txt"), fix_input, EpisodeScript, temperature=0.3)
        add_usage(u5)
        lint_errors = lint_script(final_script, upcoming_label)

    # 出力保存
    print("[5/5] Saving output/script.json and output/debate_log.md...")
    (OUTPUT_DIR / "script.json").write_text(final_script.model_dump_json(indent=2), encoding="utf-8")

    word_count = sum(len(b.line.split()) for b in final_script.beats)
    cast_lines = [
        f"- `{n.npc_id}` ({n.role_label}) — Voice: `{n.voice_archetype}`, Accent: `{n.accent_hint}`, Visual: `{n.visual_style}`"
        for n in final_script.npc_cast
    ]
    log_md = [
        f"# Ep {next_ep_num} Debate Log: {final_script.title} ({final_script.era_label})",
        f"- **Model:** `{MODEL_NAME}`",
        f"- **Total Tokens:** Input `{total_in}` / Output `{total_out}`",
        f"- **Final Beats:** `{len(final_script.beats)}` | **Total Words:** `{word_count}`",
        f"- **Entry Transition:** `{final_script.entry_transition}`",
        f"- **Recorded Tropes (Dedupe):** `{final_script.used_tropes}`",
        f"- **Next Teased Era:** `{upcoming_label or 'None'}` -> \"{final_script.next_episode_teaser_line}\"",
        f"- **Remaining Lint Warnings:** `{lint_errors}`",
        "",
        "## NPC Cast",
        *cast_lines,
        "",
        f"## Historian Feedback (Score: {historian_fb.score}/10)",
        *[f"- **Beat {i.beat_id}:** {i.issue} -> *Fix:* {i.fix}" for i in historian_fb.must_fix],
        "",
        f"## Viral Critic Feedback (Score: {critic_fb.score}/10)",
        *[f"- **Beat {i.beat_id}:** {i.issue} -> *Fix:* {i.fix}" for i in critic_fb.must_fix],
        "",
        "## Final Compiled Script",
        *[
            f"- **Beat {b.beat_id} [{b.section} / {b.speaker}{':' + b.npc_id if b.speaker == 'npc' else ''} / {b.camera}]:** \"{b.line}\" "
            f"(Style: `{b.voice_style}`, Pause: `{b.pause_after_ms}ms`, SFX: `{b.sfx}`, Diagram: `{b.diagram.type}`)"
            + (f"\n  - **[NOTE]:** {b.history_note}" if b.history_note.strip() else "")
            for b in final_script.beats
        ],
    ]
    (OUTPUT_DIR / "debate_log.md").write_text("\n".join(log_md), encoding="utf-8")

    # --advance 指定時のみシリーズ記憶と使用済みフラグを確定更新
    if args.advance:
        for t in topics:
            if t["id"] == current_topic["id"]:
                t["used"] = True
        TOPICS_PATH.write_text(json.dumps(topics, indent=2, ensure_ascii=False), encoding="utf-8")

        memory["episode_count"] = next_ep_num
        memory["next_teased_topic_id"] = upcoming_topic["id"] if upcoming_topic else None
        memory["next_teased_hook"] = final_script.next_episode_teaser_line
        memory["completed_episodes"].append({
            "ep": next_ep_num,
            "id": current_topic["id"],
            "era": final_script.era_label,
            "biome": final_script.biome,
            "entry_transition": final_script.entry_transition,
            "used_tropes": final_script.used_tropes[:5],
            "next_teased_id": upcoming_topic["id"] if upcoming_topic else None,
        })
        MEMORY_PATH.write_text(json.dumps(memory, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"      [Series Memory Updated] Ep {next_ep_num} committed. Next up -> {upcoming_label}")
    else:
        print("      [Dry-run mode] series_memory.json は未更新です。確定して次話へ進める時は --advance を付けて実行してください。")

    print(f"Done! Total tokens -> Input: {total_in}, Output: {total_out}")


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