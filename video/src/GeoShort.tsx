/**
 * V3 地理・歴史ミステリー Shorts メインコンポジション
 * - 6種の多彩なビジュアルステージ切替
 * - 4種のシネマティック・トランジション (whip_zoom / whip_pan / split_wipe / impact_cut)
 * - アナログフィルム粒子テクスチャ＆ハイブリッド字幕の統合
 */

import React from "react";
import { AbsoluteFill, Audio, Easing, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { ArchiveStage } from "./ArchiveStage";
import { CompareStage } from "./CompareStage";
import { DocumentStage } from "./DocumentStage";
import { GeoMapStage } from "./GeoMapStage";
import { CaptionFontLoader, KineticCaption, TopOverlayHeader } from "./MotionCaptions";
import { SplitDualStage } from "./SplitDualStage";
import { getTheme } from "./themes";
import { GeoTimelineData } from "./types";

export type GeoShortProps = {
    timeline: GeoTimelineData;
};

const TRANS_EASE = Easing.bezier(0.16, 1, 0.3, 1);

export const EMPTY_TIMELINE: GeoTimelineData = {
    episode_id: "preview",
    title: "Loading...",
    hook_badge: "GEOGRAPHY MYSTERY",
    region_label: "WORLD MAP",
    visual_theme: "tactical_dark",
    bgm_mood: "mystery_pulse",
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
    const theme = getTheme(timeline.visual_theme);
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

    // === 4種のシネマティック・トランジション計算 ===
    const inTrans = activeIndex === 0 ? "none" : beat.transition || "whip_zoom";
    const outTrans = nextBeat ? nextBeat.transition || "whip_zoom" : "none";

    let stageScale = 1;
    let stageTx = 0;
    let stageTy = 0;
    let stageBlur = 0;

    // 1. 次のビートへ突っ込む出口モーション（終盤5フレーム：inputRangeは昇順必須）
    if (framesToBeatEnd < 5 && outTrans !== "none") {
        const outP = interpolate(framesToBeatEnd, [0, 5], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
        if (outTrans === "whip_zoom") {
            stageScale = interpolate(outP, [0, 1], [1, 1.55]);
            stageBlur = interpolate(outP, [0, 1], [0, 8]);
        } else if (outTrans === "whip_pan") {
            stageTx = interpolate(outP, [0, 1], [0, -280]);
            stageBlur = interpolate(outP, [0, 1], [0, 7]);
        }
    }

    // 2. 新ビートへ飛び込む入口モーション（冒頭8フレーム）
    if (beatLocalFrame < 8 && inTrans !== "none") {
        const inP = interpolate(beatLocalFrame, [0, 8], [0, 1], {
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
        }
    }

    const cutFlash =
        activeIndex > 0 && beatLocalFrame < 5
            ? interpolate(beatLocalFrame, [0, 5], [inTrans === "impact_cut" ? 0.42 : 0.16, 0], { extrapolateRight: "clamp" })
            : 0;

    return (
        <AbsoluteFill style={{ backgroundColor: theme.bg, fontFamily: '"Montserrat", "DejaVu Sans", sans-serif', overflow: "hidden" }}>
            <CaptionFontLoader />
            <Audio src={staticFile("audio/mix_full.wav")} />

            {/* トランジション物理ラッパー */}
            <AbsoluteFill
                style={{
                    transform: `translate(${stageTx.toFixed(1)}px, ${stageTy.toFixed(1)}px) scale(${stageScale.toFixed(3)})`,
                    filter: stageBlur > 0.4 ? `blur(${stageBlur.toFixed(1)}px)` : undefined,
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
            </AbsoluteFill>

            {/* 映画的ビネット＆アナログフィルム粒子（ベタ塗りCG感を消す微細グレイン） */}
            <AbsoluteFill
                style={{
                    pointerEvents: "none",
                    background:
                        "linear-gradient(180deg, rgba(2,6,23,0.48) 0%, rgba(2,6,23,0) 22%, rgba(2,6,23,0) 62%, rgba(2,6,23,0.72) 100%)",
                }}
            />
            {/* 270x480の軽量バッファを4倍拡大して描画することで、メモリ消費を1/16に抑えつつ35mmフィルム粒子感を再現 */}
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

            {/* 0.0秒フック見出し＆地域ピル（center_impact 時は自動非表示にして画面衝突を防ぐ） */}
            <TopOverlayHeader
                hookBadge={timeline.hook_badge}
                regionLabel={timeline.region_label}
                topBanner={beat.top_banner}
                hideBanner={beat.caption_style === "center_impact"}
                theme={theme}
                frame={frame}
                beatLocalFrame={beatLocalFrame}
                fps={fps}
            />

            {/* ハイブリッド字幕（80% マーカー座布団フォーカス / 20% センター巨大インパクト） */}
            <KineticCaption
                beatId={beat.beat_id}
                captionStyle={beat.caption_style}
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
