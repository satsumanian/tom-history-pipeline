/**
 * V3 実在写真・捜査ボード風コラージュステージ (archive_collage)
 * - キャプションのタイプライター印字アニメーション
 * - ビート中盤 (+46%) で手描き風の二重赤丸フォーカスと2枚目小窓が shutter_click 音と同期して出現
 */

import React from "react";
import { Easing, Img, interpolate, spring, staticFile } from "remotion";
import { GeoTheme } from "./themes";
import { GeoBeat, MediaAsset, TopicGeoMeta } from "./types";

const DRAW_EASE = Easing.bezier(0.22, 1, 0.36, 1);

export const ArchiveStage: React.FC<{
    beat: GeoBeat;
    mediaManifest: MediaAsset[];
    geoMeta: TopicGeoMeta;
    theme: GeoTheme;
    frame: number;
    beatLocalFrame: number;
    beatDurationFrames: number;
    fps: number;
}> = ({ beat, mediaManifest, geoMeta, theme, beatLocalFrame, beatDurationFrames, fps }) => {
    const primaryAsset =
        mediaManifest.find((m) => m.media_id === beat.archive_media_id) ||
        mediaManifest[0] ||
        null;

    const otherAssets = mediaManifest.filter((m) => m.media_id !== primaryAsset?.media_id);
    const secondaryAsset =
        otherAssets.length > 0
            ? otherAssets[beat.beat_id % otherAssets.length]
            : null;

    const progress = interpolate(beatLocalFrame, [0, Math.max(1, beatDurationFrames)], [0, 1], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
    });

    const enterSpring = spring({
        frame: beatLocalFrame,
        fps,
        config: { damping: 15, stiffness: 145 },
    });

    const midTriggerFrame = Math.round(beatDurationFrames * 0.46);
    const secondHalfFrames = Math.max(0, beatLocalFrame - midTriggerFrame);
    const secondaryPop = spring({
        frame: secondHalfFrames,
        fps,
        config: { damping: 14, stiffness: 175 },
    });

    // 手描き赤丸のストローク描画進捗
    const circleDraw = interpolate(secondHalfFrames, [0, 14], [0, 1], {
        easing: DRAW_EASE,
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
    });

    const imgZoom = interpolate(progress, [0, 1], [1.0, 1.15]);
    const imgPanX = interpolate(progress, [0, 1], [-14, 16]);
    const tiltDeg = interpolate(enterSpring, [0, 1], [-4.5, -1.3]);
    const slideY = interpolate(enterSpring, [0, 1], [70, 0]);

    const captionFull = (beat.archive_caption || primaryAsset?.suggested_caption || geoMeta.category || "ARCHIVE EVIDENCE").toUpperCase();
    const typedChars = Math.min(captionFull.length, Math.max(1, Math.floor((beatLocalFrame - 3) * 1.7)));
    const typedCaption = captionFull.slice(0, typedChars);
    const showCursor = typedChars < captionFull.length || beatLocalFrame % 16 < 8;

    const creditText = primaryAsset
        ? `SOURCE: WIKIMEDIA COMMONS (${primaryAsset.license})`
        : "HISTORICAL ARCHIVE";

    const isCenterImpact = beat.caption_style === "center_impact";

    return (
        <div
            style={{
                position: "absolute",
                inset: 0,
                background: `radial-gradient(circle at 50% 40%, ${theme.bgSecondary} 0%, ${theme.bg} 100%)`,
                overflow: "hidden",
            }}
        >
            <svg width={1080} height={1920} style={{ position: "absolute", inset: 0, opacity: theme.gridOpacity }}>
                {Array.from({ length: 18 }).map((_, i) => (
                    <line key={`av-${i}`} x1={i * 64} y1={0} x2={i * 64} y2={1920} stroke={theme.landStroke} strokeWidth={1.5} />
                ))}
                {Array.from({ length: 30 }).map((_, i) => (
                    <line key={`ah-${i}`} x1={0} y1={i * 64} x2={1080} y2={i * 64} stroke={theme.landStroke} strokeWidth={1.5} />
                ))}
            </svg>

            {/* メインのポラロイドアーカイブカード */}
            <div
                style={{
                    position: "absolute",
                    top: 220,
                    left: 64,
                    right: 64,
                    transform: `translateY(${slideY}px) rotate(${tiltDeg}deg) scale(${interpolate(enterSpring, [0, 1], [0.9, 1])})`,
                    opacity: enterSpring,
                }}
            >
                <div
                    style={{
                        position: "absolute",
                        top: -22,
                        left: "50%",
                        width: 210,
                        height: 44,
                        transform: "translateX(-50%) rotate(1.5deg)",
                        background: "rgba(250, 204, 21, 0.82)",
                        boxShadow: "0 4px 10px rgba(0,0,0,0.28)",
                        zIndex: 4,
                    }}
                />

                <div
                    style={{
                        background: "#F8FAFC",
                        padding: "22px 22px 28px 22px",
                        borderRadius: 12,
                        boxShadow: "0 32px 74px rgba(0, 0, 0, 0.68)",
                        border: "2px solid rgba(15, 23, 42, 0.14)",
                    }}
                >
                    <div
                        style={{
                            width: "100%",
                            height: 820,
                            overflow: "hidden",
                            borderRadius: 6,
                            background: "#0F172A",
                            position: "relative",
                        }}
                    >
                        {primaryAsset ? (
                            <Img
                                src={staticFile(`media/${primaryAsset.filename}`)}
                                style={{
                                    width: "100%",
                                    height: "100%",
                                    objectFit: "cover",
                                    transform: `scale(${imgZoom}) translateX(${imgPanX}px)`,
                                }}
                            />
                        ) : (
                            <div
                                style={{
                                    width: "100%",
                                    height: "100%",
                                    display: "flex",
                                    justifyContent: "center",
                                    alignItems: "center",
                                    color: "#94A3B8",
                                    fontSize: 32,
                                    fontWeight: 800,
                                }}
                            >
                                {captionFull}
                            </div>
                        )}

                        {/* 後半にシュッと描かれる Johnny Harris 風の手描き赤丸フォーカス */}
                        {!isCenterImpact && secondHalfFrames > 0 && (
                            <svg
                                width="100%"
                                height="100%"
                                viewBox="0 0 900 820"
                                style={{ position: "absolute", inset: 0, pointerEvents: "none" }}
                            >
                                <path
                                    d="M 285,380 C 295,245 615,235 625,385 C 635,535 275,540 295,365 C 305,270 585,268 605,395"
                                    fill="none"
                                    stroke="#EF4444"
                                    strokeWidth={8}
                                    strokeLinecap="round"
                                    strokeDasharray={1950}
                                    strokeDashoffset={(1 - circleDraw) * 1950}
                                    opacity={0.9}
                                />
                            </svg>
                        )}

                        <div
                            style={{
                                position: "absolute",
                                bottom: 14,
                                left: 14,
                                background: "rgba(15, 23, 42, 0.8)",
                                color: "#E2E8F0",
                                fontSize: 15,
                                fontWeight: 700,
                                letterSpacing: 0.6,
                                padding: "5px 12px",
                                borderRadius: 6,
                            }}
                        >
                            {creditText}
                        </div>
                    </div>

                    {/* タイプライター印字キャプション */}
                    <div
                        style={{
                            marginTop: 22,
                            display: "flex",
                            justifyContent: "space-between",
                            alignItems: "center",
                            padding: "0 8px",
                        }}
                    >
                        <div
                            style={{
                                color: "#0F172A",
                                fontSize: 32,
                                fontWeight: 900,
                                letterSpacing: 1.2,
                                fontFamily: '"Courier New", "Montserrat", monospace',
                            }}
                        >
                            {typedCaption}
                            <span style={{ opacity: showCursor ? 1 : 0, color: theme.primaryHighlight }}>_</span>
                        </div>
                        <div
                            style={{
                                background: theme.primaryHighlight,
                                color: "#FFFFFF",
                                fontSize: 18,
                                fontWeight: 900,
                                padding: "6px 16px",
                                borderRadius: 999,
                                letterSpacing: 1.4,
                            }}
                        >
                            EVIDENCE
                        </div>
                    </div>
                </div>
            </div>

            {/* 後半に飛び出す2枚目小窓コラージュ */}
            {!isCenterImpact && secondaryAsset && secondHalfFrames > 0 && (
                <div
                    style={{
                        position: "absolute",
                        top: 1125,
                        right: 68,
                        width: 340,
                        background: "#FFFFFF",
                        padding: 10,
                        borderRadius: 10,
                        boxShadow: "0 24px 52px rgba(0, 0, 0, 0.7)",
                        transform: `rotate(2.8deg) translateY(${interpolate(secondaryPop, [0, 1], [45, 0])}px) scale(${secondaryPop})`,
                        opacity: secondaryPop,
                    }}
                >
                    <div style={{ width: "100%", height: 205, overflow: "hidden", borderRadius: 6 }}>
                        <Img
                            src={staticFile(`media/${secondaryAsset.filename}`)}
                            style={{ width: "100%", height: "100%", objectFit: "cover" }}
                        />
                    </div>
                </div>
            )}
        </div>
    );
};
