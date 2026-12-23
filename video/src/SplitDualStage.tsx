/**
 * V6 2画面・マルチレイアウトステージ (split_dual_view) — 表現6倍化（全6バリアント）
 * 1. split_top_bottom_map  : 上＝実写写真／下＝ライブ3D傾斜マップ
 * 2. split_left_right_photo: 左右50:50で2枚の異なる実写写真を同時対比＋中央縦スラッシュ
 * 3. split_diagonal_clash  : 斜め45度対角スラッシュで2枚の写真が激突する MagnatesMedia 流分割
 * 4. split_photo_plus_stat : 上55%＝フル幅実写写真／下45%＝巨大数値＆要点カード（Ch.2/3最強）
 * 5. pip_inset_focus       : 全面3Dマップ（または写真）＋右上ガラス小窓（PiP）＆引き出し線
 * 6. triple_triptych_panels: 縦長画面を3段シネマ・コマ割りパネルに3分割して順番点灯
 */

import React from "react";
import { Img, interpolate, spring, staticFile } from "remotion";
import { GeoMapStage } from "./GeoMapStage";
import { GeoTheme } from "./themes";
import { GeoBeat, MediaAsset, TopicGeoMeta } from "./types";
import { DRAW_EASE, SNAP_EASE, StageBackdrop } from "./VisualFX";

function extractKeyStat(text: string): string {
    const m = text.match(/[$£€]\s?[\d,.]+[MBKmbk]?|\b\d[\d,.]*\s?(?:million|billion|thousand|days|years|miles|km|ft|m|%)\b/i);
    return m ? m[0].toUpperCase() : "";
}

