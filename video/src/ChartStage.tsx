/**
 * Ch.2 (Vault & Loophole) 主役ステージ: 金融・損失急落／急騰チャート (financial_chart)
 * 株価・売上・損失額のダイナミックSVG曲線、グラデーション面、クラッシュマーカー、金額サマリーカードを描画する。
 */

import React from "react";
import { Easing, interpolate, spring } from "remotion";
import { GeoTheme } from "./themes";
import { GeoBeat } from "./types";

const LINE_EASE = Easing.bezier(0.2, 0.9, 0.25, 1);

export const ChartStage: React.FC<{
    beat: GeoBeat;
    theme: GeoTheme;
    beatLocalFrame: number;
    fps: number;
}> = ({ beat, theme, beatLocalFrame, fps }) => {
    const c = beat.chart || {
        chart_type: "crash_line",
        headline: beat.top_banner || "FINANCIAL BREAKDOWN",
        unit_prefix: "$",
        start_label: "START",
        start_value: "$100M",
        peak_label: "PEAK",
        peak_value: "$500M",
        end_label: "RESULT",
        end_value: "$0",
        points: [25, 48, 72, 95, 58, 22, 8],
        callout_tag: "MARKET SHOCK",
    };

    const enter = spring({
        frame: beatLocalFrame,
        fps,
        config: { damping: 15, stiffness: 150 },
    });
    const drawP = interpolate(beatLocalFrame, [4, 28], [0, 1], {
        easing: LINE_EASE,
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
    });
    const tagPop = spring({
        frame: Math.max(0, beatLocalFrame - 16),
        fps,
        config: { damping: 12, stiffness: 210 },
    });

    const pts = c.points && c.points.length >= 2 ? c.points : [24, 48, 76, 94, 55, 18, 7];
    const isCrash = c.chart_type === "crash_line";
    const lineColor = isCrash ? theme.primaryHighlight : theme.secondaryHighlight;

    const svgW = 880;
    const svgH = 420;
    const padX = 36;
    const padY = 34;

    const coords: Array<[number, number]> = pts.map((v, idx) => {
        const x = padX + (idx / Math.max(1, pts.length - 1)) * (svgW - padX * 2);
        const norm = Math.max(0, Math.min(100, v)) / 100;
        const y = svgH - padY - norm * (svgH - padY * 2);
        return [x, y];
    });

    const linePath = coords
        .map(([x, y], i) => `${i === 0 ? "M" : "L"} ${x.toFixed(1)} ${y.toFixed(1)}`)
        .join(" ");
    const areaPath = `${linePath} L ${coords[coords.length - 1][0].toFixed(1)} ${(svgH - padY).toFixed(1)} L ${coords[0][0].toFixed(1)} ${(svgH - padY).toFixed(1)} Z`;

    const lastPt = coords[coords.length - 1];
    const peakIdx = pts.reduce((best, val, i) => (val > pts[best] ? i : best), 0);
    const peakPt = coords[peakIdx];

    return (
        <div
            style={{
                position: "absolute",
                inset: 0,
                background: `radial-gradient(circle at 50% 38%, ${theme.bgSecondary} 0%, ${theme.bg} 100%)`,
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                padding: "325px 60px 0 60px",
                overflow: "hidden",
            }}
        >
            {/* 金融端末風グリッド */}
            <svg width={1080} height={1920} style={{ position: "absolute", inset: 0, opacity: theme.gridOpacity }}>
                {Array.from({ length: 18 }).map((_, i) => (
                    <line key={`fv-${i}`} x1={i * 64} y1={0} x2={i * 64} y2={1920} stroke={theme.landStroke} strokeWidth={1.5} />
                ))}
                {Array.from({ length: 30 }).map((_, i) => (
                    <line key={`fh-${i}`} x1={0} y1={i * 64} x2={1080} y2={i * 64} stroke={theme.landStroke} strokeWidth={1.5} />
                ))}
            </svg>

            {/* 見出し */}
            <div
                style={{
                    zIndex: 2,
                    fontFamily: '"Oswald", "Anton", sans-serif',
                    fontSize: 56,
                    fontWeight: 700,
                    letterSpacing: 1.5,
                    color: theme.accent,
                    textTransform: "uppercase",
                    textAlign: "center",
                    marginBottom: 24,
                    opacity: enter,
                    transform: `translateY(${interpolate(enter, [0, 1], [-20, 0])}px)`,
                }}
            >
                {c.headline}
            </div>

            {/* メインチャートカード */}
            <div
                style={{
                    zIndex: 2,
                    width: "100%",
                    background: theme.cardBg,
                    border: `3px solid ${theme.cardBorder}`,
                    borderRadius: 24,
                    padding: "28px 32px 32px 32px",
                    boxShadow: "0 28px 65px rgba(0, 0, 0, 0.55)",
                    opacity: enter,
                    transform: `scale(${interpolate(enter, [0, 1], [0.93, 1])})`,
                    position: "relative",
                }}
            >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
                    <span
                        style={{
                            fontFamily: '"JetBrains Mono", monospace',
                            fontSize: 20,
                            fontWeight: 700,
                            color: theme.textMuted,
                            letterSpacing: 1.6,
                        }}
                    >
                        {isCrash ? "LIVE LEDGER // LOSS TRAJECTORY" : "LIVE LEDGER // VALUE SURGE"}
                    </span>
                    <span
                        style={{
                            background: lineColor,
                            color: "#FFFFFF",
                            fontFamily: '"JetBrains Mono", monospace',
                            fontSize: 20,
                            fontWeight: 800,
                            padding: "6px 16px",
                            borderRadius: 8,
                            transform: `scale(${interpolate(tagPop, [0, 1], [1.28, 1])})`,
                            opacity: tagPop,
                        }}
                    >
                        {c.callout_tag}
                    </span>
                </div>

                <svg width="100%" viewBox={`0 0 ${svgW} ${svgH}`} style={{ display: "block", overflow: "visible" }}>
                    <defs>
                        <linearGradient id="chartFillV5" x1="0" y1="0" x2="0" y2="1">
                            <stop offset="0%" stopColor={lineColor} stopOpacity="0.42" />
                            <stop offset="100%" stopColor={lineColor} stopOpacity="0.02" />
                        </linearGradient>
                        <clipPath id="chartRevealClipV5">
                            <rect x={0} y={0} width={svgW * drawP} height={svgH} />
                        </clipPath>
                    </defs>

                    {/* 水平基準ライン */}
                    {[0.2, 0.45, 0.7, 0.92].map((r, i) => {
                        const y = padY + r * (svgH - padY * 2);
                        return (
                            <line
                                key={i}
                                x1={padX}
                                y1={y}
                                x2={svgW - padX}
                                y2={y}
                                stroke={theme.textMuted}
                                strokeOpacity={0.22}
                                strokeWidth={1.5}
                                strokeDasharray="8 8"
                            />
                        );
                    })}

                    <g clipPath="url(#chartRevealClipV5)">
                        <path d={areaPath} fill="url(#chartFillV5)" />
                        <path
                            d={linePath}
                            fill="none"
                            stroke={lineColor}
                            strokeWidth={8}
                            strokeLinecap="round"
                            strokeLinejoin="round"
                        />
                        {coords.map(([x, y], i) => (
                            <circle key={i} cx={x} cy={y} r={8} fill={theme.bg} stroke={lineColor} strokeWidth={4.5} />
                        ))}
                    </g>

                    {/* ピーク点マーカー */}
                    {drawP > 0.55 && (
                        <g transform={`translate(${peakPt[0]}, ${peakPt[1]})`}>
                            <circle cx={0} cy={0} r={14} fill={theme.accent} stroke={theme.bg} strokeWidth={4} />
                            <text
                                x={0}
                                y={-22}
                                textAnchor="middle"
                                fill={theme.accent}
                                fontSize={22}
                                fontWeight={900}
                                fontFamily='"JetBrains Mono", monospace'
                            >
                                {c.peak_value}
                            </text>
                        </g>
                    )}

                    {/* 最終地点パルス */}
                    {drawP > 0.9 && (
                        <g transform={`translate(${lastPt[0]}, ${lastPt[1]})`}>
                            <circle cx={0} cy={0} r={24} fill={lineColor} opacity={0.28} />
                            <circle cx={0} cy={0} r={12} fill={lineColor} stroke="#FFFFFF" strokeWidth={3.5} />
                        </g>
                    )}
                </svg>
            </div>

            {/* 3連マネー数値カード */}
            <div
                style={{
                    zIndex: 2,
                    width: "100%",
                    display: "grid",
                    gridTemplateColumns: "1fr 1fr 1fr",
                    gap: 18,
                    marginTop: 26,
                    opacity: enter,
                }}
            >
                {[
                    { lbl: c.start_label || "START", val: c.start_value, col: theme.textPrimary },
                    { lbl: c.peak_label || "PEAK", val: c.peak_value, col: theme.accent },
                    { lbl: c.end_label || "OUTCOME", val: c.end_value, col: lineColor },
                ].map((item, idx) => (
                    <div
                        key={idx}
                        style={{
                            background: theme.cardBg,
                            border: `2.5px solid ${idx === 2 ? lineColor : theme.cardBorder}`,
                            borderRadius: 16,
                            padding: "20px 16px",
                            textAlign: "center",
                        }}
                    >
                        <div
                            style={{
                                fontFamily: '"JetBrains Mono", monospace',
                                fontSize: 18,
                                fontWeight: 700,
                                color: theme.textMuted,
                                textTransform: "uppercase",
                            }}
                        >
                            {item.lbl}
                        </div>
                        <div
                            style={{
                                fontFamily: '"Oswald", "Anton", sans-serif',
                                fontSize: 42,
                                fontWeight: 700,
                                color: item.col,
                                marginTop: 6,
                                lineHeight: 1.05,
                            }}
                        >
                            {item.val}
                        </div>
                    </div>
                ))}
            </div>
        </div>
    );
};
