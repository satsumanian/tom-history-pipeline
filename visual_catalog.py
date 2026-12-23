"""V6 表現10倍化（全57ビジュアル・バリアント ＆ 10トランジション）マスターレジストリ

設計方針:
1. Gemini の response_schema 肥大化（HTTP 400）を防ぐため、`schemas.py` 側は `visual_variant: str` の軽量設計を維持しつつ、
   全57バリアントの正規名・所属ステージ・質感グループ・チャンネル適性・文脈推論ルールを本モジュールで一元管理する。
2. 1本の動画内で同一バリアントの2回使用を完全禁止（0重複強制）し、かつ隣り合うビートで
   同じ質感グループ（紙・デジタルUI・実写・データ・地図・タイポ）が連続しにくい異素材ローテーションを行う。
"""

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class VariantSpec:
    """1つの視覚表現バリアントのメタデータ"""

    variant_id: str
    visual_mode: str
    texture_group: str  # "paper" | "digital_ui" | "photo" | "data" | "geo" | "kinetic"
    max_per_video: int = 1
    channels: tuple[str, ...] = ("geo_mystery", "money_loopholes", "extreme_science")
    keywords: tuple[str, ...] = ()
    default_sfx: str = ""
    preferred_transition: str = ""


# 全57ビジュアル・バリアント定義
VARIANT_SPECS: tuple[VariantSpec, ...] = (
    # === A. document_highlight（文書・テキスト・証拠UI系：12種） ===
    VariantSpec(
        "newspaper_frontpage",
        "document_highlight",
        "paper",
        keywords=("news", "headline", "paper", "press", "public", "promo", "campaign", "launched", "world", "famous", "history"),
        default_sfx="paper_flip",
        preferred_transition="paper_slide_tear",
    ),
    VariantSpec(
        "cia_redacted",
        "document_highlight",
        "paper",
        keywords=("secret", "classified", "hidden", "cover", "spy", "military", "cia", "pentagon", "treaty", "redact", "banned", "illegal"),
        default_sfx="redact_rip",
        preferred_transition="paper_slide_tear",
    ),
    VariantSpec(
        "fine_print_magnifier",
        "document_highlight",
        "paper",
        keywords=("fine print", "clause", "loophole", "catalog", "terms", "contract", "policy", "rule", "disclaimer", "small print", "cents"),
        default_sfx="marker_swipe",
        preferred_transition="iris_circle_wipe",
    ),
    VariantSpec(
        "bank_check",
        "document_highlight",
        "paper",
        channels=("money_loopholes", "geo_mystery", "extreme_science"),
        keywords=("check", "cheque", "paid", "cash", "bank", "invoice", "bill", "million", "dollar", "$", "refund", "settlement", "wire"),
        default_sfx="paper_flip",
        preferred_transition="paper_slide_tear",
    ),
    VariantSpec(
        "breaking_news_tv",
        "document_highlight",
        "digital_ui",
        keywords=("lawsuit", "sued", "collapse", "disaster", "crash", "emergency", "breaking", "alert", "shock", "evacuat", "bankrupt", "scandal"),
        default_sfx="alarm_pulse",
        preferred_transition="glitch_rgb",
    ),
    VariantSpec(
        "smartphone_sms",
        "document_highlight",
        "digital_ui",
        keywords=("message", "text", "told", "warned", "replied", "refused", "rejected", "asked", "called", "said", "quote"),
        default_sfx="sms_pop",
        preferred_transition="vertical_elevator",
    ),
    VariantSpec(
        "leaked_email",
        "document_highlight",
        "digital_ui",
        keywords=("email", "memo", "internal", "executive", "engineer", "ceo", "company", "board", "boss", "ignored", "warning", "leak"),
        default_sfx="sms_pop",
        preferred_transition="vertical_elevator",
    ),
    VariantSpec(
        "search_bar_reveal",
        "document_highlight",
        "digital_ui",
        keywords=("why", "search", "weird", "bizarre", "rule", "precedent", "law", "fact", "google", "lookup", "definition", "meaning"),
        default_sfx="type_tick",
        preferred_transition="whip_zoom",
    ),
    VariantSpec(
        "terminal_error_log",
        "document_highlight",
        "digital_ui",
        channels=("extreme_science", "money_loopholes", "geo_mystery"),
        keywords=("bug", "code", "software", "metric", "imperial", "system", "computer", "error", "overflow", "sensor", "glitch", "crash", "orbit"),
        default_sfx="error_buzz",
        preferred_transition="glitch_rgb",
    ),
    VariantSpec(
        "court_verdict_card",
        "document_highlight",
        "paper",
        keywords=("court", "judge", "verdict", "ruled", "federal", "supreme", "lawsuit", "case", "legal", "s.d.n.y", "docket", "sued", "precedent"),
        default_sfx="gavel_slam",
        preferred_transition="impact_cut",
    ),
    VariantSpec(
        "sticky_note_board",
        "document_highlight",
        "paper",
        keywords=("forgot", "joke", "oversight", "mistake", "tiny", "note", "trick", "clever", "genius", "idea", "plan", "loophole"),
        default_sfx="paper_flip",
        preferred_transition="paper_slide_tear",
    ),
    VariantSpec(
        "archival_dossier",
        "document_highlight",
        "paper",
        keywords=("treaty", "archive", "record", "18", "19", "official", "charter", "agreement", "border", "colony"),
        default_sfx="paper_flip",
        preferred_transition="paper_slide_tear",
    ),
    # === B. archive_collage（実写写真演出系：10種） ===
    VariantSpec(
        "full_bleed_callout",
        "archive_collage",
        "photo",
        keywords=("jet", "fighter", "space", "bridge", "tower", "island", "ocean", "desert", "plane", "rocket", "ship", "monster"),
        default_sfx="sub_boom",
        preferred_transition="impact_cut",
    ),
    VariantSpec(
        "torn_magazine_cutout",
        "archive_collage",
        "paper",
        keywords=("student", "man", "woman", "founder", "pilot", "engineer", "inventor", "person", "kid", "leonard", "spotted", "genius"),
        default_sfx="redact_rip",
        preferred_transition="paper_slide_tear",
    ),
    VariantSpec(
        "spotlight_dim_zoom",
        "archive_collage",
        "photo",
        keywords=("detail", "hidden", "crack", "bolt", "tiny", "spot", "secret", "proof", "evidence", "missed", "zoom"),
        default_sfx="shutter_click",
        preferred_transition="iris_circle_wipe",
    ),
    VariantSpec(
        "corkboard_red_string",
        "archive_collage",
        "paper",
        keywords=("conspiracy", "link", "connected", "scheme", "network", "investors", "both", "together", "plan", "investigation"),
        default_sfx="chalk_draw",
        preferred_transition="whip_pan",
    ),
    VariantSpec(
        "contact_sheet_strip",
        "archive_collage",
        "photo",
        keywords=("decades", "years", "series", "docuseries", "netflix", "film", "history", "timeline", "archive", "moments"),
        default_sfx="shutter_click",
        preferred_transition="film_burn_flash",
    ),
    VariantSpec(
        "crt_tv_broadcast",
        "archive_collage",
        "digital_ui",
        keywords=("commercial", "tv", "ad", "broadcast", "198", "199", "live", "footage", "aired", "disclaimer", "screen"),
        default_sfx="glitch_zap",
        preferred_transition="glitch_rgb",
    ),
    VariantSpec(
        "cctv_viewfinder",
        "archive_collage",
        "digital_ui",
        keywords=("military", "pentagon", "border", "restricted", "forbidden", "base", "radar", "patrol", "guard", "camera", "orbit"),
        default_sfx="sonar_ping",
        preferred_transition="shutter_blink",
    ),
    VariantSpec(
        "parallax_depth_card",
        "archive_collage",
        "photo",
        keywords=("judge", "court", "hq", "headquarters", "building", "empire", "giant", "massive", "corporate", "city"),
        default_sfx="map_whoosh",
        preferred_transition="whip_zoom",
    ),
    VariantSpec(
        "before_after_slider",
        "archive_collage",
        "photo",
        keywords=("changed", "after", "before", "collapse", "ruin", "rebuilt", "fixed", "updated", "difference", "transform"),
        default_sfx="shutter_click",
        preferred_transition="split_wipe",
    ),
    VariantSpec(
        "polaroid_evidence",
        "archive_collage",
        "photo",
        keywords=("photo", "picture", "snapshot", "memory", "artifact", "clue"),
        default_sfx="shutter_click",
        preferred_transition="shutter_blink",
    ),
    # === C. split_dual_view（2画面・マルチレイアウト系：6種） ===
    VariantSpec(
        "split_top_bottom_map",
        "split_dual_view",
        "geo",
        channels=("geo_mystery", "money_loopholes", "extreme_science"),
        keywords=("border", "island", "country", "region", "location", "map", "territory", "coast"),
        default_sfx="map_whoosh",
        preferred_transition="split_wipe",
    ),
    VariantSpec(
        "split_left_right_photo",
        "split_dual_view",
        "photo",
        keywords=("versus", "vs", "between", "two", "both", "battle", "rivals", "protected", "sued", "clash"),
        default_sfx="shutter_click",
        preferred_transition="split_wipe",
    ),
    VariantSpec(
        "split_diagonal_clash",
        "split_dual_view",
        "photo",
        keywords=("against", "fight", "blunder", "lawsuit", "conflict", "divided", "split", "opposing", "war"),
        default_sfx="sub_boom",
        preferred_transition="impact_cut",
    ),
    VariantSpec(
        "split_photo_plus_stat",
        "split_dual_view",
        "data",
        keywords=("raised", "investors", "million", "billion", "thousand", "days", "meters", "feet", "percent", "$"),
        default_sfx="data_tick",
        preferred_transition="vertical_elevator",
    ),
    VariantSpec(
        "pip_inset_focus",
        "split_dual_view",
        "geo",
        keywords=("site", "facility", "launch", "headquarters", "point", "spot", "here", "exact"),
        default_sfx="sonar_ping",
        preferred_transition="iris_circle_wipe",
    ),
    VariantSpec(
        "triple_triptych_panels",
        "split_dual_view",
        "photo",
        keywords=("three", "steps", "then", "series", "across", "multiple", "chain", "everyone"),
        default_sfx="shutter_click",
        preferred_transition="whip_pan",
    ),
    # === D. financial_chart（金融・チャート系：8種） ===
    VariantSpec(
        "candlestick_crash",
        "financial_chart",
        "data",
        keywords=("crash", "plunge", "bankrupt", "collapsed", "wiped", "lost", "loss", "tanked", "down", "zero"),
        default_sfx="alarm_pulse",
        preferred_transition="glitch_rgb",
    ),
    VariantSpec(
        "neon_area_surge",
        "financial_chart",
        "data",
        keywords=("points", "surge", "skyrocket", "soared", "jump", "growth", "profit", "boom", "peak", "7 million"),
        default_sfx="data_tick",
        preferred_transition="whip_zoom",
    ),
    VariantSpec(
        "waterfall_cost_bars",
        "financial_chart",
        "data",
        keywords=("cost", "discount", "cents", "price", "save", "savings", "margin", "cheap", "loophole", "calculation"),
        default_sfx="flap_click",
        preferred_transition="vertical_elevator",
    ),
    VariantSpec(
        "donut_share_ring",
        "financial_chart",
        "data",
        keywords=("percent", "%", "share", "half", "98%", "99%", "ratio", "portion", "majority"),
        default_sfx="data_tick",
        preferred_transition="iris_circle_wipe",
    ),
    VariantSpec(
        "cash_stack_tower",
        "financial_chart",
        "data",
        keywords=("cash", "money", "dollar", "million", "billion", "payout", "wealth", "fortune", "rich"),
        default_sfx="flap_click",
        preferred_transition="vertical_elevator",
    ),
    VariantSpec(
        "stock_ticker_tape",
        "financial_chart",
        "digital_ui",
        keywords=("stock", "market", "wall street", "shares", "investors", "valuation", "nasdaq", "trading"),
        default_sfx="type_tick",
        preferred_transition="whip_pan",
    ),
    VariantSpec(
        "receipt_itemized",
        "financial_chart",
        "paper",
        keywords=("receipt", "check", "fee", "charge", "shipping", "bought", "purchase", "order", "refund", "pudding"),
        default_sfx="paper_flip",
        preferred_transition="paper_slide_tear",
    ),
    VariantSpec(
        "vault_counter_flip",
        "financial_chart",
        "digital_ui",
        keywords=("total", "count", "number", "seven", "700", "million", "points", "miles", "debt"),
        default_sfx="flap_click",
        preferred_transition="impact_cut",
    ),
    # === E. telemetry_blueprint（科学・設計図・システム異常系：6種） ===
    VariantSpec(
        "radial_overload_dial",
        "telemetry_blueprint",
        "data",
        keywords=("stress", "load", "double", "weight", "pressure", "force", "overload", "limit", "snap", "collapse"),
        default_sfx="alarm_pulse",
        preferred_transition="impact_cut",
    ),
    VariantSpec(
        "unit_mismatch_wires",
        "telemetry_blueprint",
        "digital_ui",
        keywords=("metric", "imperial", "pound", "newton", "kilogram", "unit", "convert", "math", "bug", "mismatch", "software"),
        default_sfx="error_buzz",
        preferred_transition="glitch_rgb",
    ),
    VariantSpec(
        "countdown_abort_clock",
        "telemetry_blueprint",
        "digital_ui",
        keywords=("second", "minute", "countdown", "launch", "rocket", "abort", "explode", "37", "timer", "deadline"),
        default_sfx="alarm_pulse",
        preferred_transition="shutter_blink",
    ),
    VariantSpec(
        "ekg_survival_monitor",
        "telemetry_blueprint",
        "digital_ui",
        keywords=("surviv", "oxygen", "heart", "breath", "days", "cold", "freeze", "starv", "vital", "human", "alive", "sea"),
        default_sfx="sonar_ping",
        preferred_transition="glitch_rgb",
    ),
    VariantSpec(
        "blueprint_scan_xray",
        "telemetry_blueprint",
        "data",
        keywords=("design", "blueprint", "bolt", "steel", "beam", "wing", "hull", "structure", "crack", "tower", "bridge"),
        default_sfx="sonar_ping",
        preferred_transition="iris_circle_wipe",
    ),
    VariantSpec(
        "pressure_depth_gauge",
        "telemetry_blueprint",
        "data",
        keywords=("deep", "depth", "ocean", "height", "altitude", "feet", "km", "orbit", "heat", "temperature", "drill", "borehole"),
        default_sfx="sonar_ping",
        preferred_transition="vertical_elevator",
    ),
    # === F. scale_compare（比較・因果図解・キネティック文字系：10種） ===
    VariantSpec(
        "kinetic_big_punch",
        "scale_compare",
        "kinetic",
        keywords=("reason", "why", "truth", "never", "impossible", "loophole", "secret", "trap", "zero", "one"),
        default_sfx="sub_boom",
        preferred_transition="impact_cut",
    ),
    VariantSpec(
        "domino_cause_chain",
        "scale_compare",
        "data",
        keywords=("trigger", "chain", "led to", "caused", "then", "result", "cascade", "domino", "error"),
        default_sfx="flap_click",
        preferred_transition="whip_pan",
    ),
    VariantSpec(
        "timeline_rail_scroll",
        "scale_compare",
        "data",
        keywords=("years", "century", "decade", "19", "20", "timeline", "later", "ago", "since", "history"),
        default_sfx="data_tick",
        preferred_transition="whip_pan",
    ),
    VariantSpec(
        "scale_balance_tilt",
        "scale_compare",
        "data",
        keywords=("cost", "worth", "price", "value", "vs", "versus", "heavy", "discount", "unfair", "weigh"),
        default_sfx="sub_boom",
        preferred_transition="whip_zoom",
    ),
    VariantSpec(
        "checklist_fail_stamp",
        "scale_compare",
        "digital_ui",
        keywords=("fail", "forgot", "missed", "check", "rule", "safety", "test", "audit", "broken", "ignored"),
        default_sfx="error_buzz",
        preferred_transition="impact_cut",
    ),
    VariantSpec("unit_grid", "scale_compare", "data", keywords=("times", "bigger", "smaller", "manhattan", "football", "blocks", "units"), default_sfx="data_tick"),
    VariantSpec("area_bars", "scale_compare", "data", keywords=("size", "area", "distance", "wide", "tall", "compare", "bar"), default_sfx="data_tick"),
    VariantSpec("versus_cards", "scale_compare", "data", keywords=("vs", "versus", "instead", "actual", "expected", "real"), default_sfx="sub_boom"),
    VariantSpec("timeline_jump", "scale_compare", "data", keywords=("jump", "became", "turned", "from", "to"), default_sfx="data_tick"),
    VariantSpec("big_stat", "scale_compare", "data", keywords=("million", "billion", "thousand", "total", "record", "days"), default_sfx="sub_boom"),
    # === G. globe_zoom / map_3d_tilt（地図・衛星系：5種） ===
    VariantSpec("globe_orbital_dive", "globe_zoom", "geo", keywords=("earth", "planet", "world", "global", "orbit", "continent"), default_sfx="map_whoosh", preferred_transition="whip_zoom"),
    VariantSpec("map_3d_drone", "map_3d_tilt", "geo", keywords=("city", "town", "region", "state", "country", "flying", "land"), default_sfx="map_whoosh", preferred_transition="whip_zoom"),
    VariantSpec("map_radar_sweep", "map_3d_tilt", "digital_ui", keywords=("radar", "military", "zone", "airspace", "sea", "ocean", "search", "signal"), default_sfx="sonar_ping", preferred_transition="iris_circle_wipe"),
    VariantSpec("map_route_tracker", "map_3d_tilt", "geo", keywords=("flight", "route", "travel", "journey", "ship", "miles", "km", "from", "across"), default_sfx="map_whoosh", preferred_transition="whip_pan"),
    VariantSpec("map_border_spotlight", "map_3d_tilt", "geo", keywords=("border", "line", "claim", "dispute", "island", "enclave", "treaty", "split"), default_sfx="chalk_draw", preferred_transition="iris_circle_wipe"),
)

