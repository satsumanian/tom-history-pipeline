"""地理・歴史ミステリー台本の決定論的品質検査・V4デュアル出力（YouTube 42s + TikTok 64s+）ガードモジュール"""

import re
from schemas import GeoEpisodeScript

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

BANNED_BORING_OPENERS = [
    r"^hey guys\b",
    r"^welcome back\b",
    r"^today we(?:'re| are)\b",
    r"^in this video\b",
    r"^have you ever wondered\b",
    r"^did you know\b",
]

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

# Beat 1（0.0秒フック）で絶対に避けるべき硬い新聞・お役所名詞（一気に興味を削ぐ語）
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

# Beat 1 に最低1つは含まれるべき好奇心・極端性トリガー語
HOOK_CURIOSITY_TRIGGERS = re.compile(
    r"\b(one|only|no|nobody|never|zero|every|illegal|banned|outlawed|impossible|"
    r"trapped|tricked|lied|secret|deadly|deadliest|strangest|weirdest|closest|"
    r"tomorrow|astronauts|space|this|imagine|believe|twice|free|against\s+the\s+rules|against\s+the\s+law)\b",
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


def compute_readability_metrics(beats: list) -> dict:
    """Flesch-Kincaid Grade Level・難解語数・YouTube版/TikTok版それぞれの推定尺（1.14x基準）を計算する"""
    lines = [strip_vocal_tags(b.line) for b in beats if strip_vocal_tags(b.line)]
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
            clean = re.sub(r"[^a-zA-Z0-9'-]", "", tok)
            if not clean:
                continue
            b_cnt += 1
            all_words.append(clean)
            syl = count_syllables(clean)
            is_mid_proper = t_idx > 0 and clean[0].isupper()
            if syl >= 3 and not is_mid_proper and clean.lower() not in ("literally", "actually"):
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

    # 1.14x 高速テンポ（約 2.95 words/sec）での推定秒数
    return {
        "fk_grade": round(fk, 2),
        "total_words": len(all_words),
        "youtube_words": yt_words,
        "tiktok_base_words": tt_core_words,
        "tiktok_max_words": tt_full_words,
        "words_per_sentence": round(word_cnt / sents_cnt, 1),
        "syllables_per_word": round(total_syls / word_cnt, 2),
        "hard_words": hard_words,
        "est_youtube_sec": round(yt_words / 2.95 + 0.3, 1),
        "est_tiktok_sec": round(tt_core_words / 2.95 + 0.4, 1),
        "est_tiktok_max_sec": round(tt_full_words / 2.95 + 0.4, 1),
    }


def lint_script(script: GeoEpisodeScript, valid_media_ids: set[str] | None = None) -> list[str]:
    """デュアル出力（YouTube ~42s / TikTok 64s+）の1.14x高速カット・接合部・ネタバレ防止・平易度を検証する"""
    errors: list[str] = []
    valid_media = sorted(valid_media_ids) if valid_media_ids else []
    valid_media_set = set(valid_media)

    if not script.hook_badge.strip():
        script.hook_badge = script.region_label or "GEOGRAPHY MYSTERY"
    script.hook_badge = script.hook_badge.strip().upper()

    # 1. 総ビート数（1.14x 高速 3.5秒/カット＋予備2カットで確実に 62.5s+ を作るため 18-22 ビート、目標 20 ビート）
    if len(script.beats) < 18:
        errors.append(
            f"Too few total beats ({len(script.beats)}). Aim for 20 fast beats (12 `shared` + 6 `tiktok_bonus` + 2 `tiktok_reserve`, 9-13 words each)!"
        )
    elif len(script.beats) > 22:
        errors.append(f"Too many beats ({len(script.beats)}). Keep to 19-21 crisp beats.")

    if not script.beats:
        return errors

    # 2. Tier 順序と境界の正規化（先頭 hook と末尾 loop_end は必ず shared）
    script.beats[0].tier = "shared"
    script.beats[0].section = "hook"
    script.beats[-1].tier = "shared"
    script.beats[-1].section = "loop_end"

    # tiktok_reserve が2個未満で tiktok_bonus が十分ある場合、末尾から2個まで reserve へ整列
    middle_beats = script.beats[1:-1]
    bonus_indices = [i + 1 for i, b in enumerate(middle_beats) if b.tier == "tiktok_bonus"]
    reserve_indices = [i + 1 for i, b in enumerate(middle_beats) if b.tier == "tiktok_reserve"]

    while len(reserve_indices) < 2 and len(bonus_indices) >= 6:
        promoted = bonus_indices.pop()
        script.beats[promoted].tier = "tiktok_reserve"
        reserve_indices.insert(0, promoted)
    if len(reserve_indices) > 2:
        for extra_r in reserve_indices[:-2]:
            script.beats[extra_r].tier = "tiktok_bonus"
        reserve_indices = reserve_indices[-2:]
        bonus_indices = [i for i in range(1, len(script.beats) - 1) if script.beats[i].tier == "tiktok_bonus"]

    # ブロック順序検査（shared -> tiktok_bonus -> tiktok_reserve -> loop_end の順になっているか）
    first_non_shared = next((i for i in range(1, len(script.beats) - 1) if script.beats[i].tier != "shared"), None)
    if first_non_shared is None:
        errors.append(
            "Missing `tiktok_bonus` beats! Add 5 `tiktok_bonus` beats + 1 `tiktok_reserve` beat right before `loop_end`."
        )
    else:
        misplaced_shared = [
            script.beats[i].beat_id
            for i in range(first_non_shared, len(script.beats) - 1)
            if script.beats[i].tier == "shared"
        ]
        if misplaced_shared:
            errors.append(
                f"`shared` beat(s) {misplaced_shared} appear after `tiktok_bonus` started. Keep all `shared` core beats together before `tiktok_bonus` (except final `loop_end`)."
            )
        if len(bonus_indices) < 4:
            errors.append(
                f"Only {len(bonus_indices)} `tiktok_bonus` beat(s). Include 4-6 fast `tiktok_bonus` beats telling the `HUMAN WILDCARD` chapter."
            )

    # 3. 0.0秒スクロールストッパー・フック品質＆ネタバレ防止チェック
    first_line = strip_vocal_tags(script.beats[0].line)
    first_low = first_line.lower()
    for pat in BANNED_BORING_OPENERS:
        if re.search(pat, first_low):
            errors.append(f"Beat 1 opens with filler ('{pat}'). Start directly at 0.0s with the paradox.")
    for dry_pat in BANNED_DRY_HOOK_NOUNS:
        if re.search(dry_pat, first_low):
            errors.append(
                f"Beat 1 uses a stiff newspaper word (`{dry_pat}`). Use punchy everyday words ('patch of free land', 'tiny town', 'deadly island') so viewers don't swipe!"
            )
    # "Both Egypt and Sudan refuse..." のようなニュース記事見出し調の国名報告オープナーをブロック
    if re.match(r"^(?:[Bb]oth\s+[A-Z][a-z]+|[Tt]he\s+(?:government|republic|kingdom|state)\s+of\b)", first_line) and not re.search(
        r"\b(on\s+earth|in\s+the\s+world|one\b|only\b|literally\b)", first_low
    ):
        errors.append(
            "Beat 1 sounds like a dry geopolitical news report ('Both X and Y...'). Start with a universal scroll-stopping riddle (e.g., 'There is ONE patch of free land on Earth literally NO country wants.') and reveal the country names in Beat 2!"
        )
    if not HOOK_CURIOSITY_TRIGGERS.search(first_low):
        errors.append(
            "Beat 1 lacks a strong curiosity/contrast power word (`ONE`, `NO`, `ONLY`, `illegal`, `banned`, `this`, `tomorrow`, `tricked`, `free`). Rewrite Beat 1 into an irresistible universal riddle!"
        )
    for s_pat in SPOILER_PATTERNS:
        if re.search(s_pat, first_low):
            errors.append(
                f"Beat 1 leaks a causal spoiler matching `{s_pat}`. Drop ONLY the shocking paradox at 0.0s and save the explanation for the `twist`!"
            )
            break

    # 4. シームレスループ終端チェック
    last_beat = script.beats[-1]
    last_line_clean = strip_vocal_tags(last_beat.line)
    if last_line_clean.endswith("?"):
        errors.append("Final beat (`loop_end`) ends with '?'. End with an unfinished bridge clause leading into Beat 1.")
    last_beat.line = re.sub(r"[.!]+$", "", last_beat.line.strip()).strip()
    if last_beat.line.lower().endswith((" the", " a", " an")):
        errors.append("Final beat (`loop_end`) ends mid-article ('the'/'a'). End with a clean clause bridge like 'why', 'where', or 'because'.")
    last_beat.pause_after_ms = 0
    script.loop_bridge_check = f"{strip_vocal_tags(last_beat.line)} {first_line}"

    # 5. YouTube版（~42秒）＆ TikTok版（63秒超）の語数バジェット検査（1.14x 高速発話基準）
    metrics = compute_readability_metrics(script.beats)
    yt_words = metrics["youtube_words"]
    tt_max_words = metrics["tiktok_max_words"]

    if yt_words < 108:
        errors.append(
            f"YouTube `shared` cut is too short ({yt_words} words, ~{metrics['est_youtube_sec']}s). Aim for 118-140 `shared` words (~40-46s)."
        )
    elif yt_words > 152:
        errors.append(
            f"YouTube `shared` cut is too long ({yt_words} words, ~{metrics['est_youtube_sec']}s). Tighten `shared` beats to 118-140 words and move extra details into `tiktok_bonus`."
        )

    if tt_max_words < 204:
        errors.append(
            f"Full TikTok word count is too short ({tt_max_words} words) to guarantee >62s at brisk 190 WPM! Expand total words across the 20 beats to 210-238 words."
        )
    elif tt_max_words > 250:
        errors.append(
            f"Full TikTok word count is too long ({tt_max_words} words). Tighten total words to 210-238 words."
        )

    # 6. お役所英語・論文接続詞・年号数字・FK難易度チェック
    all_text = f"{' '.join(strip_vocal_tags(b.line) for b in script.beats)} {script.title} {script.hook_badge}".lower()
    for pat in BANNED_CLICHES:
        if re.search(pat, all_text):
            errors.append(f"Contains banned AI cliche / CTA matching: {pat}")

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
        errors.append(
            f"Write years as digits (e.g., `1950`, `1918`) instead of spelling out years in {', '.join(spelled_years)}."
        )
    if found_academic:
        errors.append("Avoid stiff textbook/bureaucratic phrasing: " + "; ".join(found_academic[:5]))

    if metrics["fk_grade"] > 8.3:
        sample_hard = sorted(set(metrics["hard_words"]))[:8]
        errors.append(
            f"English vocabulary is too academic (FK Grade {metrics['fk_grade']:.1f} > 8.3 limit; target 6.0-7.5). "
            f"Shorten sentences and swap complex words ({sample_hard}) for vivid Grade 6-7 everyday speech."
        )

    # 7. 6種の visual_mode 多様性チェック（YouTube版だけでも4種以上、全体で5種以上）
    modes_all = {b.visual_mode for b in script.beats}
    modes_yt = {b.visual_mode for b in script.beats if b.tier == "shared"}
    if len(modes_all) < 5:
        errors.append(
            f"Only {len(modes_all)} visual_mode(s) used ({sorted(modes_all)}). Use at least 5 (ideally all 6) distinct visual modes."
        )
    elif len(modes_yt) < 4:
        errors.append(
            f"YouTube `shared` cut only uses {len(modes_yt)} visual_mode(s). Use at least 4-5 distinct visual modes inside `shared` beats."
        )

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

        # 1カット平均3.6秒の高速テンポを守るため、18語以上の長文滞在をブロック
        if w_count < 6:
            errors.append(f"Beat {b.beat_id} is too short ({w_count} words). Keep 8-15 words.")
        elif w_count > 17:
            errors.append(
                f"Beat {b.beat_id} is too wordy ({w_count} words -> stays on one screen >5.5s). Split or trim to 9-14 words for fast visual pacing!"
            )

        if idx < len(script.beats) - 1 and b.visual_mode == prev_mode:
            errors.append(
                f"Beat {b.beat_id} repeats `{b.visual_mode}` back-to-back. Switch visual layout on every beat!"
            )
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
                b.document.doc_header = "ARCHIVAL RECORD"
            if not b.document.stamp_label.strip():
                b.document.stamp_label = "VERIFIED RECORD"

        if b.visual_mode == "scale_compare":
            if b.compare.compare_type == "none":
                b.compare.compare_type = "unit_grid" if b.compare.grid_count >= 4 else "versus_cards"
            if b.compare.compare_type == "unit_grid":
                b.compare.grid_count = max(6, min(45, int(b.compare.grid_count or 20)))
            if b.compare.compare_type in used_compare_types:
                alt_order = ["unit_grid", "versus_cards", "timeline_jump", "area_bars", "big_stat"]
                b.compare.compare_type = next(
                    (c for c in alt_order if c not in used_compare_types),
                    b.compare.compare_type,
                )
                if b.compare.compare_type == "unit_grid" and b.compare.grid_count < 6:
                    b.compare.grid_count = 10
            used_compare_types.add(b.compare.compare_type)
            if not b.compare.headline.strip() or not b.compare.left_label.strip():
                errors.append(f"Beat {b.beat_id} (`scale_compare`) is missing comparison headline or labels.")
            b.compare.left_ratio = max(0.08, min(1.0, float(b.compare.left_ratio or 0.3)))
            b.compare.right_ratio = max(0.08, min(1.0, float(b.compare.right_ratio or 0.9)))

        b.map_action.zoom_scale = max(1.0, min(20.0, float(b.map_action.zoom_scale or 4.5)))
        if b.visual_mode in ("map_3d_tilt", "split_dual_view"):
            raw_pitch = float(b.map_action.camera_pitch or 0.0)
            b.map_action.camera_pitch = 38.0 if raw_pitch < 20.0 else max(26.0, min(48.0, raw_pitch))
            raw_bearing = float(b.map_action.camera_bearing or 0.0)
            if abs(raw_bearing) < 2.0:
                b.map_action.camera_bearing = -7.5 if idx % 2 == 0 else 7.5
            else:
                b.map_action.camera_bearing = max(-16.0, min(16.0, raw_bearing))
        b.map_action.pin_label = b.map_action.pin_label[:26].strip()

        if b.visual_mode == "split_dual_view":
            b.transition = "split_wipe"
        elif b.visual_mode == "document_highlight" and b.transition == "split_wipe":
            b.transition = "whip_zoom"

        if b.top_banner.strip():
            if re.search(r"\b(the\s+loop|loop\s+end|conclusion|end\s+card|summary)\b", b.top_banner, re.IGNORECASE):
                b.top_banner = ""
            else:
                banner_count += 1
                if len(b.top_banner.split()) > 5:
                    b.top_banner = " ".join(b.top_banner.split()[:5])

        # V3のキレあるジャンプカット間（0〜25ms）へ完全復帰！
        if idx == len(script.beats) - 1:
            b.pause_after_ms = 0
        elif b.bgm_drop or b.section == "twist":
            b.pause_after_ms = max(40, min(85, b.pause_after_ms))
        else:
            b.pause_after_ms = max(0, min(25, b.pause_after_ms))

        line_tokens = {re.sub(r"[^a-z0-9]", "", w.lower()): re.sub(r"[^A-Za-z0-9'-]", "", w) for w in words}
        normalized_hl: list[str] = []
        for phrase in b.highlight_words:
            for sub_w in str(phrase).split():
                key = re.sub(r"[^a-z0-9]", "", sub_w.lower())
                if key and key in line_tokens and len(key) >= 2:
                    if key not in [re.sub(r"[^a-z0-9]", "", x.lower()) for x in normalized_hl]:
                        normalized_hl.append(line_tokens[key])
        b.highlight_words = normalized_hl[:2]

    # 8. デュアル接合部（Splice Point）の画面モード衝突を自動解消
    # loop_end は (a) YouTube版の直前sharedビート, (b) TikTok版の末尾bonusビート,
    # (c) reserve挿入時のreserveビート, (d) ループ先のBeat 1 のいずれとも被らないモードへ調整する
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
        all_6_modes = ["map_3d_tilt", "globe_zoom", "archive_collage", "split_dual_view", "scale_compare", "document_highlight"]
        chosen_mode = next((m for m in all_6_modes if m not in forbidden_loop_modes), None)
        if chosen_mode:
            last_beat.visual_mode = chosen_mode
            if chosen_mode in ("map_3d_tilt", "globe_zoom"):
                last_beat.archive_media_id = ""
                last_beat.map_action.zoom_scale = max(4.5, last_beat.map_action.zoom_scale)
                if chosen_mode == "map_3d_tilt":
                    last_beat.map_action.camera_pitch = 38.0
                    last_beat.map_action.camera_bearing = 8.0
            elif chosen_mode in ("archive_collage", "split_dual_view") and valid_media:
                last_beat.archive_media_id = valid_media[0]
                if not last_beat.archive_caption.strip():
                    last_beat.archive_caption = script.region_label
                if chosen_mode == "split_dual_view":
                    last_beat.transition = "split_wipe"
                    last_beat.map_action.camera_pitch = 35.0
            elif chosen_mode == "document_highlight":
                last_beat.archive_media_id = ""
                if not last_beat.document.highlighted_phrase.strip():
                    w_l = strip_vocal_tags(last_beat.line).split()
                    last_beat.document.highlighted_phrase = " ".join(w_l[:4])
                    last_beat.document.quote_after = " ".join(w_l[4:])
                    last_beat.document.doc_header = "CASE RECORD"
                    last_beat.document.stamp_label = "UNRESOLVED"
            elif chosen_mode == "scale_compare":
                last_beat.archive_media_id = ""
                if not last_beat.compare.headline.strip():
                    last_beat.compare.compare_type = "big_stat"
                    last_beat.compare.headline = script.hook_badge
                    last_beat.compare.left_label = script.region_label
                    last_beat.compare.left_value = "100%"
                    last_beat.compare.right_label = "STATUS"
                    last_beat.compare.right_value = "ACTIVE"

    # 9. ハイブリッド字幕（center_impact）配分：shared内に1箇所（YouTube・TikTok共通）＋ tiktok_bonus内に1箇所
    for b in script.beats:
        if b.visual_mode in ("document_highlight", "scale_compare", "split_dual_view"):
            b.caption_style = "lower_focus"
    script.beats[0].caption_style = "lower_focus"
    script.beats[-1].caption_style = "lower_focus"
    for b in reserve_list:
        b.caption_style = "lower_focus"

    shared_mid = early_shared[1:] if len(early_shared) > 1 else []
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
    elif len(bonus_impacts) == 0:
        cands_b = [b for b in bonus_list if b.visual_mode in ("map_3d_tilt", "globe_zoom", "archive_collage")]
        if cands_b:
            min(cands_b, key=lambda x: len(x.line.split())).caption_style = "center_impact"

    # 10. BGM無音ドロップ（bgm_drop）：YouTube版・TikTok版の両方で効くよう、shared後半（核心ペイオフ）の1箇所に固定
    for b in script.beats:
        b.bgm_drop = False
    if len(early_shared) >= 4:
        payoff_window = early_shared[max(3, len(early_shared) // 2) :]
        twists = [b for b in payoff_window if b.section == "twist"]
        drop_target = twists[0] if twists else payoff_window[min(len(payoff_window) - 1, len(payoff_window) // 2)]
        drop_target.bgm_drop = True
        drop_target.pause_after_ms = max(45, min(85, drop_target.pause_after_ms))

    if banner_count > 7:
        for b in script.beats[3:-1]:
            if banner_count <= 6:
                break
            if b.top_banner.strip():
                b.top_banner = ""
                banner_count -= 1

    return errors
