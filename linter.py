"""マルチチャンネル Shorts 台本の決定論的品質検査・V5 二段オチ／高速カット／指紋分離ガードモジュール"""

import re
from channels import ChannelConfig, get_channel
from schemas import GeoEpisodeScript
from visual_catalog import assign_diverse_visual_variants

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
    r"\bfollow for more\b",
    r"\bsubscribe for\b",
    r"\bcomment below\b",
]

# 広告制限回避用：過激な流血・グロ表現を防止（Ch.3 事故・サバイバル向け安全ガード）
BANNED_GORE_WORDS = [
    r"\bmangled\b",
    r"\bdecapitated\b",
    r"\bdismembered\b",
    r"\bbloodbath\b",
    r"\bgory\b",
    r"\bcorpses?\b",
]

BANNED_BORING_OPENERS = [
    r"^hey guys\b",
    r"^welcome back\b",
    r"^today we(?:'re| are)\b",
    r"^in this video\b",
    r"^have you ever wondered\b",
    r"^did you know\b",
]

# 0秒目のフックバッジにお役所・退屈ラベルが入るのを防止
BANNED_DRY_BADGES = {
    "BORDER ANOMALY",
    "GEOGRAPHY MYSTERY",
    "GEOGRAPHY FACT",
    "TERRITORIAL DISPUTE",
    "CORPORATE CASE",
    "BUSINESS CASE",
    "FINANCIAL REPORT",
    "ENGINEERING REPORT",
    "SCIENCE FACT",
    "INCIDENT REPORT",
}

# お役所言葉・学術英語・退屈な並列接続詞（Grade 6-7 の映像が浮かぶ語り口を守るため禁止）
BANNED_ACADEMIC_MAP: dict[str, str] = {
    "administrative": "local / crooked / split",
    "contradiction": "clash / trap / mistake",
    "condominium": "joint rule / shared border",
    "lucrative": "rich / valuable",
    "jurisdiction": "control / rule",
    "demarcation": "border line",
    "aforementioned": "that / this",
    "nevertheless": "still / yet",
    "nonetheless": "even so",
    "consequently": "so",
    "furthermore": "and / even worse",
    "additionally": "on top of that",
    "moreover": "plus",
    "meanwhile": "but / instead / then",
    "decompose": "rot / break down",
}

# Beat 1（0.0秒フック）で絶対に避けるべき硬い新聞・お役所名詞
BANNED_DRY_HOOK_NOUNS = [
    r"\btract\b",
    r"\bparcel\b",
    r"\bmunicipality\b",
    r"\bdemarcation\b",
    r"\bjurisdiction\b",
    r"\bcondominium\b",
    r"\bterritorial\b",
    r"\bdisputed\s+area\b",
]

# Beat 1 に最低1つは含まれるべき好奇心・極端性・金額トリガー語
HOOK_CURIOSITY_TRIGGERS = re.compile(
    r"(\$\d|\£\d|\b(?:one|only|no|nobody|never|zero|every|illegal|banned|outlawed|impossible|"
    r"trapped|tricked|lied|secret|deadly|deadliest|strangest|weirdest|closest|million|billion|"
    r"tomorrow|astronauts|space|this|imagine|believe|twice|free|against\s+the\s+rules|against\s+the\s+law|"
    r"hacked|sued|laughed|destroyed|bankrupt|collapse|vaporized|vanished|blew\s+up|survived|438|12,150)\b)",
    re.IGNORECASE,
)

# Beat 1（0.0秒フック）でのネタバレ理由説明を検知するパターン
SPOILER_PATTERNS = [
    r"\bbecause\b",
    r"\bdue to\b",
    r"\bas a result\b",
    r"\bthat is why\b",
    r"\bwhich explains why\b",
    r"\bfor this reason\b",
    r"\bmeaning that\b",
    r"\bso it is banned\b",
]

# 蛍光マーカー座布団に選んではいけない弱い機能語
WEAK_HIGHLIGHT_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "onto", "over", "under",
    "just", "very", "also", "then", "than", "when", "what", "where", "which", "their", "there",
    "about", "after", "before", "could", "would", "should", "have", "been", "were", "they",
    "them", "your", "some", "more", "most", "much", "many", "such", "even", "still", "only",
    "up", "down", "out", "off", "back", "here", "make", "made", "take", "took", "give", "gave",
    "giving", "square", "total", "real", "true", "actually", "really", "thing", "things",
}