VARIANT_BY_ID: dict[str, VariantSpec] = {v.variant_id: v for v in VARIANT_SPECS}

VARIANTS_BY_MODE: dict[str, tuple[str, ...]] = {}
for _mode in (
    "document_highlight",
    "archive_collage",
    "split_dual_view",
    "financial_chart",
    "telemetry_blueprint",
    "scale_compare",
    "globe_zoom",
    "map_3d_tilt",
):
    VARIANTS_BY_MODE[_mode] = tuple(v.variant_id for v in VARIANT_SPECS if v.visual_mode == _mode)

# チャンネル別の推奨優先順位（同じスコアのときに各チャンネルの個性を際立たせる）
CHANNEL_VARIANT_PRIORITY: dict[str, dict[str, tuple[str, ...]]] = {
    "geo_mystery": {
        "document_highlight": (
            "newspaper_frontpage",
            "cia_redacted",
            "archival_dossier",
            "search_bar_reveal",
            "court_verdict_card",
            "breaking_news_tv",
            "sticky_note_board",
            "fine_print_magnifier",
            "leaked_email",
            "smartphone_sms",
            "bank_check",
            "terminal_error_log",
        ),
        "archive_collage": (
            "full_bleed_callout",
            "spotlight_dim_zoom",
            "torn_magazine_cutout",
            "corkboard_red_string",
            "cctv_viewfinder",
            "contact_sheet_strip",
            "parallax_depth_card",
            "before_after_slider",
            "crt_tv_broadcast",
            "polaroid_evidence",
        ),
        "split_dual_view": (
            "split_top_bottom_map",
            "pip_inset_focus",
            "split_diagonal_clash",
            "split_left_right_photo",
            "split_photo_plus_stat",
            "triple_triptych_panels",
        ),
        "scale_compare": (
            "unit_grid",
            "timeline_rail_scroll",
            "kinetic_big_punch",
            "scale_balance_tilt",
            "domino_cause_chain",
            "area_bars",
            "versus_cards",
            "timeline_jump",
            "big_stat",
            "checklist_fail_stamp",
        ),
        "map_3d_tilt": (
            "map_border_spotlight",
            "map_3d_drone",
            "map_route_tracker",
            "map_radar_sweep",
        ),
    },
    "money_loopholes": {
        "document_highlight": (
            "fine_print_magnifier",
            "bank_check",
            "newspaper_frontpage",
            "court_verdict_card",
            "breaking_news_tv",
            "leaked_email",
            "sticky_note_board",
            "smartphone_sms",
            "search_bar_reveal",
            "cia_redacted",
            "archival_dossier",
            "terminal_error_log",
        ),
        "archive_collage": (
            "full_bleed_callout",
            "torn_magazine_cutout",
            "crt_tv_broadcast",
            "parallax_depth_card",
            "spotlight_dim_zoom",
            "corkboard_red_string",
            "before_after_slider",
            "contact_sheet_strip",
            "cctv_viewfinder",
            "polaroid_evidence",
        ),
        "split_dual_view": (
            "split_photo_plus_stat",
            "split_diagonal_clash",
            "split_left_right_photo",
            "triple_triptych_panels",
            "pip_inset_focus",
            "split_top_bottom_map",
        ),
        "financial_chart": (
            "waterfall_cost_bars",
            "candlestick_crash",
            "vault_counter_flip",
            "cash_stack_tower",
            "neon_area_surge",
            "receipt_itemized",
            "stock_ticker_tape",
            "donut_share_ring",
        ),
        "scale_compare": (
            "scale_balance_tilt",
            "kinetic_big_punch",
            "domino_cause_chain",
            "checklist_fail_stamp",
            "versus_cards",
            "timeline_rail_scroll",
            "unit_grid",
            "big_stat",
            "area_bars",
            "timeline_jump",
        ),
        "map_3d_tilt": (
            "map_3d_drone",
            "map_route_tracker",
            "map_border_spotlight",
            "map_radar_sweep",
        ),
    },
    "extreme_science": {
        "document_highlight": (
            "terminal_error_log",
            "leaked_email",
            "breaking_news_tv",
            "cia_redacted",
            "newspaper_frontpage",
            "smartphone_sms",
            "sticky_note_board",
            "search_bar_reveal",
            "fine_print_magnifier",
            "court_verdict_card",
            "archival_dossier",
            "bank_check",
        ),
        "archive_collage": (
            "full_bleed_callout",
            "cctv_viewfinder",
            "spotlight_dim_zoom",
            "before_after_slider",
            "torn_magazine_cutout",
            "contact_sheet_strip",
            "crt_tv_broadcast",
            "parallax_depth_card",
            "corkboard_red_string",
            "polaroid_evidence",
        ),
        "split_dual_view": (
            "split_photo_plus_stat",
            "pip_inset_focus",
            "split_diagonal_clash",
            "triple_triptych_panels",
            "split_left_right_photo",
            "split_top_bottom_map",
        ),
        "telemetry_blueprint": (
            "unit_mismatch_wires",
            "radial_overload_dial",
            "countdown_abort_clock",
            "ekg_survival_monitor",
            "blueprint_scan_xray",
            "pressure_depth_gauge",
        ),
        "scale_compare": (
            "checklist_fail_stamp",
            "domino_cause_chain",
            "kinetic_big_punch",
            "scale_balance_tilt",
            "timeline_rail_scroll",
            "unit_grid",
            "big_stat",
            "area_bars",
            "versus_cards",
            "timeline_jump",
        ),
        "map_3d_tilt": (
            "map_radar_sweep",
            "map_route_tracker",
            "map_3d_drone",
            "map_border_spotlight",
        ),
    },
}

