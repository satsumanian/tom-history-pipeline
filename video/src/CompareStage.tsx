/**
 * V3 直感比較・データビジュアルステージ (scale_compare)
 * - unit_grid（粒の数グリッド高速点灯比較：例「マンハッタン35個分」をブロック数で可視化）を新搭載
 * - area_bars / versus_cards / timeline_jump（年号ドラムカウント付き） / big_stat の全5形式に対応
 */

import React from "react";
import { interpolate, spring } from "remotion";
import { GeoTheme } from "./themes";
import { GeoBeat } from "./types";

export const CompareStage: React.FC<{
    beat: GeoBeat;
    theme: GeoTheme;
    beatLocalFrame: number;
    fps: number;
}> = ({ beat, theme, beatLocalFrame, fps }) => {
    const cmp = beat.compare;
    const enter = spring({
        frame: beatLocalFrame,
        fps,
        config: { damping: 15, stiffness: 155 },
    });
    const delayed = spring({
        frame: Math.max(0, beatLocalFrame - 10),
        fps,
        config: { damping: 14, stiffness: 145 },
    });

    const leftRatio = Math.max(0.08, Math.min(1, cmp.left_ratio || 0.85));
    const rightRatio = Math.max(0.08, Math.min(1, cmp.right_ratio || 0.15));

    const numMatch = (cmp.left_value || "").match(/[\d,]+/);
    const rawNum = numMatch ? Number(numMatch[0].replace(/,/g, "")) : 0;
    const animNum = Math.round(interpolate(enter, [0, 1], [0, rawNum]));

    // unit_grid 用：どちらが基準1個でどちらが倍数側かを自動判定
    const leftIsLarger = leftRatio >= rightRatio;
    const largerLabel = leftIsLarger ? cmp.left_label : cmp.right_label;
    const largerVal = leftIsLarger ? cmp.left_value : cmp.right_value;
    const smallerLabel = leftIsLarger ? cmp.right_label : cmp.left_label;
    const smallerVal = leftIsLarger ? cmp.right_value : cmp.left_value;
    const totalBlocks = Math.max(6, Math.min(42, cmp.grid_count || 35));
    const litBlocks = Math.min(totalBlocks, Math.max(1, Math.floor(interpolate(beatLocalFrame, [4, 28], [0, totalBlocks], { extrapolateRight: "clamp" }))));

    return (
        <div
            style={{
                position: "absolute",
                inset: 0,
                background: `radial-gradient(circle at 50% 42%, ${theme.bgSecondary} 0%, ${theme.bg} 100%)`,
                display: "flex",
                flexDirection: "column",
                justifyContent: "flex-start",
                alignItems: "center",
                padding: "335px 64px 0 64px",
            }}
        >
            <svg width={1080} height={1920} style={{ position: "absolute", inset: 0, opacity: theme.gridOpacity, pointerEvents: "none" }}>
                {Array.from({ length: 18 }).map((_, i) => (
                    <line key={`cv-${i}`} x1={i * 64} y1={0} x2={i * 64} y2={1920} stroke={theme.landStroke} strokeWidth={1.5} />
                ))}
                {Array.from({ length: 30 }).map((_, i) => (
                    <line key={`ch-${i}`} x1={0} y1={i * 64} x2={1080} y2={i * 64} stroke={theme.landStroke} strokeWidth={1.5} />
                ))}
            </svg>

            <div
                style={{
                    zIndex: 2,
                    fontFamily: '"Anton", "Montserrat", sans-serif',
                    fontSize: 56,
                    letterSpacing: 1.5,
                    color: theme.accent,
                    textAlign: "center",
                    textTransform: "uppercase",
                    marginBottom: 36,
                    transform: `translateY(${interpolate(enter, [0, 1], [-24, 0])}px)`,
                    opacity: enter,
                }}
            >
                {cmp.headline || "SCALE COMPARISON"}
            </div>

            {/* 0. unit_grid: 1個の基準ブロック vs N個の高速点灯グリッド */}
            {cmp.compare_type === "unit_grid" && (
                <div style={{ zIndex: 2, width: "100%", display: "flex", flexDirection: "column", gap: 26 }}>
                    {/* 基準1単位 */}
                    <div
                        style={{
                            background: theme.cardBg,
                            border: `3px solid ${theme.secondaryHighlight}`,
                            borderRadius: 20,
                            padding: "22px 30px",
                            display: "flex",
                            justifyContent: "space-between",
                            alignItems: "center",
                            opacity: enter,
                        }}
                    >
                        <div style={{ display: "flex", alignItems: "center", gap: 20 }}>
                            <div
                                style={{
                                    width: 44,
                                    height: 44,
                                    borderRadius: 8,
                                    background: theme.secondaryHighlight,
                                    boxShadow: `0 0 18px ${theme.secondaryHighlight}`,
                                }}
                            />
                            <div>
                                <div style={{ fontSize: 28, fontWeight: 900, color: theme.textPrimary }}>{smallerLabel}</div>
                                <div style={{ fontSize: 18, fontWeight: 700, color: theme.textMuted }}>1 BASE UNIT</div>
                            </div>
                        </div>
                        <div style={{ fontSize: 40, fontWeight: 900, color: theme.secondaryHighlight, fontFamily: '"Anton", sans-serif' }}>
                            {smallerVal}
                        </div>
                    </div>

                    {/* N倍ブロック群 */}
                    <div
                        style={{
                            background: theme.cardBg,
                            border: `3px solid ${theme.primaryHighlight}`,
                            borderRadius: 20,
                            padding: "26px 30px",
                            opacity: delayed,
                        }}
                    >
                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginBottom: 20 }}>
                            <span style={{ fontSize: 30, fontWeight: 900, color: theme.textPrimary }}>{largerLabel}</span>
                            <span style={{ fontSize: 44, fontWeight: 900, color: theme.primaryHighlight, fontFamily: '"Anton", sans-serif' }}>
                                {largerVal}
                            </span>
                        </div>
                        <div
                            style={{
                                display: "grid",
                                gridTemplateColumns: "repeat(7, 1fr)",
                                gap: 12,
                            }}
                        >
                            {Array.from({ length: totalBlocks }).map((_, idx) => {
                                const active = idx < litBlocks;
                                return (
                                    <div
                                        key={idx}
                                        style={{
                                            height: 42,
                                            borderRadius: 8,
                                            background: active ? theme.primaryHighlight : "rgba(148, 163, 184, 0.14)",
                                            transform: active ? "scale(1)" : "scale(0.86)",
                                            boxShadow: active ? "0 4px 12px rgba(239,68,68,0.35)" : undefined,
                                        }}
                                    />
                                );
                            })}
                        </div>
                    </div>
                </div>
            )}

            {/* 1. area_bars */}
            {cmp.compare_type === "area_bars" && (
                <div style={{ zIndex: 2, width: "100%", display: "flex", flexDirection: "column", gap: 34 }}>
                    {[
                        { label: cmp.left_label, value: cmp.left_value, ratio: leftRatio, color: theme.primaryHighlight, delay: enter },
                        { label: cmp.right_label, value: cmp.right_value, ratio: rightRatio, color: theme.secondaryHighlight, delay: delayed },
                    ].map((row, i) => (
                        <div
                            key={i}
                            style={{
                                background: theme.cardBg,
                                border: `3px solid ${row.color}`,
                                borderRadius: 22,
                                padding: "28px 34px",
                                boxShadow: "0 20px 50px rgba(0,0,0,0.4)",
                                opacity: row.delay,
                                transform: `scale(${interpolate(row.delay, [0, 1], [0.92, 1])})`,
                            }}
                        >
                            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginBottom: 18 }}>
                                <span style={{ fontSize: 32, fontWeight: 900, color: theme.textPrimary }}>{row.label}</span>
                                <span style={{ fontSize: 44, fontWeight: 900, color: row.color, fontFamily: '"Anton", sans-serif' }}>{row.value}</span>
                            </div>
                            <div style={{ width: "100%", height: 34, borderRadius: 17, background: "rgba(148, 163, 184, 0.2)", overflow: "hidden" }}>
                                <div
                                    style={{
                                        width: `${Math.max(8, row.ratio * 100 * row.delay)}%`,
                                        height: "100%",
                                        borderRadius: 17,
                                        background: row.color,
                                    }}
                                />
                            </div>
                        </div>
                    ))}
                </div>
            )}

            {/* 2. versus_cards */}
            {(cmp.compare_type === "versus_cards" || cmp.compare_type === "none") && (
                <div style={{ zIndex: 2, width: "100%", display: "flex", flexDirection: "column", alignItems: "center", gap: 22 }}>
                    <div
                        style={{
                            width: "100%",
                            background: theme.cardBg,
                            border: `4px solid ${theme.secondaryHighlight}`,
                            borderRadius: 24,
                            padding: "30px 36px",
                            boxShadow: "0 20px 50px rgba(0,0,0,0.4)",
                            transform: `translateX(${interpolate(enter, [0, 1], [-80, 0])}px)`,
                            opacity: enter,
                        }}
                    >
                        <div style={{ fontSize: 26, fontWeight: 800, color: theme.secondaryHighlight, textTransform: "uppercase" }}>
                            {cmp.left_label}
                        </div>
                        <div style={{ fontSize: 64, fontWeight: 900, color: theme.textPrimary, fontFamily: '"Anton", sans-serif', marginTop: 6 }}>
                            {cmp.left_value}
                        </div>
                    </div>

                    <div
                        style={{
                            width: 78,
                            height: 78,
                            borderRadius: 999,
                            background: theme.accent,
                            color: theme.accentText,
                            display: "flex",
                            justifyContent: "center",
                            alignItems: "center",
                            fontSize: 32,
                            fontWeight: 900,
                            margin: "-12px 0",
                            zIndex: 5,
                            boxShadow: "0 8px 24px rgba(0,0,0,0.45)",
                            transform: `scale(${delayed})`,
                        }}
                    >
                        VS
                    </div>

                    <div
                        style={{
                            width: "100%",
                            background: theme.cardBg,
                            border: `4px solid ${theme.primaryHighlight}`,
                            borderRadius: 24,
                            padding: "30px 36px",
                            boxShadow: "0 20px 50px rgba(0,0,0,0.4)",
                            transform: `translateX(${interpolate(delayed, [0, 1], [80, 0])}px)`,
                            opacity: delayed,
                        }}
                    >
                        <div style={{ fontSize: 26, fontWeight: 800, color: theme.primaryHighlight, textTransform: "uppercase" }}>
                            {cmp.right_label}
                        </div>
                        <div style={{ fontSize: 64, fontWeight: 900, color: theme.textPrimary, fontFamily: '"Anton", sans-serif', marginTop: 6 }}>
                            {cmp.right_value}
                        </div>
                    </div>
                </div>
            )}

            {/* 3. timeline_jump */}
            {cmp.compare_type === "timeline_jump" && (
                <div style={{ zIndex: 2, width: "100%", display: "flex", flexDirection: "column", gap: 32 }}>
                    {[
                        { title: cmp.left_label, val: cmp.left_value, col: theme.secondaryHighlight, anim: enter },
                        { title: cmp.right_label, val: cmp.right_value, col: theme.primaryHighlight, anim: delayed },
                    ].map((node, i) => (
                        <div
                            key={i}
                            style={{
                                display: "flex",
                                alignItems: "center",
                                gap: 26,
                                background: theme.cardBg,
                                borderLeft: `10px solid ${node.col}`,
                                borderRadius: 18,
                                padding: "28px 34px",
                                opacity: node.anim,
                                transform: `translateY(${interpolate(node.anim, [0, 1], [30, 0])}px)`,
                            }}
                        >
                            <div style={{ fontSize: 54, fontWeight: 900, color: node.col, fontFamily: '"Anton", sans-serif', minWidth: 180 }}>
                                {node.title}
                            </div>
                            <div style={{ fontSize: 30, fontWeight: 800, color: theme.textPrimary, lineHeight: 1.3 }}>
                                {node.val}
                            </div>
                        </div>
                    ))}
                </div>
            )}

            {/* 4. big_stat */}
            {cmp.compare_type === "big_stat" && (
                <div
                    style={{
                        zIndex: 2,
                        width: "100%",
                        background: theme.cardBg,
                        border: `4px solid ${theme.accent}`,
                        borderRadius: 28,
                        padding: "56px 40px",
                        textAlign: "center",
                        transform: `scale(${interpolate(enter, [0, 1], [0.88, 1])})`,
                        opacity: enter,
                    }}
                >
                    <div style={{ fontSize: 32, fontWeight: 800, color: theme.textMuted, textTransform: "uppercase" }}>
                        {cmp.left_label}
                    </div>
                    <div style={{ fontSize: 112, fontWeight: 900, color: theme.accent, fontFamily: '"Anton", sans-serif', lineHeight: 1.05, margin: "16px 0" }}>
                        {rawNum > 0 ? cmp.left_value.replace(numMatch![0], animNum.toLocaleString()) : cmp.left_value}
                    </div>
                    <div style={{ fontSize: 30, fontWeight: 800, color: theme.textPrimary }}>
                        {cmp.right_label} {cmp.right_value}
                    </div>
                </div>
            )}

            {cmp.callout_note && (
                <div
                    style={{
                        zIndex: 2,
                        marginTop: 36,
                        background: theme.accent,
                        color: theme.accentText,
                        fontSize: 27,
                        fontWeight: 900,
                        padding: "13px 32px",
                        borderRadius: 999,
                        boxShadow: "0 12px 32px rgba(0,0,0,0.45)",
                        transform: `translateY(${interpolate(delayed, [0, 1], [20, 0])}px)`,
                        opacity: delayed,
                        textAlign: "center",
                    }}
                >
                    {cmp.callout_note.toUpperCase()}
                </div>
            )}
        </div>
    );
};
