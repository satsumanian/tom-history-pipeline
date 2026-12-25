/**
 * V5 マルチチャンネル共通型定義（output/timeline.json と完全同期）
 */

export type VisualMode =
    | "globe_zoom"
    | "map_3d_tilt"
    | "border_map"
    | "split_dual_view"
    | "document_highlight"
    | "archive_collage"
    | "scale_compare"
    | "financial_chart"
    | "telemetry_blueprint"
    | "motion_explainer";

export type TransitionType =
    | "whip_zoom"
    | "whip_pan"
    | "split_wipe"
    | "impact_cut"
    | "shutter_blink"
    | "glitch_rgb"
    | "paper_slide_tear"
    | "iris_circle_wipe"
    | "film_burn_flash"
    | "vertical_elevator";
export type CaptionStyle = "lower_focus" | "center_impact";
export type FontProfile = "geo" | "finance" | "science";

export interface CustomShape {
    name: string;
    style: "danger" | "highlight" | string;
    coords: [number, number][];
}

export interface CustomLine {
    label: string;
    color: string;
    dashed: boolean;
    coords: [number, number][];
}

export interface TopicGeoMeta {
    category: string;
    center_lat: number;
    center_lon: number;
    default_zoom: number;
    primary_countries: string[];
    custom_shapes: CustomShape[];
    custom_lines: CustomLine[];
}

export interface MediaAsset {
    media_id: string;
    filename: string;
    width: number;
    height: number;
    title: string;
    visual_description: string;
    suggested_caption: string;
    license: string;
    artist: string;
    source_url: string;
}

export interface MapAction {
    target_lat: number;
    target_lon: number;
    zoom_scale: number;
    camera_pitch?: number;
    camera_bearing?: number;
    highlight_countries: string[];
    secondary_countries: string[];
    arc_from_lat: number;
    arc_from_lon: number;
    arc_to_lat: number;
    arc_to_lon: number;
    show_arc: boolean;
    pin_label: string;
    danger_zone_hatch: boolean;
    custom_region_label: string;
}

export interface DocumentData {
    doc_header: string;
    doc_year: string;
    quote_before: string;
    highlighted_phrase: string;
    quote_after: string;
    stamp_label: string;
}

export interface CompareData {
    compare_type: "none" | "unit_grid" | "area_bars" | "timeline_jump" | "versus_cards" | "big_stat";
    headline: string;
    left_label: string;
    left_value: string;
    left_ratio: number;
    right_label: string;
    right_value: string;
    right_ratio: number;
    grid_count?: number;
    callout_note: string;
}

export interface ChartData {
    chart_type: "none" | "crash_line" | "spike_line" | "cost_breakdown";
    headline: string;
    unit_prefix: string;
    start_label: string;
    start_value: string;
    peak_label: string;
    peak_value: string;
    end_label: string;
    end_value: string;
    points: number[];
    callout_tag: string;
}

export interface BlueprintData {
    diagram_type: "none" | "stress_gauge" | "unit_mismatch" | "countdown_failure" | "survival_vitals";
    headline: string;
    spec_label: string;
    spec_value: string;
    actual_label: string;
    actual_value: string;
    danger_pct: number;
    status_badge: string;
    footnote: string;
}

export interface MotionExplainerData {
    board_style?: "whiteboard" | "chalkboard" | "notebook" | "blueprint_pad" | string;
    headline: string;
    left_label: string;
    left_role: string;
    right_label: string;
    right_role: string;
    prop_name: string;
    action_caption: string;
    outcome_badge: string;
}

export interface WordTiming {
    word: string;
    start_ms: number;
    end_ms: number;
}

export interface GeoBeat {
    beat_id: number;
    section: "hook" | "evidence" | "backstory" | "twist" | "human_story" | "loop_end";
    visual_mode: VisualMode;
    visual_variant?: string;
    visual_subtext?: string;
    transition?: TransitionType;
    caption_style?: CaptionStyle;
    bgm_drop?: boolean;
    line: string;
    display_line?: string;
    narration_tone: string;
    top_banner: string;
    highlight_words: string[];
    pause_after_ms: number;
    sfx: string;
    map_action: MapAction;
    archive_media_id: string;
    archive_caption: string;
    document?: DocumentData;
    compare: CompareData;
    chart?: ChartData;
    blueprint?: BlueprintData;
    motion?: MotionExplainerData;
    start_ms: number;
    end_ms: number;
    start_frame: number;
    end_frame: number;
    slot_end_frame: number;
    word_timings: WordTiming[];
}

export interface GeoTimelineData {
    channel_id?: string;
    channel_display_name?: string;
    series_badge?: string;
    font_profile?: FontProfile;
    split_badge_label?: string;
    episode_id: string;
    title: string;
    hook_badge: string;
    region_label: string;
    visual_theme: string;
    bgm_mood: string;
    comment_prompt_badge?: string;
    engagement_comment?: string;
    topic_geo_meta: TopicGeoMeta;
    media_manifest: MediaAsset[];
    fps: number;
    total_duration_ms: number;
    total_frames: number;
    beats: GeoBeat[];
}