ALL_TRANSITIONS: tuple[str, ...] = (
    "whip_zoom",
    "whip_pan",
    "split_wipe",
    "impact_cut",
    "shutter_blink",
    "glitch_rgb",
    "paper_slide_tear",
    "iris_circle_wipe",
    "film_burn_flash",
    "vertical_elevator",
)


def _extract_beat_context_text(beat) -> str:
    """ビートのセリフ・ヘッダー・見出し等を結合して文脈キーワード照合用テキストを作る"""
    parts = [
        getattr(beat, "line", "") or "",
        getattr(beat, "top_banner", "") or "",
        getattr(beat, "archive_caption", "") or "",
        getattr(beat, "visual_subtext", "") or "",
    ]
    doc = getattr(beat, "document", None)
    if doc:
        parts.extend([doc.doc_header or "", doc.highlighted_phrase or "", doc.stamp_label or ""])
    cmp = getattr(beat, "compare", None)
    if cmp:
        parts.extend([cmp.headline or "", cmp.left_label or "", cmp.right_label or "", cmp.callout_note or ""])
    ch = getattr(beat, "chart", None)
    if ch:
        parts.extend([ch.headline or "", ch.callout_tag or "", ch.chart_type or ""])
    bp = getattr(beat, "blueprint", None)
    if bp:
        parts.extend([bp.headline or "", bp.status_badge or "", bp.diagram_type or ""])
    return " ".join(parts).lower()


