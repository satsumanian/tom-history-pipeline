/**
 * V3 上下2分割ハイブリッドステージ (split_dual_view)
 * 上半分に実在アーカイブ写真、下半分にライブ3D傾斜マップを同時展開し、9:16縦画面をフル活用する。
 */

import React from "react";
import { Easing, Img, interpolate, staticFile } from "remotion";
import { GeoMapStage } from "./GeoMapStage";
import { GeoTheme } from "./themes";
import { GeoBeat, MediaAsset, TopicGeoMeta } from "./types";

const SNAP_EASE = Easing.bezier(0.16, 1, 0.3, 1);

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
}> = ({ beat, prevBeat, mediaManifest, geoMeta, splitBadgeLabel = "GEO-SYNC SPLIT", theme, frame, beatLocalFrame, beatDurationFrames, fps }) => {
    const asset =
        mediaManifest.find((m) => m.media_id === beat.archive_media_id) ||
        mediaManifest[0] ||
        null;

    const progress = interpolate(beatLocalFrame, [0, Math.max(1, beatDurationFrames)], [0, 1], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
    });

    const wipe = interpolate(beatLocalFrame, [0, 14], [0, 1], {
        easing: SNAP_EASE,
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
    });

    const captionRaw = (beat.archive_caption || asset?.suggested_caption || geoMeta.category || "FIELD VIEW").toUpperCase();
    const typedCount = Math.min(captionRaw.length, Math.max(1, Math.floor(beatLocalFrame * 1.6)));
    const typedCaption = captionRaw.slice(0, typedCount);

    return (
        <div style={{ position: "absolute", inset: 0, backgroundColor: theme.bg, overflow: "hidden" }}>
            {/* 上段：実在アーカイブ写真パネル */}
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
                {asset ? (
                    <Img
                        src={staticFile(`media/${asset.filename}`)}
                        style={{
                            width: "100%",
                            height: "100%",
                            objectFit: "cover",
                            transform: `scale(${interpolate(progress, [0, 1], [1.02, 1.15])}) translateX(${interpolate(progress, [0, 1], [-14, 14])}px)`,
                        }}
                    />
                ) : (
                    <div style={{ width: "100%", height: "100%", background: theme.bgSecondary }} />
                )}

                {/* 上部暗転グラデーション（ヘッダー文字視認性確保） */}
                <div
                    style={{
                        position: "absolute",
                        inset: 0,
                        background: "linear-gradient(180deg, rgba(2,6,23,0.62) 0%, rgba(2,6,23,0) 35%, rgba(2,6,23,0.5) 100%)",
                    }}
                />

                {/* 左下：タイプライター印字キャプション＆出典 */}
                <div
                    style={{
                        position: "absolute",
                        bottom: 24,
                        left: 44,
                        display: "flex",
                        alignItems: "center",
                        gap: 14,
                    }}
                >
                    <div
                        style={{
                            background: "rgba(7, 13, 25, 0.86)",
                            borderLeft: `6px solid ${theme.accent}`,
                            padding: "8px 18px",
                            borderRadius: 6,
                            color: "#F8FAFC",
                            fontSize: 22,
                            fontWeight: 900,
                            letterSpacing: 1.2,
                        }}
                    >
                        {typedCaption}
                    </div>
                    {asset && (
                        <div
                            style={{
                                background: "rgba(7, 13, 25, 0.72)",
                                color: "#CBD5E1",
                                fontSize: 14,
                                fontWeight: 700,
                                padding: "6px 12px",
                                borderRadius: 6,
                            }}
                        >
                            WIKIMEDIA ({asset.license})
                        </div>
                    )}
                </div>
            </div>

            {/* 下段：ライブ3D傾斜マップパネル */}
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

            {/* 中央のシャープな発光スプリット・ディバイダー */}
            <div
                style={{
                    position: "absolute",
                    top: 906,
                    left: 0,
                    right: 0,
                    height: 8,
                    background: theme.accent,
                    boxShadow: "0 0 24px rgba(0,0,0,0.85)",
                    zIndex: 6,
                }}
            />
            <div
                style={{
                    position: "absolute",
                    top: 888,
                    right: 54,
                    background: theme.accent,
                    color: theme.accentText,
                    fontSize: 16,
                    fontWeight: 900,
                    letterSpacing: 1.8,
                    padding: "6px 18px",
                    borderRadius: 999,
                    zIndex: 7,
                    boxShadow: "0 6px 18px rgba(0,0,0,0.5)",
                }}
            >
                {splitBadgeLabel}
            </div>
        </div>
    );
};
