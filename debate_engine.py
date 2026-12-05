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

MODEL_NAME = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
client = genai.Client(api_key=API_KEY)

ROOT = Path(__file__).parent
PROMPTS_DIR = ROOT / "prompts"
OUTPUT_DIR = ROOT / "output"
OUTPUT_DIR.mkdir(exist_ok=True)


def load_prompt(filename: str) -> str:
    return (PROMPTS_DIR / filename).read_text(encoding="utf-8")


def fetch_wikipedia_notes(titles: list[str], max_chars: int = 7500) -> str:
    """英語版Wikipediaから一次資料の本文のみを軽量取得（トークン節約のため上限カット）"""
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
                    snippet = extract[:per_page]
                    collected.append(f"### SOURCE: {title}\n{snippet}")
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
    topics = json.loads((ROOT / "topics.json").read_text(encoding="utf-8"))
    topic = next((t for t in topics if not t.get("used")), topics[0])

    print(f"[1/5] Fetching primary source notes for: {topic['era_label']}...")
    source_notes = fetch_wikipedia_notes(topic["wiki_titles"])

    total_in, total_out = 0, 0
    def add_usage(u):
        nonlocal total_in, total_out
        total_in += u["input"]
        total_out += u["output"]

    # Round 1: Writer
    print("[2/5] Round 1 - Writer drafting 90s script...")
    writer_input = (
        f"EPISODE ID: {topic['id']}\n"
        f"ERA: {topic['era_label']}\n"
        f"BIOME: {topic['biome']}\n"
        f"PREMISE: {topic['premise']}\n\n"
        f"SOURCE NOTES:\n{source_notes}"
    )
    draft, u1 = call_structured(load_prompt("1_writer.txt"), writer_input, EpisodeScript, temperature=0.8)
    add_usage(u1)

    draft_compact = draft.model_dump_json()

    # Round 2: Historian & Viral Critic (差分のみ出力でトークン節約)
    print("[3/5] Round 2 - Historian & Viral Critic debating...")
    hist_input = f"SOURCE NOTES:\n{source_notes}\n\nDRAFT JSON:\n{draft_compact}"
    historian_fb, u2 = call_structured(load_prompt("2_historian.txt"), hist_input, DebateFeedback, temperature=0.3)
    add_usage(u2)

    critic_input = f"ERA: {topic['era_label']}\n\nDRAFT JSON:\n{draft_compact}"
    critic_fb, u3 = call_structured(load_prompt("3_critic.txt"), critic_input, DebateFeedback, temperature=0.5)
    add_usage(u3)

    # Round 3: Showrunner Compile + Linter Auto-Fix Loop
    print("[4/5] Round 3 - Showrunner compiling final script...")
    showrunner_input = (
        f"SOURCE NOTES:\n{source_notes}\n\n"
        f"ORIGINAL DRAFT:\n{draft_compact}\n\n"
        f"HISTORIAN MUST-FIX:\n{historian_fb.model_dump_json()}\n\n"
        f"VIRAL CRITIC MUST-FIX:\n{critic_fb.model_dump_json()}"
    )
    final_script, u4 = call_structured(load_prompt("4_showrunner.txt"), showrunner_input, EpisodeScript, temperature=0.5)
    add_usage(u4)

    lint_errors = lint_script(final_script)
    if lint_errors:
        print(f"      Linter caught {len(lint_errors)} issue(s). Running 1 auto-fix pass...")
        fix_input = (
            f"Fix ONLY these deterministic linter errors without breaking historical accuracy:\n"
            f"{json.dumps(lint_errors, indent=2)}\n\n"
            f"CURRENT SCRIPT JSON:\n{final_script.model_dump_json()}"
        )
        final_script, u5 = call_structured(load_prompt("4_showrunner.txt"), fix_input, EpisodeScript, temperature=0.3)
        add_usage(u5)
        lint_errors = lint_script(final_script)

    # 出力保存
    print("[5/5] Saving output/script.json and output/debate_log.md...")
    script_path = OUTPUT_DIR / "script.json"
    script_path.write_text(final_script.model_dump_json(indent=2), encoding="utf-8")

    word_count = sum(len(b.line.split()) for b in final_script.beats)
    log_md = [
        f"# Debate Log: {final_script.title} ({final_script.era_label})",
        f"- **Model:** `{MODEL_NAME}`",
        f"- **Total Tokens:** Input `{total_in}` / Output `{total_out}`",
        f"- **Final Beats:** `{len(final_script.beats)}` | **Total Words:** `{word_count}` (~{round(word_count / 2.6)}s)",
        f"- **Remaining Lint Warnings:** `{lint_errors}`",
        "",
        "## Historian Feedback (Score: " + str(historian_fb.score) + "/10)",
        *[f"- **Beat {i.beat_id}:** {i.issue} -> *Fix:* {i.fix}" for i in historian_fb.must_fix],
        "",
        "## Viral Critic Feedback (Score: " + str(critic_fb.score) + "/10)",
        *[f"- **Beat {i.beat_id}:** {i.issue} -> *Fix:* {i.fix}" for i in critic_fb.must_fix],
        "",
        "## Final Compiled Script",
        *[
            f"- **Beat {b.beat_id} [{b.section} / {b.speaker} / {b.camera}]:** \"{b.line}\" "
            f"(SFX: `{b.sfx}`, Diagram: `{b.diagram.type}`)"
            for b in final_script.beats
        ],
    ]
    (OUTPUT_DIR / "debate_log.md").write_text("\n".join(log_md), encoding="utf-8")
    print(f"Done! Total tokens -> Input: {total_in}, Output: {total_out}")


if __name__ == "__main__":
    main()