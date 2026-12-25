"""マルチチャンネル運用レジストリ（Ch.1 既存GeoMystery ＋ Ch.2 企業・法務ループホール ＋ Ch.3 極限科学・設計ミス事故）

設計方針:
1. デフォルトチャンネル (`geo_mystery`) は従来のルート直下ファイル構成と環境変数名を 100% 後方互換で維持する。
2. 新規チャンネルは `channels/<channel_id>/` 配下にトピック・記憶・プロンプト・出力・暗号化トークンを完全分離する。
3. YouTube のクロスチャンネル AI 検知（Cluster Fingerprinting）を回避するため、
   TTS声質・話速・BGMプール・カラーテーマ・タイポグラフィ・主役映像ステージ・投稿時間帯をチャンネルごとに独立させる。
4. OAuth リフレッシュトークン等のアカウント固有認証情報は絶対に別チャンネルへフォールバックさせず、誤爆投稿を防止する。
"""

from dataclasses import dataclass, field
import os
from pathlib import Path

ROOT = Path(__file__).parent
DEFAULT_CHANNEL_ID = "geo_mystery"


@dataclass(frozen=True)
class ChannelConfig:
    """1チャンネル分の完全独立プロファイル"""

    channel_id: str
    display_name: str
    brand_name: str
    series_prefix: str
    niche_label: str
    env_suffix: str
    is_legacy_root: bool

    # ナレーション・音響の指紋分離
    default_voice: str
    default_tempo: float
    narrator_persona: str
    tone_styles: dict[str, str]
    allowed_bgms: tuple[str, ...]
    default_bgm: str

    # 映像・タイポグラフィの指紋分離
    font_profile: str  # "geo" | "finance" | "science"
    allowed_themes: tuple[str, ...]
    default_theme: str
    allowed_visual_modes: tuple[str, ...]
    preferred_opener_modes: tuple[str, ...]
    split_badge_label: str
    default_doc_header: str
    default_stamp_label: str

    # YouTube / TikTok / X メタデータ＆米国ゴールデンタイム分散
    youtube_category_id: str
    weekday_publish_et: str
    weekend_publish_et: str
    jitter_seed_offset: int
    default_youtube_tags: tuple[str, ...]
    default_youtube_hashtags: str
    default_tiktok_hashtags: str
    drive_folder_name: str

    # トピック補充カテゴリ
    topic_categories: tuple[str, ...] = field(default_factory=tuple)

    @property
    def base_dir(self) -> Path:
        return ROOT if self.is_legacy_root else (ROOT / "channels" / self.channel_id)

    @property
    def topics_path(self) -> Path:
        return self.base_dir / "topics.json"

    @property
    def memory_path(self) -> Path:
        return self.base_dir / "series_memory.json"

    @property
    def prompts_dir(self) -> Path:
        return self.base_dir / "prompts"

    @property
    def output_dir(self) -> Path:
        return self.base_dir / "output"

    @property
    def enc_tiktok_token_path(self) -> Path:
        return self.base_dir / "tiktok_token_state.enc"

    def ensure_dirs(self) -> None:
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        (self.output_dir / "audio").mkdir(parents=True, exist_ok=True)
        (self.output_dir / "audio_cache_v3").mkdir(parents=True, exist_ok=True)
        (self.output_dir / "media").mkdir(parents=True, exist_ok=True)

    def env_key(self, base_key: str) -> str:
        """チャンネル固有の環境変数名（例: GOOGLE_REFRESH_TOKEN_MONEY_LOOPHOLES）を返す"""
        return f"{base_key}{self.env_suffix}"

    def get_shared_env(self, base_key: str, default: str = "") -> str:
        """インフラ共通設定（GEMINI_API_KEY / GOOGLE_CLIENT_ID 等）をチャンネル固有優先→共通フォールバックで取得する"""
        if self.env_suffix:
            scoped = (os.environ.get(f"{base_key}{self.env_suffix}") or "").strip()
            if scoped:
                return scoped
        val = (os.environ.get(base_key) or "").strip()
        return val if val else default

    def get_isolated_env(self, base_key: str, default: str = "") -> str:
        """アカウント固有認証（GOOGLE_REFRESH_TOKEN / TIKTOK_REFRESH_TOKEN / UPLOAD_POST_USER 等）を厳密分離で取得する"""
        key = self.env_key(base_key)
        val = (os.environ.get(key) or "").strip()
        return val if val else default


