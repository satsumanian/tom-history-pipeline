import re
from schemas import EpisodeScript

BANNED_CLICHES = [
    r"\bdelve into\b",
    r"\btapestry\b",
    r"\bhidden gem\b",
    r"\bin the heart of\b",
    r"\bbustling streets\b",
    r"\bimmerse yourself\b",
    r"\brich cultural heritage\b",
    r"\blet's dive in\b",
    r"\bfast forward\b",
    r"\blike and subscribe\b",
]


def lint_script(script: EpisodeScript) -> list[str]:
    errors: list[str] = []

    # ビート数のチェック（旧スキーマの min_length=14, max_length=22 の代替）
    if len(script.beats) < 14:
        errors.append(f"Too few beats ({len(script.beats)}). Split into 16-20 beats for 90s pacing.")
    elif len(script.beats) > 22:
        errors.append(f"Too many beats ({len(script.beats)}). Consolidate to 16-20 beats.")

    full_text = " ".join(b.line for b in script.beats)
    total_words = len(full_text.split())

    # 90秒尺の目安: 約200〜260語
    if total_words < 190:
        errors.append(f"Total word count is too short ({total_words} words). Aim for 210-250 words for ~90s.")
    elif total_words > 270:
        errors.append(f"Total word count is too long ({total_words} words). Trim to 210-250 words for ~90s.")

    # AIクリシェ検出
    lowered = full_text.lower()
    for pattern in BANNED_CLICHES:
        if re.search(pattern, lowered):
            errors.append(f"Contains banned AI cliche matching: {pattern}")

    # 1ビートの長さ・カメラ連続停滞・pause範囲の補正
    prev_camera = None
    same_camera_streak = 1
    for b in script.beats:
        # pause_after_ms は再生成せずPython側で安全範囲へ丸める（トークン節約）
        b.pause_after_ms = max(150, min(700, b.pause_after_ms))
        b.highlight_words = b.highlight_words[:3]

        w_count = len(b.line.split())
        if w_count > 22:
            errors.append(f"Beat {b.beat_id} is too long ({w_count} words). Split or tighten under 20 words.")
        if b.camera == prev_camera:
            same_camera_streak += 1
            if same_camera_streak >= 3:
                errors.append(f"Beat {b.beat_id} repeats camera '{b.camera}' 3 times in a row. Vary visuals.")
        else:
            same_camera_streak = 1
            prev_camera = b.camera

    return errors