def _normalize_candidate_variant(raw_variant: str, mode: str) -> str:
    """AIが指定した文字列を正規バリアントIDへ照合する（不一致なら空文字）"""
    clean = re.sub(r"[^a-z0-9_]", "", (raw_variant or "").strip().lower())
    if clean in VARIANT_BY_ID and VARIANT_BY_ID[clean].visual_mode == mode:
        return clean
    # scale_compare / chart / blueprint の従来サブタイプ名からの緩やかなエイリアス吸収
    alias_map = {
        "crash_line": "candlestick_crash",
        "spike_line": "neon_area_surge",
        "cost_breakdown": "waterfall_cost_bars",
        "stress_gauge": "radial_overload_dial",
        "unit_mismatch": "unit_mismatch_wires",
        "countdown_failure": "countdown_abort_clock",
        "survival_vitals": "ekg_survival_monitor",
    }
    mapped = alias_map.get(clean, "")
    if mapped and VARIANT_BY_ID[mapped].visual_mode == mode:
        return mapped
    return ""


def assign_diverse_visual_variants(beats: list, channel_id: str) -> None:
    """全ビートの visual_variant を決定論的に最適割り当てする：
    1. 0秒開幕（Beat 1）は写真系なら必ず枠なし高インパクト演出（full_bleed_callout 等）を優先。
    2. 1本の動画内で同一 visual_variant の重複使用を完全禁止（利用可能候補が尽きるまで 0重複強制）。
    3. 隣り合うビートで同じ質感グループ（paper / digital_ui / photo / data / geo / kinetic）が連続しないよう異素材ローテーション。
    4. トランジションも10種全体から文脈に合わせて多彩に分散させる。
    """
    used_variants: set[str] = set()
    trans_counts: dict[str, int] = {}
    prev_texture: str = ""
    prev_transition: str = ""
    ch_prio = CHANNEL_VARIANT_PRIORITY.get(channel_id, CHANNEL_VARIANT_PRIORITY["geo_mystery"])

    for idx, b in enumerate(beats):
        mode = b.visual_mode
        pool = list(ch_prio.get(mode, VARIANTS_BY_MODE.get(mode, ())))
        if not pool:
            b.visual_variant = ""
            continue

        # 既存サブタイプからの初期ヒント取得
        raw_v = _normalize_candidate_variant(getattr(b, "visual_variant", ""), mode)
        if not raw_v:
            if mode == "scale_compare" and b.compare.compare_type in VARIANT_BY_ID:
                raw_v = b.compare.compare_type
            elif mode == "financial_chart":
                raw_v = _normalize_candidate_variant(b.chart.chart_type, mode)
            elif mode == "telemetry_blueprint":
                raw_v = _normalize_candidate_variant(b.blueprint.diagram_type, mode)

        ctx_text = _extract_beat_context_text(b)

        # 0秒開幕（Beat 1）は写真系ならフルブリード全面シネマを最優先
        if idx == 0 and mode == "archive_collage":
            chosen = "full_bleed_callout"
        # 最終 loop_end の scale_compare は紙なし超巨大キネティック文字を最優先（ラストの余韻最強）
        elif idx == len(beats) - 1 and mode == "scale_compare" and "kinetic_big_punch" not in used_variants:
            chosen = "kinetic_big_punch"
        else:
            # 候補をスコア評価して選択（未使用最優先＋異素材質感ボーナス＋文脈キーワード一致＋AI指定尊重）
            unused_pool = [vid for vid in pool if vid not in used_variants]
            eval_pool = unused_pool if unused_pool else pool

            best_vid = eval_pool[0]
            best_score = -999.0

            for rank, vid in enumerate(eval_pool):
                spec = VARIANT_BY_ID[vid]
                score = 0.0

                # 1. チャンネル優先順位ベーススコア
                score += (len(eval_pool) - rank) * 0.35

                # 2. 異素材テクスチャ衝突ボーナス（直前ビートと異なる質感なら大幅加点！）
                if prev_texture and spec.texture_group != prev_texture:
                    score += 5.5
                elif prev_texture and spec.texture_group == prev_texture:
                    score -= 4.5

                # 3. AI明示指定が未使用なら高リスペクト
                if vid == raw_v and vid not in used_variants:
                    score += 6.0

                # 4. 文脈キーワード一致スコア
                kw_hits = sum(1 for kw in spec.keywords if kw in ctx_text)
                score += min(4, kw_hits) * 3.2

                # 5. 古文書・ポラロイドは安易に序盤で消費せず本当に合うときだけ
                if vid in ("archival_dossier", "polaroid_evidence") and kw_hits == 0:
                    score -= 4.0

                # 6. BGM無音ドロップや重要ツイストの scale_compare は kinetic_big_punch / domino を優遇
                if getattr(b, "bgm_drop", False) and vid in ("kinetic_big_punch", "candlestick_crash", "radial_overload_dial", "breaking_news_tv", "cia_redacted"):
                    score += 3.5

                if score > best_score:
                    best_score = score
                    best_vid = vid

            chosen = best_vid

        b.visual_variant = chosen
        used_variants.add(chosen)
        chosen_spec = VARIANT_BY_ID[chosen]
        prev_texture = chosen_spec.texture_group

        # scale_compare の既存フィールドとの整合維持
        if mode == "scale_compare" and chosen in ("unit_grid", "area_bars", "timeline_jump", "versus_cards", "big_stat"):
            b.compare.compare_type = chosen  # type: ignore[assignment]

        # 補助サブテキスト（SMS差出人・メール件名・検索クエリ・小切手宛先等）が空なら自動補完
        if not (getattr(b, "visual_subtext", "") or "").strip():
            b.visual_subtext = _infer_visual_subtext(b, chosen, channel_id)

        # トランジション多様化（1動画で同じトランジションは最大2回まで＋バリアント相性優先で10種を満遍なく活用）
        if idx > 0:
            cur_tr = getattr(b, "transition", "whip_zoom")
            pref = chosen_spec.preferred_transition
            need_swap = (
                cur_tr == prev_transition
                or trans_counts.get(cur_tr, 0) >= 2
                or (pref and pref != cur_tr and trans_counts.get(pref, 0) == 0)
            )
            if need_swap:
                if pref and pref != prev_transition and trans_counts.get(pref, 0) < 2:
                    b.transition = pref  # type: ignore[assignment]
                else:
                    fallback_cycle = (
                        "paper_slide_tear",
                        "shutter_blink",
                        "iris_circle_wipe",
                        "vertical_elevator",
                        "glitch_rgb",
                        "film_burn_flash",
                        "split_wipe",
                        "whip_pan",
                        "whip_zoom",
                        "impact_cut",
                    )
                    b.transition = next(
                        (t for t in fallback_cycle if t != prev_transition and trans_counts.get(t, 0) < 2),
                        next((t for t in fallback_cycle if t != prev_transition), cur_tr),
                    )  # type: ignore[assignment]
            trans_counts[b.transition] = trans_counts.get(b.transition, 0) + 1
            prev_transition = b.transition


