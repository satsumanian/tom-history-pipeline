"""マルチチャンネル Shorts 用データスキーマ定義 (V5 二段オチ構成・自動コメント連動・3チャンネル指紋分離対応)

注意:
Gemini の構造化出力 (response_schema) で HTTP 400 エラーが発生するのを防ぐため、
Pydantic の Field(min_length=..., ge=..., le=...) 等の制約は一切付与しないこと。
長さ・数値範囲・構成ルールの検証はすべて linter.py 側で決定論的に実施する。
"""

from typing import Literal
from pydantic import BaseModel

# チャンネル別ビジュアルテーマ（Ch.1: 5種 / Ch.2: 4種 / Ch.3: 4種 — クロスチャンネル指紋分離）
VisualTheme = Literal[
    # Ch.1: GeoMystery (地理・国境)
    "tactical_dark",
    "vintage_parchment",
    "satellite_earth",
    "editorial_vox",
    "cold_alert",
    # Ch.2: Vault & Loophole (企業崩壊・法務)
    "wallstreet_noir",
    "legal_ivory",
    "ledger_slate",
    "vault_crimson",
    # Ch.3: Edge of Failure (極限科学・設計ミス)
    "blueprint_cyan",
    "hazard_amber",
    "orbital_void",
    "lab_sterile",
]

# 画面を多彩に変化させる9種の表現モード（既存8種 + V7 棒人間＆物理モーション解説）
VisualMode = Literal[
    "globe_zoom",
    "map_3d_tilt",
    "split_dual_view",
    "document_highlight",
    "archive_collage",
    "scale_compare",
    "financial_chart",
    "telemetry_blueprint",
    "motion_explainer",
]

# 場面切り替えトランジション種別（V6: 10種シネマティック・トランジション）
TransitionType = Literal[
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
]

# 字幕スタイル（通常マーカーフォーカス / クライマックス中央インパクト文字）
CaptionStyle = Literal[
    "lower_focus",
    "center_impact",
]

# ナレーションの語り口トーン
NarrationTone = Literal[
    "intriguing_hook",
    "analytical_fast",
    "dramatic_reveal",
    "wry_twist",
    "loop_wrap",
]

# チャンネル別に完全分離された11種のドキュメンタリーBGMムード
BgmMood = Literal[
    # Ch.1: GeoMystery
    "mystery_pulse",
    "tense_geopolitics",
    "cinematic_discovery",
    "quirky_investigative",
    "arctic_ambient",
    # Ch.2: Vault & Loophole
    "boardroom_tension",
    "corporate_pulse",
    "courtroom_dossier",
    # Ch.3: Edge of Failure
    "telemetry_pulse",
    "structural_warning",
    "deep_frontier",
]

# スタジオ級Foley/シネマティック効果音（V6: 18種）
SfxType = Literal[
    "none",
    "sub_boom",
    "map_whoosh",
    "shutter_click",
    "paper_flip",
    "sonar_ping",
    "chalk_draw",
    "data_tick",
    "alarm_pulse",
    "vinyl_stop",
    "marker_swipe",
    "bass_drop_hit",
    "sms_pop",
    "error_buzz",
    "flap_click",
    "redact_rip",
    "gavel_slam",
    "glitch_zap",
]

CompareType = Literal[
    "none",
    "unit_grid",
    "area_bars",
    "timeline_jump",
    "versus_cards",
    "big_stat",
]

ChartType = Literal[
    "none",
    "crash_line",
    "spike_line",
    "cost_breakdown",
]

BlueprintType = Literal[
    "none",
    "stress_gauge",
    "unit_mismatch",
    "countdown_failure",
    "survival_vitals",
]

# YouTube凝縮二段オチ版（約38-44秒）とTikTok拡張版（63秒超）を1回の生成で切り分けるビート階層
BeatTier = Literal[
    "shared",
    "tiktok_bonus",
    "tiktok_reserve",
]

BeatSection = Literal[
    "hook",
    "evidence",
    "backstory",
    "twist",
    "human_story",
    "loop_end",
]


class CriticIssue(BaseModel):
    """事実検証・リテンション編集からの修正指摘項目"""

    beat_id: int
    issue: str
    fix: str


