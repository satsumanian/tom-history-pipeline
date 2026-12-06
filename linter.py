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

BANNED_RETURN_HOME_PATTERNS = [
    r"\bback home\b",
    r"\bback to 20\d\d\b",
    r"\bback to the present\b",
    r"\bback to modern\b",
    r"\bwoke up\b",
    r"\bmade it back\b",
    r"\breturned home\b",
]


def strip_vocal_tags(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text).strip()


def lint_script(script: EpisodeScript, upcoming_era_label: str = "") -> list[str]:
    errors: list[str] = []

    if len(script.beats) < 24:
        errors.append(f"Too few beats ({len(script.beats)}). Expand into 26-30 rapid dialogue beats for ~90s.")
    elif len(script.beats) > 32:
        errors.append(f"Too many beats ({len(script.beats)}). Tighten to 26-30 beats.")

    if len(script.npc_cast) < 2:
        errors.append("Include at least 2 distinct NPCs in `npc_cast`.")

    valid_npc_ids = {n.npc_id for n in script.npc_cast}

    full_spoken = " ".join(strip_vocal_tags(b.line) for b in script.beats)
    total_words = len(full_spoken.split())

    if total_words < 255:
        errors.append(f"Spoken word count is too short ({total_words} words). Aim for 265-315 spoken words.")
    elif total_words > 330:
        errors.append(f"Spoken word count is too long ({total_words} words). Trim to 265-315 spoken words.")

    all_text = (full_spoken + " " + " ".join(b.history_note for b in script.beats)).lower()
    for pattern in BANNED_CLICHES:
        if re.search(pattern, all_text):
            errors.append(f"Contains banned AI cliche matching: {pattern}")

    outro_beats = [b for b in script.beats if b.section == "outro"]
    outro_text = " ".join(f"{strip_vocal_tags(b.line)} {b.history_note}" for b in outro_beats).lower()
    for pattern in BANNED_RETURN_HOME_PATTERNS:
        if re.search(pattern, outro_text):
            errors.append(f"Outro sends Tom home ('{pattern}'). End with a cliffhanger instead.")

    if upcoming_era_label:
        key_token = upcoming_era_label.split(",")[0].split()[0].replace("'s", "").lower()
        if key_token and key_token not in outro_text and key_token not in script.next_episode_teaser_line.lower():
            errors.append(f"Outro or next_episode_teaser_line must explicitly tease '{upcoming_era_label}'.")

    note_count = 0
    prev_camera = None
    same_camera_streak = 1

    for b in script.beats:
        # 角括弧 [sigh] などが紛れたら自動除去（Gemini 3.8 TTSは <sigh> を使う仕様）
        b.line = re.sub(r"\[[^\]]+\]", "", b.line).strip()

        if b.speaker == "npc" and b.npc_id not in valid_npc_ids:
            errors.append(f"Beat {b.beat_id} has speaker='npc' with unknown npc_id='{b.npc_id}'.")
        elif b.npc_id not in valid_npc_ids and b.npc_id != "none":
            b.npc_id = "none"

        if not b.voice_style.strip():
            b.voice_style = "expressive, fast-paced"
        elif len(b.voice_style.split()) > 14:
            # 長すぎるスタイル指示は声ブレの原因になるため短く切り詰め
            b.voice_style = " ".join(b.voice_style.split()[:12])

        has_note = bool(b.history_note.strip())
        if has_note:
            note_count += 1
            note_words = len(b.history_note.split())
            if note_words > 20:
                errors.append(f"Beat {b.beat_id} history_note is too long ({note_words} words). Keep under 18 words.")
            b.pause_after_ms = max(350, min(750, b.pause_after_ms))
        else:
            b.pause_after_ms = max(120, min(300, b.pause_after_ms))

        b.highlight_words = b.highlight_words[:3]

        w_count = len(strip_vocal_tags(b.line).split())
        if w_count > 17:
            errors.append(f"Beat {b.beat_id} spoken line is too long ({w_count} words). Keep under 17 words.")

        if b.camera == prev_camera:
            same_camera_streak += 1
            if same_camera_streak >= 3:
                errors.append(f"Beat {b.beat_id} repeats camera '{b.camera}' 3 times in a row. Vary visuals.")
        else:
            same_camera_streak = 1
            prev_camera = b.camera

    if note_count < 6:
        errors.append(f"Too few on-screen history_notes ({note_count}). Include 7-11 concise historical caption notes.")

    return errors