export const SplitDualStage: React.FC<{
    beat: GeoBeat;
    prevBeat: GeoBeat | null;
    mediaManifest: MediaAsset[];
    geoMeta: TopicGeoMeta;
    splitBadgeLabel?: string;
    theme: GeoTheme;
    frame: number;
    beatLocalFrame: number;
    beatDurationFrames: number;
    fps: number;
}> = ({
    beat,
    prevBeat,
    mediaManifest,
    geoMeta,
    splitBadgeLabel = "GEO-SYNC SPLIT",
    theme,
    frame,
    beatLocalFrame,
    beatDurationFrames,
    fps,
}) => {
    const asset1 = mediaManifest.find((m) => m.media_id === beat.archive_media_id) || mediaManifest[0] || null;
    const others = mediaManifest.filter((m) => m.media_id !== asset1?.media_id);
    const asset2 = others.length > 0 ? others[beat.beat_id % others.length] : asset1;
    const asset3 = others.length > 1 ? others[(beat.beat_id + 1) % others.length] : asset2;

    const variant = (beat.visual_variant || "split_top_bottom_map").toLowerCase();
    const captionRaw = (beat.archive_caption || asset1?.suggested_caption || geoMeta.category || "FIELD VIEW").toUpperCase();
    const subtext = (beat.visual_subtext || splitBadgeLabel).toUpperCase();

    const progress = interpolate(beatLocalFrame, [0, Math.max(1, beatDurationFrames)], [0, 1], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
    });
    const wipe = interpolate(beatLocalFrame, [0, 14], [0, 1], { easing: SNAP_EASE, extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    const enter = spring({ frame: beatLocalFrame, fps, config: { damping: 14, stiffness: 155 } });

    const renderImg = (a: MediaAsset | null, style?: React.CSSProperties) =>
        a ? (
            <Img src={staticFile(`media/${a.filename}`)} style={{ width: "100%", height: "100%", objectFit: "cover", ...style }} />
        ) : (
            <div style={{ width: "100%", height: "100%", background: theme.bgSecondary }} />
        );

    // === 2. 左右50:50 2枚実写対比 (split_left_right_photo) ===
    if (variant === "split_left_right_photo") {
        return (
            <div style={{ position: "absolute", inset: 0, background: theme.bg, overflow: "hidden" }}>
                {/* 左半分 */}
                <div
                    style={{
                        position: "absolute",
                        top: 0,
                        bottom: 0,
                        left: 0,
                        width: 540,
                        overflow: "hidden",
                        transform: `translateX(${interpolate(wipe, [0, 1], [-180, 0])}px)`,
                        opacity: wipe,
                    }}
                >
                    {renderImg(asset1, { transform: `scale(${interpolate(progress, [0, 1], [1.04, 1.18])})` })}
                    <div style={{ position: "absolute", inset: 0, background: "linear-gradient(180deg, rgba(2,6,23,0.55) 0%, transparent 35%, rgba(2,6,23,0.85) 100%)" }} />
                </div>
                {/* 右半分 */}
                <div
                    style={{
                        position: "absolute",
                        top: 0,
                        bottom: 0,
                        right: 0,
                        width: 540,
                        overflow: "hidden",
                        transform: `translateX(${interpolate(wipe, [0, 1], [180, 0])}px)`,
                        opacity: wipe,
                    }}
                >
                    {renderImg(asset2, {
                        transform: `scale(${interpolate(progress, [0, 1], [1.14, 1.03])})`,
                        filter: asset2?.media_id === asset1?.media_id ? "contrast(1.2) saturate(0.4)" : undefined,
                    })}
                    <div style={{ position: "absolute", inset: 0, background: "linear-gradient(180deg, rgba(2,6,23,0.55) 0%, transparent 35%, rgba(2,6,23,0.85) 100%)" }} />
                </div>
                {/* 中央縦発光ディバイダー＋バッジ */}
                <div style={{ position: "absolute", top: 0, bottom: 0, left: 536, width: 8, background: theme.accent, boxShadow: `0 0 28px ${theme.accent}`, zIndex: 6 }} />
                <div
                    style={{
                        position: "absolute",
                        top: 760,
                        left: 540,
                        transform: `translate(-50%, -50%) scale(${enter})`,
                        background: theme.primaryHighlight,
                        color: "#FFFFFF",
                        border: "5px solid #FFFFFF",
                        width: 96,
                        height: 96,
                        borderRadius: 999,
                        display: "flex",
                        justifyContent: "center",
                        alignItems: "center",
                        fontFamily: '"Anton", sans-serif',
                        fontSize: 40,
                        zIndex: 8,
                        boxShadow: "0 14px 34px rgba(0,0,0,0.7)",
                    }}
                >
                    VS
                </div>
                <div style={{ position: "absolute", top: 1180, left: 36, background: "rgba(2,6,23,0.88)", borderLeft: `6px solid ${theme.secondaryHighlight}`, padding: "8px 18px", color: "#FFFFFF", fontSize: 22, fontWeight: 900, zIndex: 8 }}>
                    {captionRaw}
                </div>
                <div style={{ position: "absolute", top: 1180, right: 36, background: "rgba(2,6,23,0.88)", borderRight: `6px solid ${theme.primaryHighlight}`, padding: "8px 18px", color: "#FFFFFF", fontSize: 22, fontWeight: 900, zIndex: 8 }}>
                    {(asset2?.suggested_caption || subtext).toUpperCase().slice(0, 20)}
                </div>
            </div>
        );
    }

    // === 3. 斜め45度対角スラッシュ衝突 (split_diagonal_clash) ===
    if (variant === "split_diagonal_clash") {
        const slideP = interpolate(beatLocalFrame, [0, 14], [1, 0], { easing: SNAP_EASE, extrapolateLeft: "clamp", extrapolateRight: "clamp" });
        return (
            <div style={{ position: "absolute", inset: 0, background: "#020617", overflow: "hidden" }}>
                {/* 上斜めパネル */}
                <div
                    style={{
                        position: "absolute",
                        inset: 0,
                        clipPath: "polygon(0 0, 100% 0, 100% 41%, 0 60%)",
                        transform: `translate(${-slideP * 140}px, ${-slideP * 90}px)`,
                    }}
                >
                    {renderImg(asset1, { transform: `scale(${interpolate(progress, [0, 1], [1.04, 1.18])})` })}
                    <div style={{ position: "absolute", inset: 0, background: "linear-gradient(180deg, rgba(2,6,23,0.58) 0%, transparent 45%)" }} />
                </div>
                {/* 下斜めパネル */}
                <div
                    style={{
                        position: "absolute",
                        inset: 0,
                        clipPath: "polygon(0 60%, 100% 41%, 100% 100%, 0 100%)",
                        transform: `translate(${slideP * 140}px, ${slideP * 90}px)`,
                    }}
                >
                    {renderImg(asset2, {
                        transform: `scale(${interpolate(progress, [0, 1], [1.14, 1.02])})`,
                        filter: asset2?.media_id === asset1?.media_id ? "hue-rotate(15deg) contrast(1.2)" : undefined,
                    })}
                    <div style={{ position: "absolute", inset: 0, background: "linear-gradient(0deg, rgba(2,6,23,0.86) 0%, transparent 45%)" }} />
                </div>
                {/* 対角ネオンスラッシュ線 */}
                <svg width={1080} height={1920} style={{ position: "absolute", inset: 0, zIndex: 7, pointerEvents: "none" }}>
                    <line
                        x1={-20}
                        y1={1156}
                        x2={1100}
                        y2={784}
                        stroke={theme.accent}
                        strokeWidth={14}
                    />
                </svg>
                <div
                    style={{
                        position: "absolute",
                        top: 930,
                        left: "50%",
                        transform: `translate(-50%, -50%) rotate(-19deg) scale(${enter})`,
                        background: theme.accent,
                        color: theme.accentText,
                        fontFamily: '"Anton", sans-serif',
                        fontSize: 34,
                        letterSpacing: 2.5,
                        padding: "10px 30px",
                        borderRadius: 8,
                        zIndex: 9,
                        boxShadow: "0 16px 36px rgba(0,0,0,0.75)",
                    }}
                >
                    {captionRaw}
                </div>
            </div>
        );
    }

    // === 4. 上写真＋下巨大数値ダッシュボード (split_photo_plus_stat) ===
    if (variant === "split_photo_plus_stat") {
        const keyStat = extractKeyStat(beat.line) || beat.highlight_words[0]?.toUpperCase() || captionRaw;
        const topTag = subtext && subtext !== captionRaw ? subtext : splitBadgeLabel.toUpperCase();
        const statPop = spring({ frame: Math.max(0, beatLocalFrame - 6), fps, config: { damping: 13, stiffness: 165 } });
        return (
            <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="dots" />
                {/* 上段フル幅実写 */}
                <div
                    style={{
                        position: "absolute",
                        top: 0,
                        left: 0,
                        right: 0,
                        height: 860,
                        overflow: "hidden",
                        transform: `translateY(${interpolate(wipe, [0, 1], [-140, 0])}px)`,
                        opacity: wipe,
                    }}
                >
                    {renderImg(asset1, { transform: `scale(${interpolate(progress, [0, 1], [1.03, 1.15])})` })}
                    <div style={{ position: "absolute", inset: 0, background: "linear-gradient(180deg, rgba(2,6,23,0.62) 0%, transparent 35%, rgba(2,6,23,0.72) 100%)" }} />
                </div>
                {/* 発光ライン */}
                <div style={{ position: "absolute", top: 856, left: 0, right: 0, height: 8, background: theme.accent, zIndex: 6 }} />
                {/* 下段：巨大数値＆要点カード（字幕より上に綺麗収める） */}
                <div
                    style={{
                        position: "absolute",
                        top: 905,
                        left: 64,
                        right: 64,
                        background: theme.cardBg,
                        border: `4px solid ${theme.primaryHighlight}`,
                        borderRadius: 24,
                        padding: "32px 38px",
                        boxShadow: "0 28px 65px rgba(0,0,0,0.65)",
                        transform: `translateY(${interpolate(statPop, [0, 1], [60, 0])}px) scale(${interpolate(statPop, [0, 1], [0.92, 1])})`,
                        opacity: statPop,
                        zIndex: 7,
                    }}
                >
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
                        <span style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 22, fontWeight: 900, color: theme.accent, letterSpacing: 2 }}>
                            {topTag}
                        </span>
                        <span style={{ background: theme.primaryHighlight, color: "#FFFFFF", fontSize: 18, fontWeight: 900, padding: "5px 14px", borderRadius: 999 }}>
                            KEY FIGURE
                        </span>
                    </div>
                    <div style={{ fontFamily: '"Anton", sans-serif', fontSize: 96, lineHeight: 1.0, color: "#FFFFFF", letterSpacing: 1.5 }}>
                        {keyStat}
                    </div>
                    <div style={{ fontSize: 28, fontWeight: 800, color: theme.textMuted, marginTop: 10 }}>
                        {captionRaw}
                    </div>
                </div>
            </div>
        );
    }

    // === 5. 全面マップ＋右上ガラス小窓 PiP (pip_inset_focus) ===
    if (variant === "pip_inset_focus") {
        const pipPop = spring({ frame: Math.max(0, beatLocalFrame - 5), fps, config: { damping: 14, stiffness: 165 } });
        const lineP = interpolate(beatLocalFrame, [8, 22], [0, 1], { easing: DRAW_EASE, extrapolateLeft: "clamp", extrapolateRight: "clamp" });
        return (
            <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
                <GeoMapStage
                    beat={beat}
                    prevBeat={prevBeat}
                    geoMeta={geoMeta}
                    theme={theme}
                    frame={frame}
                    beatLocalFrame={beatLocalFrame}
                    beatDurationFrames={beatDurationFrames}
                    fps={fps}
                />
                {/* 引き出し線 */}
                <svg width={1080} height={1920} style={{ position: "absolute", inset: 0, zIndex: 7, pointerEvents: "none" }}>
                    <path
                        d="M 540,835 L 640,680 L 720,680"
                        fill="none"
                        stroke={theme.accent}
                        strokeWidth={5}
                        strokeDasharray={320}
                        strokeDashoffset={(1 - lineP) * 320}
                    />
                    <circle cx={540} cy={835} r={14} fill={theme.accent} opacity={lineP} />
                </svg>
                {/* 右上ピクチャ・イン・ピクチャ小窓 */}
                <div
                    style={{
                        position: "absolute",
                        top: 315,
                        right: 54,
                        width: 470,
                        background: "rgba(15, 23, 42, 0.92)",
                        border: `4px solid ${theme.accent}`,
                        borderRadius: 22,
                        padding: 14,
                        boxShadow: "0 28px 70px rgba(0,0,0,0.8)",
                        transform: `scale(${pipPop})`,
                        transformOrigin: "bottom left",
                        opacity: pipPop,
                        zIndex: 8,
                    }}
                >
                    <div style={{ width: "100%", height: 340, borderRadius: 14, overflow: "hidden", position: "relative" }}>
                        {renderImg(asset1, { transform: `scale(${interpolate(progress, [0, 1], [1.02, 1.15])})` })}
                    </div>
                    <div style={{ marginTop: 12, display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0 6px" }}>
                        <span style={{ color: "#F8FAFC", fontFamily: '"JetBrains Mono", monospace', fontSize: 20, fontWeight: 900 }}>
                            {captionRaw}
                        </span>
                        <span style={{ color: theme.accent, fontSize: 16, fontWeight: 900 }}>LIVE SITE</span>
                    </div>
                </div>
            </div>
        );
    }

    // === 6. 3段シネマ・コマ割りパネル (triple_triptych_panels) ===
    if (variant === "triple_triptych_panels") {
        const panels = [
            { asset: asset1, tag: `01 // ${captionRaw}`, delay: 0, dir: -1 },
            { asset: asset2, tag: `02 // ${(asset2?.suggested_caption || subtext).toUpperCase().slice(0, 24)}`, delay: 6, dir: 1 },
            { asset: asset3, tag: `03 // ${(asset3?.suggested_caption || geoMeta.category).toUpperCase().slice(0, 24)}`, delay: 12, dir: -1 },
        ];
        return (
            <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="solid_noir" />
                <div
                    style={{
                        position: "absolute",
                        top: 280,
                        left: 52,
                        right: 52,
                        display: "flex",
                        flexDirection: "column",
                        gap: 22,
                    }}
                >
                    {panels.map((p, idx) => {
                        const sp = spring({ frame: Math.max(0, beatLocalFrame - p.delay), fps, config: { damping: 14, stiffness: 170 } });
                        return (
                            <div
                                key={idx}
                                style={{
                                    width: "100%",
                                    height: 318,
                                    borderRadius: 18,
                                    overflow: "hidden",
                                    border: `4px solid ${idx === 1 ? theme.accent : theme.cardBorder}`,
                                    boxShadow: "0 20px 50px rgba(0,0,0,0.7)",
                                    position: "relative",
                                    transform: `translateX(${interpolate(sp, [0, 1], [p.dir * 220, 0])}px)`,
                                    opacity: sp,
                                }}
                            >
                                {renderImg(p.asset, {
                                    transform: `scale(${interpolate(progress, [0, 1], [1.02, 1.13])})`,
                                    filter: idx === 1 ? "contrast(1.1)" : "brightness(0.88)",
                                })}
                                <div style={{ position: "absolute", inset: 0, background: "linear-gradient(90deg, rgba(2,6,23,0.75) 0%, transparent 55%)" }} />
                                <div
                                    style={{
                                        position: "absolute",
                                        bottom: 16,
                                        left: 20,
                                        background: idx === 1 ? theme.accent : "rgba(2,6,23,0.85)",
                                        color: idx === 1 ? theme.accentText : "#F8FAFC",
                                        fontFamily: '"JetBrains Mono", monospace',
                                        fontSize: 21,
                                        fontWeight: 900,
                                        padding: "6px 16px",
                                        borderRadius: 6,
                                    }}
                                >
                                    {p.tag}
                                </div>
                            </div>
                        );
                    })}
                </div>
            </div>
        );
    }

    // === 1. 上＝実写写真／下＝3D傾斜マップ (split_top_bottom_map — 既存改良版) ===
    const typedCount = Math.min(captionRaw.length, Math.max(1, Math.floor(beatLocalFrame * 1.6)));
    return (
        <div style={{ position: "absolute", inset: 0, backgroundColor: theme.bg, overflow: "hidden" }}>
            <div
                style={{
                    position: "absolute",
                    top: 0,
                    left: 0,
                    right: 0,
                    height: 910,
                    overflow: "hidden",
                    transform: `translateY(${interpolate(wipe, [0, 1], [-180, 0])}px)`,
                    opacity: wipe,
                }}
            >
                {renderImg(asset1, {
                    transform: `scale(${interpolate(progress, [0, 1], [1.02, 1.15])}) translateX(${interpolate(progress, [0, 1], [-14, 14])}px)`,
                })}
                <div style={{ position: "absolute", inset: 0, background: "linear-gradient(180deg, rgba(2,6,23,0.62) 0%, rgba(2,6,23,0) 35%, rgba(2,6,23,0.5) 100%)" }} />
                <div style={{ position: "absolute", bottom: 24, left: 44, display: "flex", alignItems: "center", gap: 14 }}>
                    <div style={{ background: "rgba(7,13,25,0.86)", borderLeft: `6px solid ${theme.accent}`, padding: "8px 18px", borderRadius: 6, color: "#F8FAFC", fontSize: 22, fontWeight: 900, letterSpacing: 1.2 }}>
                        {captionRaw.slice(0, typedCount)}
                    </div>
                </div>
            </div>
            <div
                style={{
                    position: "absolute",
                    top: 910,
                    left: 0,
                    right: 0,
                    height: 1010,
                    overflow: "hidden",
                    transform: `translateY(${interpolate(wipe, [0, 1], [180, 0])}px)`,
                    opacity: wipe,
                }}
            >
                <GeoMapStage
                    beat={beat}
                    prevBeat={prevBeat}
                    geoMeta={geoMeta}
                    theme={theme}
                    frame={frame}
                    beatLocalFrame={beatLocalFrame}
                    beatDurationFrames={beatDurationFrames}
                    fps={fps}
                    compactMode={true}
                />
            </div>
            <div style={{ position: "absolute", top: 906, left: 0, right: 0, height: 8, background: theme.accent, boxShadow: "0 0 24px rgba(0,0,0,0.85)", zIndex: 6 }} />
            <div style={{ position: "absolute", top: 888, right: 54, background: theme.accent, color: theme.accentText, fontSize: 16, fontWeight: 900, letterSpacing: 1.8, padding: "6px 18px", borderRadius: 999, zIndex: 7 }}>
                {splitBadgeLabel}
            </div>
        </div>
    );
};