class DebateFeedback(BaseModel):
    """Round 2 エージェントからの構造化フィードバック"""

    score: int
    must_fix: list[CriticIssue]


class MapAction(BaseModel):
    """3D地球儀・3D傾斜ドローン地図のカメラと描画指定"""

    target_lat: float
    target_lon: float
    zoom_scale: float
    camera_pitch: float
    camera_bearing: float
    highlight_countries: list[str]
    secondary_countries: list[str]
    arc_from_lat: float
    arc_from_lon: float
    arc_to_lat: float
    arc_to_lon: float
    show_arc: bool
    pin_label: str
    danger_zone_hatch: bool
    custom_region_label: str


class DocumentData(BaseModel):
    """古文書・条約・契約書・判決文・調査報告書の蛍光ペン引き演出用ペイロード"""

    doc_header: str
    doc_year: str
    quote_before: str
    highlighted_phrase: str
    quote_after: str
    stamp_label: str


class CompareData(BaseModel):
    """直感的な比較図解・データビジュアル用ペイロード"""

    compare_type: CompareType
    headline: str
    left_label: str
    left_value: str
    left_ratio: float
    right_label: str
    right_value: str
    right_ratio: float
    grid_count: int
    callout_note: str


class ChartData(BaseModel):
    """Ch.2主役: 株価・売上・巨額損失・コスト内訳のダイナミックチャート用ペイロード"""

    chart_type: ChartType
    headline: str
    unit_prefix: str
    start_label: str
    start_value: str
    peak_label: str
    peak_value: str
    end_label: str
    end_value: str
    points: list[float]
    callout_tag: str


class BlueprintData(BaseModel):
    """Ch.3主役: 設計図グリッド・限界値オーバーロードゲージ・単位誤差比較用ペイロード"""

    diagram_type: BlueprintType
    headline: str
    spec_label: str
    spec_value: str
    actual_label: str
    actual_value: str
    danger_pct: float
    status_badge: str
    footnote: str


class MotionExplainerData(BaseModel):
    """V7 棒人間＆物理小道具モーション解説ステージ (motion_explainer) 用ペイロード
    将来シーン・小道具・背景スタイルを無制限に拡張できるよう文字列ベースで設計する。
    """

    board_style: str  # "whiteboard" | "chalkboard" | "notebook" | "blueprint_pad"
    headline: str
    left_label: str
    left_role: str  # "civilian" | "suit" | "judge" | "engineer" | "pilot" | "soldier"
    right_label: str
    right_role: str
    prop_name: str  # "jet" | "rocket" | "check" | "money" | "contract" | "gavel" | "bolt" | "bridge" | "flag" | "building" | "plane" | "submarine" | "lightbulb" | "megaphone" | "gear" | "domino"
    action_caption: str
    outcome_badge: str


class GeoBeat(BaseModel):
    """ショート動画の1ビート（約2.4〜3.0秒の高速カット単位）"""

    beat_id: int
    tier: BeatTier
    section: BeatSection
    visual_mode: VisualMode
    visual_variant: str
    visual_subtext: str
    transition: TransitionType
    caption_style: CaptionStyle
    bgm_drop: bool
    line: str
    narration_tone: NarrationTone
    top_banner: str
    highlight_words: list[str]
    pause_after_ms: int
    sfx: SfxType
    map_action: MapAction
    archive_media_id: str
    archive_caption: str
    document: DocumentData
    compare: CompareData
    chart: ChartData
    blueprint: BlueprintData
    motion: MotionExplainerData
    fact_source_note: str


class GeoEpisodeScript(BaseModel):
    """1話分のマルチチャンネル共通台本・演出・エンゲージメントマスターデータ"""

    episode_id: str
    title: str
    hook_badge: str
    region_label: str
    visual_theme: VisualTheme
    bgm_mood: BgmMood
    hook_candidates: list[str]
    loop_bridge_check: str
    used_angles: list[str]
    comment_prompt_badge: str
    engagement_comment: str
    beats: list[GeoBeat]
    youtube_description: str
    x_post_caption: str