def _infer_visual_subtext(beat, variant_id: str, channel_id: str) -> str:
    """バリアント固有のリアリティ演出用サブテキストを既存ペイロードから自動補完する"""
    doc = getattr(beat, "document", None)
    if variant_id == "smartphone_sms":
        return (doc.doc_header if doc and doc.doc_header else "EXECUTIVE DESK")[:28]
    if variant_id == "leaked_email":
        return "INTERNAL // CONFIDENTIAL"
    if variant_id == "search_bar_reveal":
        phrase = doc.highlighted_phrase if doc and doc.highlighted_phrase else beat.top_banner or beat.line
        return " ".join(phrase.split()[:5])
    if variant_id == "bank_check":
        return (doc.doc_header if doc and doc.doc_header else "OFFICIAL PAYMENT ORDER")[:32]
    if variant_id == "breaking_news_tv":
        return "SPECIAL REPORT // LIVE COVERAGE"
    if variant_id == "terminal_error_log":
        return "ERR_0x7F // CRITICAL_MISMATCH"
    if variant_id == "crt_tv_broadcast":
        return f"CH-0{3 if channel_id == 'extreme_science' else (2 if channel_id == 'money_loopholes' else 1)} ARCHIVE TAPE"
    if variant_id == "cctv_viewfinder":
        return "CAM-04 // RESTRICTED SECTOR"
    if variant_id == "court_verdict_card":
        return "U.S. FEDERAL CASE ARCHIVE" if channel_id == "money_loopholes" else "OFFICIAL RULING RECORD"
    return (beat.top_banner or beat.archive_caption or "")[:32]
