/**
 * V5 マルチチャンネル Shorts メインコンポジション
 * - 8種の多彩なビジュアルステージ切替 (既存6種 + Ch.2金融チャート + Ch.3設計図テレメトリ)
 * - チャンネル別フォントプロファイル・シリーズ図鑑番号・0秒ネタバレ防止ヘッダー
 * - ラスト4.5秒のループ非破壊二択コメント誘導オーバーレイ統合
 */

import React from "react";
import { AbsoluteFill, Audio, Easing, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { ArchiveStage } from "./ArchiveStage";
import { BlueprintStage } from "./BlueprintStage";
import { ChartStage } from "./ChartStage";
import { CompareStage } from "./CompareStage";
import { DocumentStage } from "./DocumentStage";
import { GeoMapStage } from "./GeoMapStage";
import { CaptionFontLoader, CommentPromptOverlay, KineticCaption, TopOverlayHeader } from "./MotionCaptions";
import { MotionExplainerStage } from "./motion/MotionExplainerStage";
import { SplitDualStage } from "./SplitDualStage";
import { getTheme } from "./themes";
import { GeoTimelineData } from "./types";

export type GeoShortProps = {
    timeline: GeoTimelineData;
};

const TRANS_EASE = Easing.bezier(0.16, 1, 0.3, 1);

export const EMPTY_TIMELINE: GeoTimelineData = {
    channel_id: "geo_mystery",
    channel_display_name: "GeoMystery",
    series_badge: "WORLD GLITCH #01",
    font_profile: "geo",
    split_badge_label: "GEO-SYNC SPLIT",
    episode_id: "preview",
    title: "Loading...",
    hook_badge: "FREE LAND NOBODY WANTS?",
    region_label: "WORLD MAP",
    visual_theme: "tactical_dark",
    bgm_mood: "mystery_pulse",
    comment_prompt_badge: "WOULD YOU CLAIM IT? VOTE",
    topic_geo_meta: {
        category: "border_anomaly",
        center_lat: 21.87,
        center_lon: 33.74,
        default_zoom: 5.5,
        primary_countries: ["Egypt", "Sudan"],
        custom_shapes: [],
        custom_lines: [],
    },
    media_manifest: [],
    fps: 30,
    total_duration_ms: 10000,
    total_frames: 300,
    beats: [],
};

export const GeoShort: React.FC<GeoShortProps> = ({ timeline }) => {
    const frame = useCurrentFrame();
    const { fps, durationInFrames } = useVideoConfig();
    const currentMs = (frame / fps) * 1000;
    const remainingMs = Math.max(0, (timeline.total_duration_ms || 0) - currentMs);
    const theme = getTheme(timeline.visual_theme);
    const fontProfile = timeline.font_profile || "geo";
    const beats = timeline.beats || [];

    let activeIndex = 0;
    for (let i = 0; i < beats.length; i++) {
        const start = i === 0 ? 0 : beats[i].start_ms;
        const nextStart = i + 1 < beats.length ? beats[i + 1].start_ms : timeline.total_duration_ms + 1000;
        if (currentMs >= start && currentMs < nextStart) {
            activeIndex = i;
            break;
        }
    }

    const beat = beats[activeIndex];
    if (!beat) {
        return (
            <AbsoluteFill style={{ backgroundColor: theme.bg, justifyContent: "center", alignItems: "center", color: theme.textPrimary }}>
                <h1>No beats found in timeline.json</h1>
            </AbsoluteFill>
        );
    }

    const prevBeat = activeIndex > 0 ? beats[activeIndex - 1] : null;
    const nextBeat = activeIndex + 1 < beats.length ? beats[activeIndex + 1] : null;
    const beatStartFrame = activeIndex === 0 ? 0 : beat.start_frame;
    const beatLocalFrame = Math.max(0, frame - beatStartFrame);
    const beatDurationFrames = Math.max(15, beat.slot_end_frame - beatStartFrame);
    const framesToBeatEnd = Math.max(0, beat.slot_end_frame - frame);
    const progressPct = Math.min(100, (frame / Math.max(1, durationInFrames)) * 100);

    // === V6 10種のシネマティック・トランジション計算 ===
    const inTrans = activeIndex === 0 ? "none" : beat.transition || "whip_zoom";
    const outTrans = nextBeat ? nextBeat.transition || "whip_zoom" : "none";

    let stageScale = 1;
    let stageTx = 0;
    let stageTy = 0;
    let stageRot = 0;
    let stageBlur = 0;
    let stageClipPath: string | undefined = undefined;
    let shutterCover = 0;
    let filmBurnOpacity = 0;
    let glitchIntensity = 0;

    if (framesToBeatEnd < 5 && outTrans !== "none") {
        const outP = interpolate(framesToBeatEnd, [0, 5], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
        if (outTrans === "whip_zoom") {
            stageScale = interpolate(outP, [0, 1], [1, 1.55]);
            stageBlur = interpolate(outP, [0, 1], [0, 8]);
        } else if (outTrans === "whip_pan") {
            stageTx = interpolate(outP, [0, 1], [0, -280]);
            stageBlur = interpolate(outP, [0, 1], [0, 7]);
        } else if (outTrans === "vertical_elevator") {
            stageTy = interpolate(outP, [0, 1], [0, -220]);
            stageBlur = interpolate(outP, [0, 1], [0, 5]);
        } else if (outTrans === "shutter_blink") {
            shutterCover = Math.max(shutterCover, interpolate(outP, [0, 1], [0, 50]));
        } else if (outTrans === "film_burn_flash") {
            filmBurnOpacity = Math.max(filmBurnOpacity, interpolate(outP, [0, 1], [0, 0.72]));
        }
    }

    if (beatLocalFrame < 9 && inTrans !== "none") {
        const inP = interpolate(beatLocalFrame, [0, 9], [0, 1], {
            easing: TRANS_EASE,
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
        });
        if (inTrans === "whip_zoom") {
            stageScale = interpolate(inP, [0, 1], [0.78, 1]);
            stageBlur = interpolate(inP, [0, 1], [6, 0]);
        } else if (inTrans === "whip_pan") {
            stageTx = interpolate(inP, [0, 1], [280, 0]);
            stageBlur = interpolate(inP, [0, 1], [6, 0]);
        } else if (inTrans === "impact_cut") {
            const decay = 1 - inP;
            stageTx = Math.sin(beatLocalFrame * 3.1) * 18 * decay;
            stageTy = Math.cos(beatLocalFrame * 2.7) * 14 * decay;
            stageScale = 1 + 0.04 * decay;
        } else if (inTrans === "paper_slide_tear") {
            stageTx = interpolate(inP, [0, 1], [340, 0]);
            stageRot = interpolate(inP, [0, 1], [5.5, 0]);
        } else if (inTrans === "vertical_elevator") {
            stageTy = interpolate(inP, [0, 1], [380, 0]);
            stageBlur = interpolate(inP, [0, 1], [5, 0]);
        } else if (inTrans === "iris_circle_wipe") {
            const rad = interpolate(inP, [0, 1], [12, 130]);
            stageClipPath = `circle(${rad.toFixed(1)}% at 50% 46%)`;
        } else if (inTrans === "shutter_blink") {
            shutterCover = Math.max(shutterCover, interpolate(inP, [0, 1], [52, 0]));
        } else if (inTrans === "film_burn_flash") {
            filmBurnOpacity = Math.max(filmBurnOpacity, interpolate(inP, [0, 1], [0.85, 0]));
            stageScale = interpolate(inP, [0, 1], [1.06, 1]);
        } else if (inTrans === "glitch_rgb") {
            glitchIntensity = 1 - inP;
            stageTx = Math.sin(beatLocalFrame * 9.5) * 22 * glitchIntensity;
        }
    }

    const cutFlash =
        activeIndex > 0 && beatLocalFrame < 5 && inTrans !== "film_burn_flash" && inTrans !== "shutter_blink"
            ? interpolate(beatLocalFrame, [0, 5], [inTrans === "impact_cut" ? 0.42 : 0.16, 0], { extrapolateRight: "clamp" })
            : 0;

    return (
        <AbsoluteFill style={{ backgroundColor: theme.bg, fontFamily: '"Montserrat", "Inter", "DejaVu Sans", sans-serif', overflow: "hidden" }}>
            <CaptionFontLoader />
            <Audio src={staticFile("audio/mix_full.wav")} />

            {/* トランジション物理ラッパー */}
            <AbsoluteFill
                style={{
                    transform: `translate(${stageTx.toFixed(1)}px, ${stageTy.toFixed(1)}px) rotate(${stageRot.toFixed(2)}deg) scale(${stageScale.toFixed(3)})`,
                    filter: stageBlur > 0.4 ? `blur(${stageBlur.toFixed(1)}px)` : undefined,
                    clipPath: stageClipPath,
                }}
            >
                {(beat.visual_mode === "globe_zoom" || beat.visual_mode === "map_3d_tilt" || beat.visual_mode === "border_map") && (
                    <GeoMapStage
                        beat={beat}
                        prevBeat={prevBeat}
                        geoMeta={timeline.topic_geo_meta}
                        theme={theme}
                        frame={frame}
                        beatLocalFrame={beatLocalFrame}
                        beatDurationFrames={beatDurationFrames}
                        fps={fps}
                    />
                )}

                {beat.visual_mode === "split_dual_view" && (
                    <SplitDualStage
                        beat={beat}
                        prevBeat={prevBeat}
                        mediaManifest={timeline.media_manifest || []}
                        geoMeta={timeline.topic_geo_meta}
                        splitBadgeLabel={timeline.split_badge_label}
                        theme={theme}
                        frame={frame}
                        beatLocalFrame={beatLocalFrame}
                        beatDurationFrames={beatDurationFrames}
                        fps={fps}
                    />
                )}

                {beat.visual_mode === "document_highlight" && (
                    <DocumentStage
                        beat={beat}
                        theme={theme}
                        beatLocalFrame={beatLocalFrame}
                        beatDurationFrames={beatDurationFrames}
                        fps={fps}
                    />
                )}

                {beat.visual_mode === "archive_collage" && (
                    <ArchiveStage
                        beat={beat}
                        mediaManifest={timeline.media_manifest || []}
                        geoMeta={timeline.topic_geo_meta}
                        theme={theme}
                        frame={frame}
                        beatLocalFrame={beatLocalFrame}
                        beatDurationFrames={beatDurationFrames}
                        fps={fps}
                    />
                )}

                {beat.visual_mode === "scale_compare" && (
                    <CompareStage beat={beat} theme={theme} beatLocalFrame={beatLocalFrame} fps={fps} />
                )}

                {beat.visual_mode === "financial_chart" && (
                    <ChartStage beat={beat} theme={theme} beatLocalFrame={beatLocalFrame} fps={fps} />
                )}

                {beat.visual_mode === "telemetry_blueprint" && (
                    <BlueprintStage beat={beat} theme={theme} beatLocalFrame={beatLocalFrame} fps={fps} />
                )}

                {beat.visual_mode === "motion_explainer" && (
                    <MotionExplainerStage
                        beat={beat}
                        theme={theme}
                        beatLocalFrame={beatLocalFrame}
                        beatDurationFrames={beatDurationFrames}
                        fps={fps}
                    />
                )}
            </AbsoluteFill>

            {/* 映画的ビネット＆アナログフィルム粒子 */}
            <AbsoluteFill
                style={{
                    pointerEvents: "none",
                    background:
                        "linear-gradient(180deg, rgba(2,6,23,0.48) 0%, rgba(2,6,23,0) 22%, rgba(2,6,23,0) 62%, rgba(2,6,23,0.72) 100%)",
                }}
            />
            <svg
                width={270}
                height={480}
                style={{
                    position: "absolute",
                    top: 0,
                    left: 0,
                    transformOrigin: "0 0",
                    transform: "scale(4)",
                    opacity: 0.042,
                    pointerEvents: "none",
                }}
            >
                <filter id="filmGrainV3">
                    <feTurbulence type="fractalNoise" baseFrequency="0.8" numOctaves="1" seed={frame % 8} />
                </filter>
                <rect width={270} height={480} filter="url(#filmGrainV3)" />
            </svg>

            {cutFlash > 0.01 && (
                <AbsoluteFill style={{ backgroundColor: "#020617", opacity: cutFlash, pointerEvents: "none" }} />
            )}

            {/* 新トランジション専用光学オーバーレイ：カメラシャッター幕 / フィルム光漏れ / RGBグリッチ */}
            {shutterCover > 0.5 && (
                <>
                    <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: `${shutterCover}%`, background: "#020617", zIndex: 18, pointerEvents: "none" }} />
                    <div style={{ position: "absolute", bottom: 0, left: 0, right: 0, height: `${shutterCover}%`, background: "#020617", zIndex: 18, pointerEvents: "none" }} />
                </>
            )}
            {filmBurnOpacity > 0.02 && (
                <AbsoluteFill
                    style={{
                        background:
                            "radial-gradient(circle at 25% 35%, rgba(251,146,60,0.86) 0%, rgba(234,88,12,0.52) 42%, rgba(254,240,138,0.22) 76%, transparent 100%)",
                        opacity: filmBurnOpacity,
                        zIndex: 18,
                        pointerEvents: "none",
                    }}
                />
            )}
            {glitchIntensity > 0.04 && (
                <AbsoluteFill style={{ zIndex: 18, pointerEvents: "none", opacity: glitchIntensity }}>
                    <div style={{ position: "absolute", top: "18%", left: 0, right: 0, height: 42, background: "rgba(239,68,68,0.42)", transform: `translateX(${Math.round(glitchIntensity * 45)}px)` }} />
                    <div style={{ position: "absolute", top: "48%", left: 0, right: 0, height: 64, background: "rgba(56,189,248,0.38)", transform: `translateX(${-Math.round(glitchIntensity * 55)}px)` }} />
                    <div style={{ position: "absolute", top: "74%", left: 0, right: 0, height: 28, background: "rgba(250,204,21,0.34)", transform: `translateX(${Math.round(glitchIntensity * 30)}px)` }} />
                </AbsoluteFill>
            )}

            {/* 0秒ネタバレ防止ヘッダー＆シリーズ図鑑ナンバリング */}
            <TopOverlayHeader
                hookBadge={timeline.hook_badge}
                regionLabel={timeline.region_label}
                seriesBadge={timeline.series_badge}
                topBanner={beat.top_banner}
                activeIndex={activeIndex}
                hideBanner={beat.caption_style === "center_impact"}
                fontProfile={fontProfile}
                theme={theme}
                frame={frame}
                beatLocalFrame={beatLocalFrame}
                fps={fps}
            />

            {/* 終盤4.5秒・音声ループ非破壊の二択コメント誘導オーバーレイ */}
            <CommentPromptOverlay
                promptText={timeline.comment_prompt_badge}
                remainingMs={remainingMs}
                hide={beat.caption_style === "center_impact"}
                theme={theme}
                fontProfile={fontProfile}
                fps={fps}
            />

            {/* ハイブリッド字幕 */}
            <KineticCaption
                beatId={beat.beat_id}
                captionStyle={beat.caption_style}
                fontProfile={fontProfile}
                wordTimings={beat.word_timings}
                fallbackLine={beat.display_line || beat.line}
                highlightWords={beat.highlight_words}
                theme={theme}
                currentMs={currentMs}
                fps={fps}
            />

            {/* 最上部プログレスバー */}
            <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: 6, background: "rgba(15,23,42,0.35)", zIndex: 20 }}>
                <div style={{ width: `${progressPct}%`, height: "100%", background: theme.accent }} />
            </div>
        </AbsoluteFill>
    );
};
