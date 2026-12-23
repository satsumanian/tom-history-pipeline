/**
 * Ch.3 (Edge of Failure) 主役ステージ: CAD青焼き設計図＆限界値オーバーロード・テレメトリ (telemetry_blueprint)
 * 設計許容値 vs 異常実測値の対比カード、限界突破メーター、警告ステータススタンプをリアルタイム描画する。
 */

import React from "react";
import { Easing, interpolate, spring } from "remotion";
import { GeoTheme } from "./themes";
import { GeoBeat } from "./types";

const GAUGE_EASE = Easing.bezier(0.18, 0.95, 0.25, 1);

export const BlueprintStage: React.FC<{
    beat: GeoBeat;
    theme: GeoTheme;
    beatLocalFrame: number;
    fps: number;
}> = ({ beat, theme, beatLocalFrame, fps }) => {
    const bp = beat.blueprint || {
        diagram_type: "stress_gauge",
        headline: beat.top_banner || "STRUCTURAL LIMIT BREACH",
        spec_label: "DESIGN LIMIT",
        spec_value: "100%",
        actual_label: "ACTUAL LOAD",
        actual_value: "200%",
        danger_pct: 94,
        status_badge: "CRITICAL FAILURE",
        footnote: "FORENSIC TELEMETRY ANALYSIS",
    };

    const enter = spring({
        frame: beatLocalFrame,
        fps,
        config: { damping: 14, stiffness: 160 },
    });
    const delayed = spring({
        frame: Math.max(0, beatLocalFrame - 10),
        fps,
        config: { damping: 13, stiffness: 170 },
    });
    const stampPop = spring({
        frame: Math.max(0, beatLocalFrame - 18),
        fps,
        config: { damping: 11, stiffness: 230 },
    });

    const targetPct = Math.max(12, Math.min(100, bp.danger_pct || 92));
    const currentPct = interpolate(beatLocalFrame, [5, 27], [0, targetPct], {
        easing: GAUGE_EASE,
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
    });

    const isCritical = currentPct >= 75;
    const blinkOn = Math.floor(beatLocalFrame / 7) % 2 === 0;

    return (
        <div
            style={{
                position: "absolute",
                inset: 0,
                background: `radial-gradient(circle at 50% 40%, ${theme.bgSecondary} 0%, ${theme.bg} 100%)`,
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                padding: "325px 60px 0 60px",
                overflow: "hidden",
            }}
        >
            {/* CAD設計図グリッド＆クロスヘア */}
            <svg width={1080} height={1920} style={{ position: "absolute", inset: 0, opacity: theme.gridOpacity }}>
                {Array.from({ length: 24 }).map((_, i) => (
                    <line
                        key={`bv-${i}`}
                        x1={i * 48}
                        y1={0}
                        x2={i * 48}
                        y2={1920}
                        stroke={theme.landStroke}
                        strokeWidth={i % 4 === 0 ? 2 : 0.9}
                    />
                ))}
                {Array.from({ length: 42 }).map((_, i) => (
                    <line
                        key={`bh-${i}`}
                        x1={0}
                        y1={i * 48}
                        x2={1080}
                        y2={i * 48}
                        stroke={theme.landStroke}
                        strokeWidth={i % 4 === 0 ? 2 : 0.9}
                    />
                ))}
            </svg>

            {/* 上部見出し */}
            <div
                style={{
                    zIndex: 2,
                    fontFamily: '"Bebas Neue", "Anton", sans-serif',
                    fontSize: 66,
                    letterSpacing: 3,
                    color: theme.accent,
                    textAlign: "center",
                    textTransform: "uppercase",
                    marginBottom: 24,
                    opacity: enter,
                    transform: `translateY(${interpolate(enter, [0, 1], [-18, 0])}px)`,
                }}
            >
                {bp.headline}
            </div>

            {/* 設計仕様 vs 異常実測 対比パネル */}
            <div
                style={{
                    zIndex: 2,
                    width: "100%",
                    display: "grid",
                    gridTemplateColumns: "1fr 1fr",
                    gap: 22,
                    marginBottom: 26,
                }}
            >
                <div
                    style={{
                        background: theme.cardBg,
                        border: `3px solid ${theme.secondaryHighlight}`,
                        borderRadius: 20,
                        padding: "26px 24px",
                        opacity: enter,
                        transform: `translateX(${interpolate(enter, [0, 1], [-40, 0])}px)`,
                    }}
                >
                    <div
                        style={{
                            fontFamily: '"JetBrains Mono", monospace',
                            fontSize: 19,
                            fontWeight: 700,
                            color: theme.secondaryHighlight,
                            letterSpacing: 1.4,
                            textTransform: "uppercase",
                        }}
                    >
                        {bp.spec_label || "EXPECTED SPEC"}
                    </div>
                    <div
                        style={{
                            fontFamily: '"Bebas Neue", "Anton", sans-serif',
                            fontSize: 64,
                            letterSpacing: 1.5,
                            color: theme.textPrimary,
                            marginTop: 8,
                            lineHeight: 1.0,
                        }}
                    >
                        {bp.spec_value}
                    </div>
                </div>

                <div
                    style={{
                        background: theme.cardBg,
                        border: `3px solid ${theme.primaryHighlight}`,
                        borderRadius: 20,
                        padding: "26px 24px",
                        opacity: delayed,
                        transform: `translateX(${interpolate(delayed, [0, 1], [40, 0])}px)`,
                        boxShadow: `0 16px 40px ${theme.dangerFill}`,
                    }}
                >
                    <div
                        style={{
                            fontFamily: '"JetBrains Mono", monospace',
                            fontSize: 19,
                            fontWeight: 700,
                            color: theme.primaryHighlight,
                            letterSpacing: 1.4,
                            textTransform: "uppercase",
                        }}
                    >
                        {bp.actual_label || "ACTUAL READING"}
                    </div>
                    <div
                        style={{
                            fontFamily: '"Bebas Neue", "Anton", sans-serif',
                            fontSize: 64,
                            letterSpacing: 1.5,
                            color: theme.primaryHighlight,
                            marginTop: 8,
                            lineHeight: 1.0,
                        }}
                    >
                        {bp.actual_value}
                    </div>
                </div>
            </div>

            {/* 限界突破テレメトリゲージ */}
            <div
                style={{
                    zIndex: 2,
                    width: "100%",
                    background: theme.cardBg,
                    border: `3px solid ${isCritical ? theme.primaryHighlight : theme.cardBorder}`,
                    borderRadius: 22,
                    padding: "28px 34px 34px 34px",
                    boxShadow: "0 24px 60px rgba(0, 0, 0, 0.5)",
                    opacity: enter,
                }}
            >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
                    <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
                        <div
                            style={{
                                width: 16,
                                height: 16,
                                borderRadius: 999,
                                background: isCritical ? "#EF4444" : theme.secondaryHighlight,
                                opacity: isCritical ? (blinkOn ? 1 : 0.35) : 1,
                                boxShadow: isCritical ? "0 0 16px #EF4444" : undefined,
                            }}
                        />
                        <span
                            style={{
                                fontFamily: '"JetBrains Mono", monospace',
                                fontSize: 21,
                                fontWeight: 800,
                                color: theme.textMuted,
                                letterSpacing: 1.6,
                            }}
                        >
                            SAFETY MARGIN TELEMETRY
                        </span>
                    </div>
                    <span
                        style={{
                            fontFamily: '"JetBrains Mono", monospace',
                            fontSize: 34,
                            fontWeight: 900,
                            color: isCritical ? "#EF4444" : theme.accent,
                        }}
                    >
                        {Math.round(currentPct)}%
                    </span>
                </div>

                {/* セグメントゲージ */}
                <div
                    style={{
                        display: "grid",
                        gridTemplateColumns: "repeat(20, 1fr)",
                        gap: 8,
                        marginBottom: 26,
                    }}
                >
                    {Array.from({ length: 20 }).map((_, idx) => {
                        const segPct = (idx + 1) * 5;
                        const active = currentPct >= segPct - 2;
                        const segColor =
                            segPct <= 50 ? theme.secondaryHighlight : segPct <= 75 ? "#FACC15" : "#EF4444";
                        return (
                            <div
                                key={idx}
                                style={{
                                    height: 58,
                                    borderRadius: 6,
                                    background: active ? segColor : "rgba(148, 163, 184, 0.16)",
                                    boxShadow: active && segPct > 75 ? "0 0 14px rgba(239,68,68,0.55)" : undefined,
                                }}
                            />
                        );
                    })}
                </div>

                {/* 警告ステータススタンプ */}
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <span
                        style={{
                            fontFamily: '"JetBrains Mono", monospace',
                            fontSize: 19,
                            fontWeight: 700,
                            color: theme.textMuted,
                        }}
                    >
                        {bp.footnote || "ENGINEERING FAILURE MODE"}
                    </span>
                    <div
                        style={{
                            border: `4px solid ${theme.primaryHighlight}`,
                            background: theme.dangerFill,
                            color: theme.textPrimary,
                            fontFamily: '"JetBrains Mono", monospace',
                            fontSize: 24,
                            fontWeight: 900,
                            letterSpacing: 1.8,
                            padding: "8px 20px",
                            borderRadius: 8,
                            textTransform: "uppercase",
                            transform: `scale(${interpolate(stampPop, [0, 1], [1.4, 1])})`,
                            opacity: stampPop,
                        }}
                    >
                        {bp.status_badge}
                    </div>
                </div>
            </div>
        </div>
    );
};
