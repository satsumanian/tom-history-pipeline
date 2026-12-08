"""地理・歴史ミステリー Shorts 用データスキーマ定義 (V3 シネマティック演出対応)

注意:
Gemini の構造化出力 (response_schema) で HTTP 400 エラーが発生するのを防ぐため、
Pydantic の Field(min_length=..., ge=..., le=...) 等の制約は一切付与しないこと。
長さ・数値範囲・構成ルールの検証はすべて linter.py 側で決定論的に実施する。
"""

from typing import Literal
from pydantic import BaseModel

# 5種のビジュアルテーマ（チャンネル一覧でのテンプレート量産判定回避用）
VisualTheme = Literal[
    "tactical_dark",
    "vintage_parchment",
    "satellite_earth",
    "editorial_vox",
    "cold_alert",
]

# 画面を多彩に変化させる6種の表現モード
VisualMode = Literal[
    "globe_zoom",
    "map_3d_tilt",
    "split_dual_view",
    "document_highlight",
    "archive_collage",
    "scale_compare",
]

# 場面切り替えトランジション種別
TransitionType = Literal[
    "whip_zoom",
    "whip_pan",
    "split_wipe",
    "impact_cut",
]

# 字幕スタイル（80% 通常マーカーフォーカス / 20% 画面中央インパクト文字）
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

# 5種のドキュメンタリーBGMムード
BgmMood = Literal[
    "mystery_pulse",
    "tense_geopolitics",
    "cinematic_discovery",
    "quirky_investigative",
    "arctic_ambient",
]

# スタジオ級Foley/シネマティック効果音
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
]

CompareType = Literal[
    "none",
    "unit_grid",
    "area_bars",
    "timeline_jump",
    "versus_cards",
    "big_stat",
]

# YouTube凝縮版（約42秒）とTikTok収益化版（62秒超）を1回の生成で切り分けるビート階層
# - shared: YouTube版・TikTok版の両方に含まれる本編コア（冒頭フック〜核心ペイオフ〜ループ終端）
# - tiktok_bonus: 核心ペイオフ直後に挿入されるTikTok専用の「さらにヤバい実話・余談チャプター」
# - tiktok_reserve: 発話が速く62秒にわずかに届かない場合のみ同じ1.14x高速テンポのまま自動追加される予備1カット
BeatTier = Literal[
    "shared",
    "tiktok_bonus",
    "tiktok_reserve",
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
    """古文書・条約・公式記録の蛍光ペン引き演出用ペイロード"""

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


class GeoBeat(BaseModel):
    """ショート動画の1ビート（約3.2〜4.2秒の高速カット単位）"""

    beat_id: int
    tier: BeatTier
    section: Literal["hook", "evidence", "backstory", "twist", "loop_end"]
    visual_mode: VisualMode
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
    fact_source_note: str


class GeoEpisodeScript(BaseModel):
    """1話分の地図ミステリー台本・演出マスターデータ"""

    episode_id: str
    title: str
    hook_badge: str
    region_label: str
    visual_theme: VisualTheme
    bgm_mood: BgmMood
    hook_candidates: list[str]
    loop_bridge_check: str
    used_angles: list[str]
    beats: list[GeoBeat]
    youtube_description: str
    x_post_caption: str