CHANNELS: dict[str, ChannelConfig] = {
    "geo_mystery": ChannelConfig(
        channel_id="geo_mystery",
        display_name="GeoMystery",
        brand_name="Hidden Borders",
        series_prefix="WORLD GLITCH",
        niche_label="Geography & Border Mysteries",
        env_suffix="",
        is_legacy_root=True,
        default_voice="Orus",
        default_tempo=1.14,
        narrator_persona="fast-paced American geography & history documentary storyteller",
        tone_styles={
            "intriguing_hook": "captivating urgent curiosity, crisp engaging American documentary narrator, fast articulate pacing",
            "analytical_fast": "sharp investigative documentary storytelling, brisk informative cadence, clear emphasis",
            "dramatic_reveal": "weighty dramatic reveal, heightened tension yet crisp natural pacing",
            "wry_twist": "amused disbelief, witty ironic documentary emphasis, tight pacing",
            "loop_wrap": "flowing unresolved transition leading directly forward without dropping pitch at the end",
        },
        allowed_bgms=(
            "mystery_pulse",
            "tense_geopolitics",
            "cinematic_discovery",
            "quirky_investigative",
            "arctic_ambient",
        ),
        default_bgm="mystery_pulse",
        font_profile="geo",
        allowed_themes=(
            "tactical_dark",
            "vintage_parchment",
            "satellite_earth",
            "editorial_vox",
            "cold_alert",
        ),
        default_theme="tactical_dark",
        allowed_visual_modes=(
            "archive_collage",
            "motion_explainer",
            "split_dual_view",
            "map_3d_tilt",
            "globe_zoom",
            "document_highlight",
            "scale_compare",
        ),
        preferred_opener_modes=("archive_collage", "split_dual_view"),
        split_badge_label="GEO-SYNC SPLIT",
        default_doc_header="ARCHIVAL TREATY RECORD",
        default_stamp_label="VERIFIED RECORD",
        youtube_category_id="27",
        weekday_publish_et="17:15",
        weekend_publish_et="15:15",
        jitter_seed_offset=0,
        default_youtube_tags=("Shorts", "Geography", "History", "Maps", "Geopolitics", "Mystery", "Facts"),
        default_youtube_hashtags="#Shorts #Geography #History #MapMystery #Geopolitics #DidYouKnow",
        default_tiktok_hashtags="#geography #history #mapmystery #geopolitics #learntok #didyouknow #worldmap",
        drive_folder_name="GeoMystery_AutoUploads",
        topic_categories=(
            "border_anomaly",
            "time_anomaly",
            "isolated_settlement",
            "forbidden_place",
            "engineering_mystery",
            "phantom_geography",
        ),
    ),
    "money_loopholes": ChannelConfig(
        channel_id="money_loopholes",
        display_name="Vault & Loophole",
        brand_name="Vault & Loophole",
        series_prefix="MONEY LOOPHOLE",
        niche_label="Corporate Downfalls, Money Traps & Legal Loopholes",
        env_suffix="_MONEY_LOOPHOLES",
        is_legacy_root=False,
        default_voice="Charon",
        default_tempo=1.12,
        narrator_persona="razor-sharp investigative business and legal storyteller with dry wit",
        tone_styles={
            "intriguing_hook": "sharp low-pitched investigative journalist hook, intriguing disbelief, tight punchy delivery",
            "analytical_fast": "crisp financial and legal documentary breakdown, confident authoritative pacing",
            "dramatic_reveal": "stunned courtroom reveal, tense dramatic pause into crystal clear punchline",
            "wry_twist": "amused dry irony exposing corporate absurdity, conversational American narrator",
            "loop_wrap": "smooth forward-leaning cliffhanger bridge without dropping vocal pitch at the end",
        },
        allowed_bgms=(
            "boardroom_tension",
            "corporate_pulse",
            "courtroom_dossier",
        ),
        default_bgm="boardroom_tension",
        font_profile="finance",
        allowed_themes=(
            "wallstreet_noir",
            "legal_ivory",
            "ledger_slate",
            "vault_crimson",
        ),
        default_theme="wallstreet_noir",
        allowed_visual_modes=(
            "archive_collage",
            "motion_explainer",
            "financial_chart",
            "document_highlight",
            "scale_compare",
            "split_dual_view",
            "map_3d_tilt",
        ),
        preferred_opener_modes=("archive_collage", "financial_chart"),
        split_badge_label="CASE EVIDENCE",
        default_doc_header="COURT & CONTRACT FILING",
        default_stamp_label="LOOPHOLE CONFIRMED",
        youtube_category_id="27",
        weekday_publish_et="12:15",
        weekend_publish_et="11:30",
        jitter_seed_offset=17,
        default_youtube_tags=(
            "Shorts",
            "Business",
            "Finance",
            "CorporateFail",
            "LegalLoophole",
            "Money",
            "TrueStory",
        ),
        default_youtube_hashtags="#Shorts #Business #Finance #LegalLoophole #CorporateFail #MoneyHistory",
        default_tiktok_hashtags="#business #finance #loophole #corporatefail #money #truestory #learntok",
        drive_folder_name="VaultAndLoophole_AutoUploads",
        topic_categories=(
            "legal_loophole",
            "corporate_collapse",
            "pricing_trap",
            "promo_disaster",
            "financial_scandal",
            "contract_backfire",
        ),
    ),
    "extreme_science": ChannelConfig(
        channel_id="extreme_science",
        display_name="Edge of Failure",
        brand_name="Edge of Failure",
        series_prefix="FATAL DESIGN",
        niche_label="Engineering Disasters, Extreme Survival & Science Anomalies",
        env_suffix="_EXTREME_SCIENCE",
        is_legacy_root=False,
        default_voice="Kore",
        default_tempo=1.13,
        narrator_persona="urgent, crystal-clear American science and forensic engineering investigator",
        tone_styles={
            "intriguing_hook": "high-stakes scientific mystery hook, crisp energetic female documentary narrator, instant tension",
            "analytical_fast": "clear forensic engineering breakdown, vivid accessible storytelling, brisk pace",
            "dramatic_reveal": "urgent critical-failure climax, heightened intensity with precise articulation",
            "wry_twist": "astonished disbelief at human ingenuity or tiny oversight, compelling conversational tone",
            "loop_wrap": "seamless rising bridge clause flowing straight back into the opening line without dropping pitch",
        },
        allowed_bgms=(
            "telemetry_pulse",
            "structural_warning",
            "deep_frontier",
        ),
        default_bgm="telemetry_pulse",
        font_profile="science",
        allowed_themes=(
            "blueprint_cyan",
            "hazard_amber",
            "orbital_void",
            "lab_sterile",
        ),
        default_theme="blueprint_cyan",
        allowed_visual_modes=(
            "archive_collage",
            "motion_explainer",
            "telemetry_blueprint",
            "scale_compare",
            "document_highlight",
            "split_dual_view",
            "map_3d_tilt",
        ),
        preferred_opener_modes=("archive_collage", "telemetry_blueprint"),
        split_badge_label="INCIDENT TELEMETRY",
        default_doc_header="INCIDENT INVESTIGATION LOG",
        default_stamp_label="CRITICAL FAILURE",
        youtube_category_id="28",
        weekday_publish_et="19:35",
        weekend_publish_et="18:10",
        jitter_seed_offset=31,
        default_youtube_tags=(
            "Shorts",
            "Engineering",
            "Science",
            "Space",
            "Survival",
            "Disasters",
            "Physics",
        ),
        default_youtube_hashtags="#Shorts #Engineering #Science #Space #Survival #DidYouKnow",
        default_tiktok_hashtags="#engineering #science #space #survival #physics #learntok #truestory",
        drive_folder_name="EdgeOfFailure_AutoUploads",
        topic_categories=(
            "unit_conversion_disaster",
            "structural_crisis",
            "space_emergency",
            "extreme_survival",
            "experiment_anomaly",
            "software_catastrophe",
        ),
    ),
}


def list_channel_ids() -> list[str]:
    """登録済みの全チャンネルIDを順序通りに返す"""
    return list(CHANNELS.keys())


def resolve_channel_id(raw: str | None = None) -> str:
    """CLI引数または環境変数 `PIPELINE_CHANNEL` から正規チャンネルIDを解決する"""
    cid = (raw or os.environ.get("PIPELINE_CHANNEL") or DEFAULT_CHANNEL_ID).strip().lower()
    if cid not in CHANNELS:
        valid = ", ".join(CHANNELS.keys())
        raise ValueError(f"未知のチャンネルID `{cid}` です。指定可能: {valid}")
    return cid


def get_channel(raw: str | None = None) -> ChannelConfig:
    """チャンネル設定オブジェクトを取得し、必要ディレクトリを作成する"""
    cfg = CHANNELS[resolve_channel_id(raw)]
    cfg.ensure_dirs()
    return cfg