def strip_vocal_tags(text: str) -> str:
    cleaned = re.sub(r"<[^>]+>", "", text)
    cleaned = re.sub(r"\[[^\]]+\]", "", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def count_syllables(word: str) -> int:
    """英語単語のおおよその音節数を推定する"""
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 1
    if len(w) <= 3:
        return 1
    w = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", w)
    w = re.sub(r"^y", "", w)
    groups = re.findall(r"[aeiouy]{1,2}", w)
    return max(1, len(groups))


def compute_readability_metrics(beats: list, tempo: float = 1.14) -> dict:
    """Flesch-Kincaid Grade Level・難解語数・YouTube版/TikTok版それぞれの推定尺を計算する"""
    all_words: list[str] = []
    hard_words: list[str] = []
    total_sents = 0

    yt_words = 0
    tt_core_words = 0
    tt_full_words = 0

    for b in beats:
        ln = strip_vocal_tags(b.line)
        if not ln:
            continue
        sents = [s.strip() for s in re.split(r"[.!?]+", ln) if s.strip()]
        total_sents += max(1, len(sents))
        tokens = ln.split()
        b_cnt = 0
        for t_idx, tok in enumerate(tokens):
            clean = re.sub(r"[^a-zA-Z0-9'$-]", "", tok)
            if not clean:
                continue
            b_cnt += 1
            all_words.append(clean)
            syl = count_syllables(clean)
            is_mid_proper = t_idx > 0 and clean[0].isupper()
            if syl >= 3 and not is_mid_proper and clean.lower() not in ("literally", "actually", "million", "billion"):
                hard_words.append(clean)

        tier = getattr(b, "tier", "shared")
        if tier == "shared":
            yt_words += b_cnt
            tt_core_words += b_cnt
            tt_full_words += b_cnt
        elif tier == "tiktok_bonus":
            tt_core_words += b_cnt
            tt_full_words += b_cnt
        else:
            tt_full_words += b_cnt

    word_cnt = max(1, len(all_words))
    sents_cnt = max(1, total_sents)
    total_syls = sum(count_syllables(w) for w in all_words)
    fk = 0.39 * (word_cnt / sents_cnt) + 11.8 * (total_syls / word_cnt) - 15.59

    wps_est = 2.95 * (tempo / 1.14)
    return {
        "fk_grade": round(fk, 2),
        "total_words": len(all_words),
        "youtube_words": yt_words,
        "tiktok_base_words": tt_core_words,
        "tiktok_max_words": tt_full_words,
        "words_per_sentence": round(word_cnt / sents_cnt, 1),
        "syllables_per_word": round(total_syls / word_cnt, 2),
        "hard_words": hard_words,
        "est_youtube_sec": round(yt_words / wps_est + 0.3, 1),
        "est_tiktok_sec": round(tt_core_words / wps_est + 0.4, 1),
        "est_tiktok_max_sec": round(tt_full_words / wps_est + 0.4, 1),
    }


def _pick_strong_highlights(words: list[str], raw_highlights: list[str]) -> list[str]:
    """弱い機能語を除外し、金額・数値・強いキーワードだけを最大2語選出する"""
    token_map: dict[str, str] = {}
    for w in words:
        key = re.sub(r"[^a-z0-9]", "", w.lower())
        if key and key not in token_map:
            token_map[key] = re.sub(r"^[^A-Za-z0-9$£€]+|[^A-Za-z0-9%$£€'-]+$", "", w)

    picked: list[str] = []
    picked_keys: set[str] = set()

    for phrase in raw_highlights:
        for sub_w in str(phrase).split():
            key = re.sub(r"[^a-z0-9]", "", sub_w.lower())
            if not key or key not in token_map or key in picked_keys:
                continue
            if len(key) < 3 and not any(ch.isdigit() for ch in key):
                continue
            if key in WEAK_HIGHLIGHT_WORDS:
                continue
            picked.append(token_map[key])
            picked_keys.add(key)
            if len(picked) >= 2:
                return picked

    # 候補が不足していれば文中の数字・金額・長いインパクト語から自動補完
    for w in words:
        key = re.sub(r"[^a-z0-9]", "", w.lower())
        if not key or key in picked_keys or key in WEAK_HIGHLIGHT_WORDS:
            continue
        if any(ch.isdigit() for ch in w) or "$" in w or "£" in w:
            picked.append(token_map.get(key, w))
            picked_keys.add(key)
            if len(picked) >= 2:
                return picked

    for w in sorted(words, key=lambda x: len(re.sub(r"[^a-zA-Z]", "", x)), reverse=True):
        key = re.sub(r"[^a-z0-9]", "", w.lower())
        if len(key) >= 5 and key not in picked_keys and key not in WEAK_HIGHLIGHT_WORDS:
            picked.append(token_map.get(key, w))
            picked_keys.add(key)
            if len(picked) >= 1:
                break

    return picked[:2]


def _ensure_chart_payload(beat, script: GeoEpisodeScript) -> None:
    """financial_chart ビートの必須ペイロード欠落を安全補完する"""
    c = beat.chart
    if c.chart_type == "none":
        c.chart_type = "crash_line"
    if not c.headline.strip():
        c.headline = beat.top_banner or script.hook_badge or "FINANCIAL IMPACT"
    pts = [float(p) for p in (c.points or []) if isinstance(p, (int, float))]
    if len(pts) < 5:
        pts = [24.0, 48.0, 74.0, 96.0, 62.0, 22.0, 8.0] if c.chart_type == "crash_line" else [12.0, 18.0, 32.0, 55.0, 78.0, 95.0]
    c.points = [max(4.0, min(98.0, p)) for p in pts[:9]]
    if not c.start_value.strip():
        c.start_value = "BEFORE"
    if not c.peak_value.strip():
        c.peak_value = "PEAK"
    if not c.end_value.strip():
        c.end_value = "AFTER"
    if not c.callout_tag.strip():
        c.callout_tag = "CRITICAL SHIFT"


def _ensure_blueprint_payload(beat, script: GeoEpisodeScript) -> None:
    """telemetry_blueprint ビートの必須ペイロード欠落を安全補完する"""
    bp = beat.blueprint
    if bp.diagram_type == "none":
        bp.diagram_type = "stress_gauge"
    if not bp.headline.strip():
        bp.headline = beat.top_banner or script.hook_badge or "DESIGN LIMIT BREACH"
    if not bp.spec_label.strip():
        bp.spec_label = "DESIGN SPEC"
    if not bp.spec_value.strip():
        bp.spec_value = "100% LIMIT"
    if not bp.actual_label.strip():
        bp.actual_label = "ACTUAL LOAD"
    if not bp.actual_value.strip():
        bp.actual_value = "CRITICAL"
    bp.danger_pct = max(15.0, min(100.0, float(bp.danger_pct or 92.0)))
    if not bp.status_badge.strip():
        bp.status_badge = "THRESHOLD EXCEEDED"


def _ensure_motion_payload(beat, script: GeoEpisodeScript) -> None:
    """motion_explainer（棒人間＆物理小道具アニメ）ビートの必須ペイロード欠落を文脈から安全補完する"""
    m = beat.motion
    txt = f"{beat.line} {beat.top_banner} {script.title}".lower()
    if not m.headline.strip():
        m.headline = (beat.top_banner or script.hook_badge or "HOW IT WORKED")[:36]
    if not m.prop_name.strip():
        prop_rules = (
            ("jet", ("jet", "fighter", "warplane", "harrier")),
            ("rocket", ("rocket", "orbiter", "probe", "nasa", "mars", "spacecraft", "launch")),
            ("check", ("check", "cheque", "mailed", "invoice", "receipt")),
            ("money", ("million", "billion", "dollar", "$", "cash", "cost", "price", "cents", "discount", "points")),
            ("gavel", ("judge", "court", "lawsuit", "sued", "verdict", "ruled")),
            ("bolt", ("bolt", "rod", "load", "stress", "walkway", "beam")),
            ("bridge", ("bridge", "collapse", "tower", "structure")),
            ("plane", ("plane", "flight", "pilot", "airline", "flying")),
            ("submarine", ("submarine", "ocean", "deep", "sea", "water", "pressure")),
            ("flag", ("border", "claim", "island", "country", "territory", "kingdom")),
            ("megaphone", ("warned", "whistleblower", "ignored", "protest")),
            ("lightbulb", ("idea", "spotted", "genius", "loophole", "realized", "trick")),
        )
        chosen_prop = "contract"
        for pname, kws in prop_rules:
            if any(k in txt for k in kws):
                chosen_prop = pname
                break
        m.prop_name = chosen_prop
    if not m.left_role.strip():
        if any(k in txt for k in ("engineer", "nasa", "software", "scientist")):
            m.left_role = "engineer"
        elif any(k in txt for k in ("pilot", "flight", "jet")):
            m.left_role = "pilot"
        else:
            m.left_role = "civilian"
    if not m.right_role.strip():
        if any(k in txt for k in ("judge", "court", "verdict")):
            m.right_role = "judge"
        elif any(k in txt for k in ("company", "pepsi", "corporate", "ceo", "executive", "bank", "investors")):
            m.right_role = "suit"
        elif any(k in txt for k in ("military", "pentagon", "border", "government")):
            m.right_role = "soldier"
        else:
            m.right_role = "suit"
    if not m.left_label.strip():
        m.left_label = "CHALLENGER" if m.left_role == "civilian" else m.left_role.upper()
    if not m.right_label.strip():
        m.right_label = "COURT" if m.right_role == "judge" else ("COMPANY" if m.right_role == "suit" else "SYSTEM")
    if not m.action_caption.strip():
        m.action_caption = " ".join(strip_vocal_tags(beat.line).split()[:7])
    if not m.outcome_badge.strip():
        hl = beat.highlight_words[0].upper() if beat.highlight_words else "KEY MOMENT"
        m.outcome_badge = hl[:20]


def lint_script(
    script: GeoEpisodeScript,
    valid_media_ids: set[str] | None = None,
    channel: str | ChannelConfig | None = None,
    recent_episode_variants: set[str] | None = None,
) -> list[str]:
    """V5 マルチチャンネル二段オチ・0秒アンチスワイプ・指紋分離・コメント連動を検証する"""
    ch = channel if isinstance(channel, ChannelConfig) else get_channel(channel)
    errors: list[str] = []
    valid_media = sorted(valid_media_ids) if valid_media_ids else []
    valid_media_set = set(valid_media)

    # チャンネル指紋（テーマ・BGM）の厳格分離を保証
    if script.visual_theme not in ch.allowed_themes:
        script.visual_theme = ch.default_theme  # type: ignore[assignment]
    if script.bgm_mood not in ch.allowed_bgms:
        script.bgm_mood = ch.default_bgm  # type: ignore[assignment]

    # タイトルから余計な #Shorts を除去（CTR最適化・説明欄側で自動付与）
    script.title = re.sub(r"\s*#shorts\b", "", script.title or "", flags=re.IGNORECASE).strip()

    # 0秒目 hook_badge のお役所語チェック
    script.hook_badge = (script.hook_badge or "").strip().upper()
    if not script.hook_badge or script.hook_badge in BANNED_DRY_BADGES:
        errors.append(
            f"`hook_badge` (`{script.hook_badge}`) is missing or sounds like a dry textbook label. "
            "Use a 3-5 word curiosity punchline in ALL CAPS (e.g., 'FREE LAND NOBODY WANTS?' or '$37M JET FOR $700K?')."
        )
    elif len(script.hook_badge.split()) > 6:
        script.hook_badge = " ".join(script.hook_badge.split()[:5])

    # コメント連動バッジ＆投稿主議論コメントの補完・検査
    script.comment_prompt_badge = (script.comment_prompt_badge or "").strip().upper()
    if not script.comment_prompt_badge:
        script.comment_prompt_badge = "WHO WAS RIGHT? VOTE IN COMMENTS"
    elif len(script.comment_prompt_badge.split()) > 7:
        script.comment_prompt_badge = " ".join(script.comment_prompt_badge.split()[:6])

    script.engagement_comment = (script.engagement_comment or "").strip()
    if len(script.engagement_comment) < 20:
        errors.append(
            "`engagement_comment` is missing or too short. Write a sharp 1-2 sentence A/B debate question tied to the episode's human twist!"
        )

    # 1. 総ビート数（18-22ビート、目標20ビート = 14 shared + 4 tiktok_bonus + 2 tiktok_reserve）
    if len(script.beats) < 18:
        errors.append(
            f"Too few total beats ({len(script.beats)}). Aim for 20 fast beats (14 `shared` + 4 `tiktok_bonus` + 2 `tiktok_reserve`, 7-11 words each)!"
        )
    elif len(script.beats) > 22:
        errors.append(f"Too many beats ({len(script.beats)}). Keep to 19-21 crisp beats.")

    if not script.beats:
        return errors

    # 2. Tier 順序と境界の正規化
    script.beats[0].tier = "shared"
    script.beats[0].section = "hook"
    script.beats[-1].tier = "shared"
    script.beats[-1].section = "loop_end"

    middle_beats = script.beats[1:-1]
    bonus_indices = [i + 1 for i, b in enumerate(middle_beats) if b.tier == "tiktok_bonus"]
    reserve_indices = [i + 1 for i, b in enumerate(middle_beats) if b.tier == "tiktok_reserve"]

    while len(reserve_indices) < 2 and len(bonus_indices) >= 5:
        promoted = bonus_indices.pop()
        script.beats[promoted].tier = "tiktok_reserve"
        reserve_indices.insert(0, promoted)
    if len(reserve_indices) > 2:
        for extra_r in reserve_indices[:-2]:
            script.beats[extra_r].tier = "tiktok_bonus"
        reserve_indices = reserve_indices[-2:]
        bonus_indices = [i for i in range(1, len(script.beats) - 1) if script.beats[i].tier == "tiktok_bonus"]

    first_non_shared = next((i for i in range(1, len(script.beats) - 1) if script.beats[i].tier != "shared"), None)
    if first_non_shared is None:
        errors.append(
            "Missing `tiktok_bonus` beats! Place 4 `tiktok_bonus` + 2 `tiktok_reserve` beats after Beat 13 right before `loop_end`."
        )
    else:
        misplaced_shared = [
            script.beats[i].beat_id
            for i in range(first_non_shared, len(script.beats) - 1)
            if script.beats[i].tier == "shared"
        ]
        if misplaced_shared:
            errors.append(
                f"`shared` beat(s) {misplaced_shared} appear after `tiktok_bonus` started. Keep all `shared` beats together before `tiktok_bonus` (except final `loop_end`)."
            )
        if len(bonus_indices) < 3:
            errors.append(f"Only {len(bonus_indices)} `tiktok_bonus` beat(s). Include 4 crisp `tiktok_bonus` beats.")

    # 3. 0.0秒アンチスワイプ・フック＆実写開幕ゲート
    first_beat = script.beats[0]
    first_line = strip_vocal_tags(first_beat.line)
    first_low = first_line.lower()

    if first_beat.visual_mode not in ch.preferred_opener_modes:
        if valid_media_set and "archive_collage" in ch.preferred_opener_modes:
            first_beat.visual_mode = "archive_collage"  # type: ignore[assignment]
            first_beat.archive_media_id = valid_media[0]
        else:
            first_beat.visual_mode = ch.preferred_opener_modes[0]  # type: ignore[assignment]

    for pat in BANNED_BORING_OPENERS:
        if re.search(pat, first_low):
            errors.append(f"Beat 1 opens with filler ('{pat}'). Start directly at 0.0s with the paradox.")
    for dry_pat in BANNED_DRY_HOOK_NOUNS:
        if re.search(dry_pat, first_low):
            errors.append(f"Beat 1 uses a stiff newspaper word (`{dry_pat}`). Swap for vivid everyday English!")
    if re.match(r"^(?:[Bb]oth\s+[A-Z][a-z]+|[Tt]he\s+(?:government|republic|kingdom|state)\s+of\b)", first_line) and not re.search(
        r"\b(on\s+earth|in\s+the\s+world|one\b|only\b|literally\b)", first_low
    ):
        errors.append("Beat 1 sounds like a dry news report. Rewrite into a universal curiosity riddle and name places in Beat 2!")
    if not HOOK_CURIOSITY_TRIGGERS.search(first_low):
        errors.append("Beat 1 lacks a strong curiosity/number power trigger (`ONE`, `NO`, `$`, `illegal`, `banned`, `free`, `sued`, `vanished`).")
    for s_pat in SPOILER_PATTERNS:
        if re.search(s_pat, first_low):
            errors.append(f"Beat 1 leaks a causal spoiler matching `{s_pat}`. Save the explanation for the Beat 7-8 `twist`!")
            break

    # 4. シームレスループ終端チェック
    last_beat = script.beats[-1]
    last_line_clean = strip_vocal_tags(last_beat.line)
    if last_line_clean.endswith("?"):
        errors.append("Final beat (`loop_end`) ends with '?'. End with an unfinished bridge clause leading into Beat 1.")
    last_beat.line = re.sub(r"[.!]+$", "", last_beat.line.strip()).strip()
    if last_beat.line.lower().endswith((" the", " a", " an")):
        errors.append("Final beat (`loop_end`) ends mid-article ('the'/'a'). End with a clean clause bridge like 'why', 'where', or 'how'.")
    last_beat.pause_after_ms = 0
    script.loop_bridge_check = f"{strip_vocal_tags(last_beat.line)} {first_line}"

    # 5. 二段オチ（YouTube ~38-45s / TikTok 63s+）の語数バジェット検査
    metrics = compute_readability_metrics(script.beats, tempo=ch.default_tempo)
    yt_words = metrics["youtube_words"]
    tt_max_words = metrics["tiktok_max_words"]

    if yt_words < 106:
        errors.append(
            f"YouTube `shared` cut is too short ({yt_words} words, ~{metrics['est_youtube_sec']}s). Aim for 118-142 `shared` words (~38-45s) including the Human Story climax!"
        )
    elif yt_words > 158:
        errors.append(
            f"YouTube `shared` cut is too long ({yt_words} words, ~{metrics['est_youtube_sec']}s). Tighten `shared` beats to 118-142 words (7-11 words/beat)."
        )

    if tt_max_words < 185:
        errors.append(
            f"Full master word count is too short ({tt_max_words} words). Aim for 196-232 total words across all 20 beats."
        )
    elif tt_max_words > 255:
        errors.append(f"Full master word count is too long ({tt_max_words} words). Trim to 196-232 total words.")

    # 6. 禁止表現・広告安全・お役所英語・年号数字・FK難易度チェック
    all_text = f"{' '.join(strip_vocal_tags(b.line) for b in script.beats)} {script.title} {script.hook_badge}".lower()
    for pat in BANNED_CLICHES:
        if re.search(pat, all_text):
            errors.append(f"Contains banned AI cliche / vocal CTA matching: {pat}")
    for pat in BANNED_GORE_WORDS:
        if re.search(pat, all_text):
            errors.append(f"Contains graphic word (`{pat}`) risking YouTube ad-safety limits. Keep forensic and advertiser-friendly.")

    found_academic: list[str] = []
    for b in script.beats:
        combo = f"{strip_vocal_tags(b.line)} {b.top_banner}".lower()
        for bad_w, repl in BANNED_ACADEMIC_MAP.items():
            if re.search(rf"\b{bad_w}\b", combo):
                found_academic.append(f"Beat {b.beat_id}: `{bad_w}` -> use `{repl}`")

    spelled_years = [
        f"Beat {b.beat_id}"
        for b in script.beats
        if re.search(
            r"\b(?:eighteen|nineteen)\s+(?:fifty|sixty|seventy|eighty|ninety|eighteen|nineteen|forty|thirty|twenty)\b",
            b.line,
            re.IGNORECASE,
        )
    ]
    if spelled_years:
        errors.append(f"Write years as digits (e.g., `1950`, `1999`) instead of spelling out years in {', '.join(spelled_years)}.")
    if found_academic:
        errors.append("Avoid stiff textbook/bureaucratic phrasing: " + "; ".join(found_academic[:5]))

    if metrics["fk_grade"] > 8.6:
        sample_hard = sorted(set(metrics["hard_words"]))[:8]
        errors.append(
            f"English vocabulary is too academic (FK Grade {metrics['fk_grade']:.1f} > 8.6 limit; target 6.0-7.6). "
            f"Swap complex words ({sample_hard}) for vivid everyday speech."
        )

    # 7. 各ビートのチャンネル別 visual_mode 適合化・高速カット・ペイロード補完・強調語厳選
    allowed_modes = list(ch.allowed_visual_modes)
    prev_mode = None
    used_compare_types: set[str] = set()
    media_cursor = 0
    banner_count = 0

    for idx, b in enumerate(script.beats):
        b.beat_id = idx + 1
        b.line = re.sub(r"\[[^\]]+\]", "", b.line).strip()
        clean_line = strip_vocal_tags(b.line)
        words = clean_line.split()
        w_count = len(words)

        if w_count < 5:
            errors.append(f"Beat {b.beat_id} is too short ({w_count} words). Keep 7-12 words.")
        elif w_count > 16:
            errors.append(
                f"Beat {b.beat_id} is too wordy ({w_count} words -> stays on one screen too long). Trim to 7-11 words for snappy 2.5s visual cuts!"
            )

        # チャンネル非許容の visual_mode を自動変換
        if b.visual_mode not in allowed_modes:
            if ch.channel_id == "money_loopholes" and b.visual_mode in ("globe_zoom", "telemetry_blueprint"):
                b.visual_mode = "financial_chart"  # type: ignore[assignment]
            elif ch.channel_id == "extreme_science" and b.visual_mode in ("globe_zoom", "financial_chart"):
                b.visual_mode = "telemetry_blueprint"  # type: ignore[assignment]
            else:
                b.visual_mode = allowed_modes[idx % len(allowed_modes)]  # type: ignore[assignment]

        if idx < len(script.beats) - 1 and b.visual_mode == prev_mode:
            alt = next((m for m in allowed_modes if m != prev_mode), b.visual_mode)
            b.visual_mode = alt  # type: ignore[assignment]
        prev_mode = b.visual_mode

        if b.visual_mode in ("archive_collage", "split_dual_view"):
            if valid_media_set and b.archive_media_id not in valid_media_set:
                b.archive_media_id = valid_media[media_cursor % len(valid_media)]
                media_cursor += 1
            if not b.archive_caption.strip():
                b.archive_caption = script.region_label
        else:
            b.archive_media_id = ""

        if b.visual_mode == "document_highlight":
            if not b.document.highlighted_phrase.strip():
                mid = max(1, len(words) // 3)
                b.document.highlighted_phrase = " ".join(words[mid : mid + 4])
                b.document.quote_before = " ".join(words[:mid])
                b.document.quote_after = " ".join(words[mid + 4 :])
            if not b.document.doc_header.strip():
                b.document.doc_header = ch.default_doc_header
            if not b.document.stamp_label.strip():
                b.document.stamp_label = ch.default_stamp_label

        if b.visual_mode == "scale_compare":
            if b.compare.compare_type == "none":
                b.compare.compare_type = "unit_grid" if b.compare.grid_count >= 4 else "versus_cards"
            if b.compare.compare_type == "unit_grid":
                b.compare.grid_count = max(6, min(45, int(b.compare.grid_count or 20)))
            if b.compare.compare_type in used_compare_types:
                alt_order = ["unit_grid", "versus_cards", "timeline_jump", "area_bars", "big_stat"]
                b.compare.compare_type = next((c for c in alt_order if c not in used_compare_types), b.compare.compare_type)
                if b.compare.compare_type == "unit_grid" and b.compare.grid_count < 6:
                    b.compare.grid_count = 10
            used_compare_types.add(b.compare.compare_type)
            if not b.compare.headline.strip():
                b.compare.headline = b.top_banner or script.hook_badge
            if not b.compare.left_label.strip():
                b.compare.left_label = script.region_label
                b.compare.left_value = "BEFORE"
            b.compare.left_ratio = max(0.08, min(1.0, float(b.compare.left_ratio or 0.3)))
            b.compare.right_ratio = max(0.08, min(1.0, float(b.compare.right_ratio or 0.9)))

        if b.visual_mode == "financial_chart":
            _ensure_chart_payload(b, script)
        if b.visual_mode == "telemetry_blueprint":
            _ensure_blueprint_payload(b, script)
        if b.visual_mode == "motion_explainer":
            _ensure_motion_payload(b, script)

        b.map_action.zoom_scale = max(1.0, min(20.0, float(b.map_action.zoom_scale or 4.5)))
        if b.visual_mode in ("map_3d_tilt", "split_dual_view"):
            raw_pitch = float(b.map_action.camera_pitch or 0.0)
            b.map_action.camera_pitch = 38.0 if raw_pitch < 20.0 else max(26.0, min(48.0, raw_pitch))
            raw_bearing = float(b.map_action.camera_bearing or 0.0)
            b.map_action.camera_bearing = (-7.5 if idx % 2 == 0 else 7.5) if abs(raw_bearing) < 2.0 else max(-16.0, min(16.0, raw_bearing))
        b.map_action.pin_label = b.map_action.pin_label[:26].strip()

        if b.visual_mode in ("document_highlight", "financial_chart", "telemetry_blueprint") and b.transition == "split_wipe":
            b.transition = "paper_slide_tear" if b.visual_mode == "document_highlight" else "whip_zoom"

        if b.top_banner.strip():
            if re.search(r"\b(the\s+loop|loop\s+end|conclusion|end\s+card|summary)\b", b.top_banner, re.IGNORECASE):
                b.top_banner = ""
            else:
                banner_count += 1
                if len(b.top_banner.split()) > 5:
                    b.top_banner = " ".join(b.top_banner.split()[:5])

        if idx == len(script.beats) - 1:
            b.pause_after_ms = 0
        elif b.bgm_drop or b.section == "twist":
            b.pause_after_ms = max(40, min(85, b.pause_after_ms))
        else:
            b.pause_after_ms = max(0, min(22, b.pause_after_ms))

        b.highlight_words = _pick_strong_highlights(words, b.highlight_words)

    modes_yt = {b.visual_mode for b in script.beats if b.tier == "shared"}
    if len(modes_yt) < 4:
        errors.append(f"YouTube `shared` cut only uses {len(modes_yt)} visual_mode(s). Use at least 4-5 distinct visual modes.")

    # 8. 接合部（Splice Point）の画面モード衝突を自動解消
    early_shared = [b for b in script.beats[:-1] if b.tier == "shared"]
    bonus_list = [b for b in script.beats[:-1] if b.tier == "tiktok_bonus"]
    reserve_list = [b for b in script.beats[:-1] if b.tier == "tiktok_reserve"]

    forbidden_loop_modes = {script.beats[0].visual_mode}
    if early_shared:
        forbidden_loop_modes.add(early_shared[-1].visual_mode)
    if bonus_list:
        forbidden_loop_modes.add(bonus_list[-1].visual_mode)
    for rb in reserve_list:
        forbidden_loop_modes.add(rb.visual_mode)

    if last_beat.visual_mode in forbidden_loop_modes:
        # 接合部切替ではデータが確実に埋まるモードを優先選択する
        preferred_loop_order = [
            m
            for m in ("archive_collage", "document_highlight", "financial_chart", "telemetry_blueprint", "map_3d_tilt", "globe_zoom", "split_dual_view", "scale_compare")
            if m in allowed_modes
        ]
        chosen_mode = next((m for m in preferred_loop_order if m not in forbidden_loop_modes), None)
        if chosen_mode:
            last_beat.visual_mode = chosen_mode  # type: ignore[assignment]
            if chosen_mode in ("archive_collage", "split_dual_view") and valid_media:
                last_beat.archive_media_id = valid_media[0]
                if not last_beat.archive_caption.strip():
                    last_beat.archive_caption = script.region_label
            elif chosen_mode == "financial_chart":
                _ensure_chart_payload(last_beat, script)
            elif chosen_mode == "telemetry_blueprint":
                _ensure_blueprint_payload(last_beat, script)
            elif chosen_mode == "document_highlight":
                last_beat.archive_media_id = ""
                if not last_beat.document.highlighted_phrase.strip():
                    w_l = strip_vocal_tags(last_beat.line).split()
                    last_beat.document.highlighted_phrase = " ".join(w_l[:4])
                    last_beat.document.quote_after = " ".join(w_l[4:])
                    last_beat.document.doc_header = ch.default_doc_header
                    last_beat.document.stamp_label = ch.default_stamp_label
            elif chosen_mode == "scale_compare":
                last_beat.archive_media_id = ""
                if not last_beat.compare.headline.strip() or not last_beat.compare.left_value.strip():
                    last_beat.compare.compare_type = "big_stat"
                    last_beat.compare.headline = script.hook_badge or "CASE SUMMARY"
                    last_beat.compare.left_label = script.region_label or ch.brand_name
                    last_beat.compare.left_value = "VERIFIED"
                    last_beat.compare.right_label = "STATUS"
                    last_beat.compare.right_value = "REAL CASE"
                    last_beat.compare.callout_note = script.comment_prompt_badge or "VOTE IN COMMENTS"

    # 9. ハイブリッド字幕（center_impact）配分
    for b in script.beats:
        if b.visual_mode in ("document_highlight", "scale_compare", "split_dual_view", "financial_chart", "telemetry_blueprint", "motion_explainer"):
            b.caption_style = "lower_focus"
    script.beats[0].caption_style = "lower_focus"
    script.beats[-1].caption_style = "lower_focus"
    for b in reserve_list:
        b.caption_style = "lower_focus"

    shared_mid = early_shared[2:] if len(early_shared) > 2 else []
    shared_impacts = [b for b in shared_mid if b.caption_style == "center_impact"]
    if len(shared_impacts) > 1:
        for b in shared_impacts[1:]:
            b.caption_style = "lower_focus"
    elif len(shared_impacts) == 0:
        cands = [b for b in shared_mid if b.visual_mode in ("map_3d_tilt", "globe_zoom", "archive_collage")]
        if cands:
            min(cands, key=lambda x: len(x.line.split())).caption_style = "center_impact"

    bonus_impacts = [b for b in bonus_list if b.caption_style == "center_impact"]
    if len(bonus_impacts) > 1:
        for b in bonus_impacts[1:]:
            b.caption_style = "lower_focus"

    # 10. BGM無音ドロップ（bgm_drop）：shared内の中盤〜後半（第1オチ twist）の1箇所に固定
    for b in script.beats:
        b.bgm_drop = False
    if len(early_shared) >= 5:
        payoff_window = early_shared[max(4, len(early_shared) // 2 - 1) :]
        twists = [b for b in payoff_window if b.section == "twist"]
        drop_target = twists[0] if twists else payoff_window[min(len(payoff_window) - 1, 2)]
        drop_target.bgm_drop = True
        drop_target.pause_after_ms = max(45, min(85, drop_target.pause_after_ms))

    if banner_count > 8:
        for b in script.beats[4:-1]:
            if banner_count <= 7:
                break
            if b.top_banner.strip():
                b.top_banner = ""
                banner_count -= 1

    # 11. V7 表現10倍化＋棒人間＆物理モーション（全69バリアント）0重複＆エピソード間被り防止割り当て
    assign_diverse_visual_variants(script.beats, ch.channel_id, recent_episode_variants=recent_episode_variants)

    return errors
