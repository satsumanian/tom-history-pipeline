/**
 * V3 古文書・条約・公式記録の蛍光ペン引きステージ (document_highlight)
 * Johnny Harris / Vox 流の紙質感ドキュメント切り抜きと、リアルタイムに伸びる蛍光マーカー演出。
 */

import React from "react";
import { Easing, interpolate, spring } from "remotion";
import { GeoTheme } from "./themes";
import { GeoBeat } from "./types";

const MARKER_EASE = Easing.bezier(0.22, 1, 0.36, 1);

export const DocumentStage: React.FC<{
    beat: GeoBeat;
    theme: GeoTheme;
    beatLocalFrame: number;
    beatDurationFrames: number;
    fps: number;
}> = ({ beat, theme, beatLocalFrame, beatDurationFrames, fps }) => {
    const doc = beat.document || {
        doc_header: "ARCHIVAL RECORD",
        doc_year: "",
        quote_before: "",
        highlighted_phrase: beat.display_line || beat.line,
        quote_after: "",
        stamp_label: "VERIFIED RECORD",
    };

    const enter = spring({
        frame: beatLocalFrame,
        fps,
        config: { damping: 16, stiffness: 140 },
    });

    const progress = interpolate(beatLocalFrame, [0, Math.max(1, beatDurationFrames)], [0, 1], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
    });

    // +340ms (約10フレーム目) の marker_swipe 効果音と完全同期して蛍光ペンが左から右へ伸びる
    const markerSweep = interpolate(beatLocalFrame, [9, 23], [0, 100], {
        easing: MARKER_EASE,
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
    });

    // 後半に押される赤い検証スタンプ
    const stampPop = spring({
        frame: Math.max(0, beatLocalFrame - 18),
        fps,
        config: { damping: 12, stiffness: 220 },
    });

    return (
        <div
            style={{
                position: "absolute",
                inset: 0,
                background: `radial-gradient(circle at 50% 42%, ${theme.bgSecondary} 0%, ${theme.bg} 100%)`,
                display: "flex",
                justifyContent: "center",
                alignItems: "flex-start",
                paddingTop: 430,
                perspective: "1100px",
                overflow: "hidden",
            }}
        >
            {/* 背景グリッド */}
            <svg width={1080} height={1920} style={{ position: "absolute", inset: 0, opacity: theme.gridOpacity }}>
                {Array.from({ length: 18 }).map((_, i) => (
                    <line key={`dv-${i}`} x1={i * 64} y1={0} x2={i * 64} y2={1920} stroke={theme.landStroke} strokeWidth={1.5} />
                ))}
                {Array.from({ length: 30 }).map((_, i) => (
                    <line key={`dh-${i}`} x1={0} y1={i * 64} x2={1080} y2={i * 64} stroke={theme.landStroke} strokeWidth={1.5} />
                ))}
            </svg>

            {/* 3Dパース付き古文書・調査レポート紙面 */}
            <div
                style={{
                    width: 930,
                    background: "linear-gradient(165deg, #FCF9F2 0%, #EFE6D5 100%)",
                    borderRadius: 10,
                    padding: "46px 54px 56px 54px",
                    boxShadow: "0 36px 80px rgba(0, 0, 0, 0.72), inset 0 0 0 2px rgba(120, 93, 62, 0.25)",
                    transform: `rotateX(${interpolate(progress, [0, 1], [10, 4])}deg) rotateZ(${interpolate(progress, [0, 1], [-2.4, -0.8])}deg) scale(${interpolate(enter, [0, 1], [0.88, 1]) * interpolate(progress, [0, 1], [1.0, 1.06])})`,
                    opacity: enter,
                    position: "relative",
                }}
            >
                {/* 文書ヘッダー（タイプライター分類表記＋年号） */}
                <div
                    style={{
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                        borderBottom: "3px solid #292524",
                        paddingBottom: 18,
                        marginBottom: 34,
                    }}
                >
                    <div
                        style={{
                            fontFamily: '"Courier New", Consolas, monospace',
                            fontSize: 23,
                            fontWeight: 900,
                            letterSpacing: 2.2,
                            color: "#44403C",
                            textTransform: "uppercase",
                        }}
                    >
                        {doc.doc_header || "OFFICIAL RECORD"}
                    </div>
                    {doc.doc_year && (
                        <div
                            style={{
                                background: "#1C1917",
                                color: "#FDE047",
                                fontFamily: '"Courier New", monospace',
                                fontSize: 24,
                                fontWeight: 900,
                                padding: "4px 16px",
                                borderRadius: 4,
                            }}
                        >
                            {doc.doc_year}
                        </div>
                    )}
                </div>

                {/* 擬似新聞・公文書の薄い飾り罫線（上の文脈段落風） */}
                <div style={{ display: "flex", flexDirection: "column", gap: 12, marginBottom: 30, opacity: 0.22 }}>
                    <div style={{ width: "94%", height: 10, background: "#57534E", borderRadius: 4 }} />
                    <div style={{ width: "82%", height: 10, background: "#57534E", borderRadius: 4 }} />
                </div>

                {/* 本文引用＋リアルタイム蛍光マーカー引き */}
                <div
                    style={{
                        fontFamily: 'Georgia, "Times New Roman", serif',
                        fontSize: 44,
                        lineHeight: 1.48,
                        color: "#1C1917",
                        fontWeight: 700,
                    }}
                >
                    {doc.quote_before && <span>{doc.quote_before.trim()} </span>}
                    <span
                        style={{
                            backgroundImage: "linear-gradient(90deg, rgba(250, 204, 21, 0.88), rgba(253, 224, 71, 0.92))",
                            backgroundRepeat: "no-repeat",
                            backgroundSize: `${markerSweep}% 88%`,
                            backgroundPosition: "0 75%",
                            padding: "2px 6px",
                            fontWeight: 900,
                            color: "#090D16",
                        }}
                    >
                        {doc.highlighted_phrase.trim()}
                    </span>
                    {doc.quote_after && <span> {doc.quote_after.trim()}</span>}
                </div>

                {/* 下の薄い飾り罫線 */}
                <div style={{ display: "flex", flexDirection: "column", gap: 12, marginTop: 34, opacity: 0.2 }}>
                    <div style={{ width: "88%", height: 10, background: "#57534E", borderRadius: 4 }} />
                    <div style={{ width: "64%", height: 10, background: "#57534E", borderRadius: 4 }} />
                </div>

                {/* 斜めに押印される赤い検証スタンプ */}
                {beatLocalFrame >= 18 && (
                    <div
                        style={{
                            position: "absolute",
                            bottom: 28,
                            right: 38,
                            border: "5px solid #DC2626",
                            color: "#DC2626",
                            fontFamily: '"Courier New", Impact, sans-serif',
                            fontSize: 26,
                            fontWeight: 900,
                            letterSpacing: 2.5,
                            padding: "6px 18px",
                            borderRadius: 6,
                            textTransform: "uppercase",
                            transform: `rotate(-11deg) scale(${interpolate(stampPop, [0, 1], [1.6, 1])})`,
                            opacity: interpolate(stampPop, [0, 1], [0, 0.88]),
                        }}
                    >
                        {doc.stamp_label || "VERIFIED"}
                    </div>
                )}
            </div>
        </div>
    );
};
