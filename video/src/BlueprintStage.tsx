/**
 * V6 科学・設計図・システム異常ステージ (telemetry_blueprint) — 表現6倍化（全6バリアント）
 * 1. radial_overload_dial  : アナログ限界突破タコメーター（針がレッドゾーンへ振り切れ振動）
 * 2. unit_mismatch_wires   : 左右2系統（設計単位 vs 実際単位）が中央ノードで激突＆火花ショート
 * 3. countdown_abort_clock : 巨大デジタル7セグ時計＋ミッション段階点灯→ABORT赤反転
 * 4. ekg_survival_monitor  : 医療心電図（ECG）ライブ波形＋バイタル危険域警告モニター
 * 5. blueprint_scan_xray   : CAD青焼き設計図の幾何学構造体をレーザー走査線がスキャン＆弱点亀裂点灯
 * 6. pressure_depth_gauge  : 縦長スクロール高度/水深/耐圧計器＋限界ライン突破フラッシュ
 */

import React from "react";
import { Easing, interpolate, spring } from "remotion";
import { GeoTheme } from "./themes";
import { GeoBeat } from "./types";
import { DRAW_EASE, ImpactStamp, StageBackdrop } from "./VisualFX";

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

    const variant = (
        beat.visual_variant ||
        (bp.diagram_type === "unit_mismatch"
            ? "unit_mismatch_wires"
            : bp.diagram_type === "countdown_failure"
              ? "countdown_abort_clock"
              : bp.diagram_type === "survival_vitals"
                ? "ekg_survival_monitor"
                : "radial_overload_dial")
    ).toLowerCase();

    const enter = spring({ frame: beatLocalFrame, fps, config: { damping: 14, stiffness: 160 } });
    const delayed = spring({ frame: Math.max(0, beatLocalFrame - 9), fps, config: { damping: 13, stiffness: 170 } });
    const targetPct = Math.max(15, Math.min(100, bp.danger_pct || 92));
    const currentPct = interpolate(beatLocalFrame, [4, 26], [0, targetPct], {
        easing: GAUGE_EASE,
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
    });
    const isCritical = currentPct >= 75;
    const blinkOn = Math.floor(beatLocalFrame / 7) % 2 === 0;

    const renderHeading = () => (
        <div
            style={{
                zIndex: 3,
                fontFamily: '"Bebas Neue", "Anton", sans-serif',
                fontSize: 64,
                letterSpacing: 3,
                color: theme.accent,
                textAlign: "center",
                textTransform: "uppercase",
                marginBottom: 22,
                opacity: enter,
                transform: `translateY(${interpolate(enter, [0, 1], [-18, 0])}px)`,
            }}
        >
            {bp.headline}
        </div>
    );

    // === 1. アナログ限界突破タコメーター (radial_overload_dial) ===
    if (variant === "radial_overload_dial") {
        const needleAngle = interpolate(currentPct, [0, 100], [-90, 90]) + (isCritical ? Math.sin(beatLocalFrame * 2.4) * 3.5 : 0);
        return (
            <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", alignItems: "center", padding: "305px 56px 0 56px", overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="grid" />
                {renderHeading()}
                <div style={{ zIndex: 3, width: "100%", background: theme.cardBg, border: `3px solid ${isCritical ? "#EF4444" : theme.cardBorder}`, borderRadius: 26, padding: "30px 32px 36px 32px", boxShadow: "0 30px 75px rgba(0,0,0,0.7)", opacity: enter }}>
                    <svg width="100%" viewBox="0 0 600 340" style={{ display: "block" }}>
                        {/* 半円トラック（緑・黄・赤ゾーン） */}
                        <path d="M 70,295 A 230,230 0 0,1 245,72" fill="none" stroke="#10B981" strokeWidth={34} strokeLinecap="round" />
                        <path d="M 262,68 A 230,230 0 0,1 405,88" fill="none" stroke="#FACC15" strokeWidth={34} />
                        <path d="M 420,96 A 230,230 0 0,1 530,295" fill="none" stroke="#EF4444" strokeWidth={34} strokeLinecap="round" />
                        {/* 回転する計器針 */}
                        <g transform={`translate(300, 295) rotate(${needleAngle})`}>
                            <polygon points="-10,0 10,0 0,-215" fill="#FFFFFF" stroke="#090D16" strokeWidth={2} />
                            <circle r={24} fill={isCritical ? "#EF4444" : theme.accent} stroke="#FFFFFF" strokeWidth={5} />
                        </g>
                        <text x={300} y={248} textAnchor="middle" fill={isCritical ? "#EF4444" : "#F8FAFC"} fontSize={68} fontWeight={900} fontFamily="JetBrains Mono, monospace">
                            {Math.round(currentPct)}%
                        </text>
                    </svg>
                    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 18, marginTop: 14 }}>
                        <div style={{ background: "rgba(2,6,23,0.55)", border: `2px solid ${theme.secondaryHighlight}`, borderRadius: 16, padding: "18px 20px" }}>
                            <div style={{ fontSize: 18, fontFamily: '"JetBrains Mono", monospace', color: theme.secondaryHighlight, fontWeight: 800 }}>{bp.spec_label}</div>
                            <div style={{ fontSize: 48, fontFamily: '"Bebas Neue", sans-serif', color: "#FFFFFF" }}>{bp.spec_value}</div>
                        </div>
                        <div style={{ background: "rgba(127,29,29,0.3)", border: "2px solid #EF4444", borderRadius: 16, padding: "18px 20px" }}>
                            <div style={{ fontSize: 18, fontFamily: '"JetBrains Mono", monospace', color: "#FCA5A5", fontWeight: 800 }}>{bp.actual_label}</div>
                            <div style={{ fontSize: 48, fontFamily: '"Bebas Neue", sans-serif', color: "#EF4444" }}>{bp.actual_value}</div>
                        </div>
                    </div>
                    <div style={{ marginTop: 22, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                        <span style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 19, color: theme.textMuted }}>{bp.footnote}</span>
                        <ImpactStamp label={bp.status_badge} frame={beatLocalFrame} triggerFrame={16} fps={fps} color="#EF4444" rotateDeg={-3} />
                    </div>
                </div>
            </div>
        );
    }

    // === 2. 単位衝突・回路ショート図解 (unit_mismatch_wires) ===
    if (variant === "unit_mismatch_wires") {
        const flowP = interpolate(beatLocalFrame, [3, 18], [0, 1], { easing: DRAW_EASE, extrapolateLeft: "clamp", extrapolateRight: "clamp" });
        const sparkOn = beatLocalFrame >= 17;
        return (
            <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", alignItems: "center", padding: "305px 54px 0 54px", overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="terminal" />
                {renderHeading()}
                <div style={{ zIndex: 3, width: "100%", background: "#0B1120", border: "3px solid #334155", borderRadius: 24, padding: "34px 28px 40px 28px", opacity: enter, position: "relative" }}>
                    {/* 2系統入力ボックス */}
                    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 36, marginBottom: 22 }}>
                        <div style={{ background: "#0F172A", border: "3px solid #38BDF8", borderRadius: 18, padding: "24px 20px", textAlign: "center" }}>
                            <div style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 19, fontWeight: 900, color: "#38BDF8" }}>SYS A // {bp.spec_label}</div>
                            <div style={{ fontFamily: '"Bebas Neue", sans-serif', fontSize: 66, color: "#FFFFFF", marginTop: 6 }}>{bp.spec_value}</div>
                        </div>
                        <div style={{ background: "#0F172A", border: "3px solid #F59E0B", borderRadius: 18, padding: "24px 20px", textAlign: "center" }}>
                            <div style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 19, fontWeight: 900, color: "#F59E0B" }}>SYS B // {bp.actual_label}</div>
                            <div style={{ fontFamily: '"Bebas Neue", sans-serif', fontSize: 66, color: "#FDE047", marginTop: 6 }}>{bp.actual_value}</div>
                        </div>
                    </div>

                    {/* 回路ワイヤー合流＆衝突スパーク SVG */}
                    <svg width="100%" viewBox="0 0 900 240" style={{ display: "block" }}>
                        <path d="M 210,10 L 210,105 L 430,105" fill="none" stroke="#38BDF8" strokeWidth={10} strokeDasharray={360} strokeDashoffset={(1 - flowP) * 360} />
                        <path d="M 690,10 L 690,105 L 470,105" fill="none" stroke="#F59E0B" strokeWidth={10} strokeDasharray={360} strokeDashoffset={(1 - flowP) * 360} />
                        <circle cx={450} cy={105} r={sparkOn ? 48 : 30} fill={sparkOn ? "#DC2626" : "#1E293B"} stroke="#FFFFFF" strokeWidth={5} />
                        <text x={450} y={120} textAnchor="middle" fill="#FFFFFF" fontSize={44} fontWeight={900}>
                            {sparkOn ? "⚡" : "?"}
                        </text>
                        {sparkOn && (
                            <g stroke="#FEF08A" strokeWidth={5} strokeLinecap="round" opacity={blinkOn ? 1 : 0.45}>
                                <line x1={380} y1={52} x2={410} y2={76} />
                                <line x1={520} y1={52} x2={490} y2={76} />
                                <line x1={375} y1={155} x2={410} y2={132} />
                                <line x1={525} y1={155} x2={490} y2={132} />
                            </g>
                        )}
                    </svg>

                    <div style={{ background: "#991B1B", border: "3px solid #FCA5A5", borderRadius: 16, padding: "20px 28px", textAlign: "center", transform: `scale(${delayed})`, opacity: delayed }}>
                        <div style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 32, fontWeight: 900, color: "#FFFFFF", letterSpacing: 2 }}>
                            ▲ {bp.status_badge}
                        </div>
                        <div style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 19, color: "#FECACA", marginTop: 6 }}>{bp.footnote}</div>
                    </div>
                </div>
            </div>
        );
    }

    // === 3. 発射カウントダウン＆アボート時計 (countdown_abort_clock) ===
    if (variant === "countdown_abort_clock") {
        const secs = Math.max(0, 37 - Math.floor(beatLocalFrame * 1.4));
        const aborted = secs === 0 || beatLocalFrame >= 20;
        const clockStr = aborted ? "T-00:00:00" : `T-00:00:${String(secs).padStart(2, "0")}`;
        return (
            <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", alignItems: "center", padding: "305px 56px 0 56px", overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="solid_noir" />
                {renderHeading()}
                <div style={{ zIndex: 3, width: "100%", background: "#05070D", border: `5px solid ${aborted ? "#EF4444" : theme.accent}`, borderRadius: 26, padding: "42px 34px", textAlign: "center", boxShadow: aborted ? "0 0 65px rgba(239,68,68,0.45)" : "0 28px 70px rgba(0,0,0,0.8)", opacity: enter }}>
                    <div style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 22, fontWeight: 900, color: aborted ? "#EF4444" : "#38BDF8", letterSpacing: 3, marginBottom: 14 }}>
                        {aborted ? "▲ SEQUENCE ABORTED" : "MISSION CLOCK // LIVE"}
                    </div>
                    <div
                        style={{
                            background: "#0B0F19",
                            border: "3px solid #1E293B",
                            borderRadius: 18,
                            padding: "28px 20px",
                            fontFamily: '"JetBrains Mono", monospace',
                            fontSize: 102,
                            fontWeight: 900,
                            letterSpacing: 6,
                            color: aborted ? (blinkOn ? "#EF4444" : "#7F1D1D") : "#FACC15",
                            textShadow: aborted ? "0 0 28px #EF4444" : "0 0 22px rgba(250,204,21,0.5)",
                        }}
                    >
                        {clockStr}
                    </div>
                    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 18, marginTop: 28 }}>
                        <div style={{ background: "#111827", borderRadius: 14, padding: "18px 16px" }}>
                            <div style={{ fontSize: 18, color: "#94A3B8", fontWeight: 800 }}>{bp.spec_label}</div>
                            <div style={{ fontSize: 42, fontFamily: '"Bebas Neue", sans-serif', color: "#FFFFFF" }}>{bp.spec_value}</div>
                        </div>
                        <div style={{ background: "#111827", borderRadius: 14, padding: "18px 16px", border: "2px solid #EF4444" }}>
                            <div style={{ fontSize: 18, color: "#FCA5A5", fontWeight: 800 }}>{bp.actual_label}</div>
                            <div style={{ fontSize: 42, fontFamily: '"Bebas Neue", sans-serif', color: "#EF4444" }}>{bp.actual_value}</div>
                        </div>
                    </div>
                    <div style={{ marginTop: 26, display: "inline-block", background: "#DC2626", color: "#FFFFFF", fontFamily: '"JetBrains Mono", monospace', fontSize: 28, fontWeight: 900, padding: "10px 28px", borderRadius: 10 }}>
                        {bp.status_badge}
                    </div>
                </div>
            </div>
        );
    }

    // === 4. 医療心電図（ECG）＆サバイバルバイタルモニター (ekg_survival_monitor) ===
    if (variant === "ekg_survival_monitor") {
        const waveP = interpolate(beatLocalFrame, [0, 30], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
        const ekgPath =
            "M 0,130 L 90,130 L 115,115 L 132,130 L 155,130 L 175,30 L 198,210 L 220,105 L 240,130 L 360,130 L 385,115 L 402,130 L 425,130 L 445,38 L 468,200 L 490,110 L 510,130 L 650,130 L 680,126 L 880,130";
        return (
            <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", alignItems: "center", padding: "305px 56px 0 56px", overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="terminal" />
                {renderHeading()}
                <div style={{ zIndex: 3, width: "100%", background: "#030A08", border: "4px solid #10B981", borderRadius: 24, padding: "28px 30px 36px 30px", opacity: enter }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
                        <span style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 21, fontWeight: 900, color: "#34D399" }}>
                            BIO-TELEMETRY // SURVIVAL MONITOR
                        </span>
                        <span style={{ color: "#EF4444", fontFamily: '"JetBrains Mono", monospace', fontSize: 24, fontWeight: 900, opacity: blinkOn ? 1 : 0.35 }}>
                            ● {bp.status_badge}
                        </span>
                    </div>
                    <svg width="100%" viewBox="0 0 880 250" style={{ display: "block", background: "rgba(16,185,129,0.06)", borderRadius: 14 }}>
                        <path
                            d={ekgPath}
                            fill="none"
                            stroke={isCritical ? "#EF4444" : "#10B981"}
                            strokeWidth={7}
                            strokeLinecap="round"
                            strokeLinejoin="round"
                            strokeDasharray={1300}
                            strokeDashoffset={(1 - waveP) * 1300}
                        />
                    </svg>
                    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20, marginTop: 24 }}>
                        <div style={{ background: "#071A14", border: "2px solid #10B981", borderRadius: 16, padding: "20px 22px" }}>
                            <div style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 18, color: "#6EE7B7", fontWeight: 800 }}>{bp.spec_label}</div>
                            <div style={{ fontFamily: '"Bebas Neue", sans-serif', fontSize: 58, color: "#FFFFFF" }}>{bp.spec_value}</div>
                        </div>
                        <div style={{ background: "#2A0A0A", border: "2px solid #EF4444", borderRadius: 16, padding: "20px 22px" }}>
                            <div style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 18, color: "#FCA5A5", fontWeight: 800 }}>{bp.actual_label}</div>
                            <div style={{ fontFamily: '"Bebas Neue", sans-serif', fontSize: 58, color: "#EF4444" }}>{bp.actual_value}</div>
                        </div>
                    </div>
                </div>
            </div>
        );
    }

    // === 5. CAD青焼きスキャンライン透視 (blueprint_scan_xray) ===
    if (variant === "blueprint_scan_xray") {
        const scanY = interpolate(beatLocalFrame % 36, [0, 35], [20, 350]);
        return (
            <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", alignItems: "center", padding: "305px 56px 0 56px", overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="grid" />
                {renderHeading()}
                <div style={{ zIndex: 3, width: "100%", background: "#0A2540", border: "4px solid #38BDF8", borderRadius: 22, padding: "28px 30px 34px 30px", boxShadow: "0 30px 80px rgba(0,0,0,0.75)", opacity: enter }}>
                    <svg width="100%" viewBox="0 0 880 380" style={{ display: "block" }}>
                        {/* 幾何学CAD構造ワイヤーフレーム */}
                        <g stroke="#38BDF8" strokeWidth={2.5} fill="none" opacity={0.78}>
                            <rect x={110} y={70} width={660} height={220} rx={12} />
                            <line x1={110} y1={70} x2={770} y2={290} strokeDasharray="8 6" />
                            <line x1={770} y1={70} x2={110} y2={290} strokeDasharray="8 6" />
                            <circle cx={440} cy={180} r={88} />
                            <circle cx={440} cy={180} r={42} strokeDasharray="6 6" />
                            <line x1={60} y1={180} x2={820} y2={180} opacity={0.4} />
                        </g>
                        {/* 弱点・亀裂フォーカス点滅 */}
                        <g transform="translate(440, 180)">
                            <circle r={34} fill="rgba(239,68,68,0.28)" stroke="#EF4444" strokeWidth={4} opacity={blinkOn ? 1 : 0.4} />
                            <path d="M -22,-14 L -4,2 L -16,18 L 16,6 L 2,24" fill="none" stroke="#FEF08A" strokeWidth={5} strokeLinecap="round" />
                        </g>
                        {/* レーザー走査線 */}
                        <line x1={20} y1={scanY} x2={860} y2={scanY} stroke="#38BDF8" strokeWidth={5} />
                    </svg>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: 18 }}>
                        <div style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 24, fontWeight: 900, color: "#BAE6FD" }}>
                            {bp.spec_label}: {bp.spec_value} → <span style={{ color: "#EF4444" }}>{bp.actual_value}</span>
                        </div>
                        <ImpactStamp label={bp.status_badge} frame={beatLocalFrame} triggerFrame={15} fps={fps} color="#EF4444" rotateDeg={-4} />
                    </div>
                </div>
            </div>
        );
    }

    // === 6. 縦長スクロール高度／水深／耐圧計器 (pressure_depth_gauge) ===
    const barFillPct = Math.min(100, currentPct);
    return (
        <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", alignItems: "center", padding: "305px 56px 0 56px", overflow: "hidden" }}>
            <StageBackdrop theme={theme} styleMode="dots" />
            {renderHeading()}
            <div style={{ zIndex: 3, width: "100%", display: "grid", gridTemplateColumns: "230px 1fr", gap: 28, background: theme.cardBg, border: `3px solid ${theme.cardBorder}`, borderRadius: 24, padding: "32px 32px", opacity: enter }}>
                {/* 左：縦長レベル計器 */}
                <div style={{ height: 520, background: "#020617", borderRadius: 18, border: "3px solid #334155", padding: 14, position: "relative", display: "flex", flexDirection: "column", justifyContent: "flex-end", overflow: "hidden" }}>
                    <div
                        style={{
                            width: "100%",
                            height: `${barFillPct}%`,
                            borderRadius: 10,
                            background: isCritical
                                ? "linear-gradient(180deg, #EF4444 0%, #F59E0B 55%, #10B981 100%)"
                                : "linear-gradient(180deg, #38BDF8 0%, #10B981 100%)",
                            boxShadow: isCritical ? "0 0 28px rgba(239,68,68,0.65)" : undefined,
                        }}
                    />
                    {/* 限界点破線 */}
                    <div style={{ position: "absolute", top: "24%", left: 0, right: 0, borderTop: "4px dashed #EF4444" }}>
                        <span style={{ position: "absolute", right: 10, top: -28, fontFamily: '"JetBrains Mono", monospace', fontSize: 16, fontWeight: 900, color: "#FCA5A5" }}>
                            MAX LIMIT
                        </span>
                    </div>
                </div>

                {/* 右：仕様 vs 実測テレメトリ */}
                <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 18 }}>
                    <div style={{ background: "rgba(2,6,23,0.55)", border: `2.5px solid ${theme.secondaryHighlight}`, borderRadius: 18, padding: "22px 24px" }}>
                        <div style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 19, color: theme.secondaryHighlight, fontWeight: 800 }}>{bp.spec_label}</div>
                        <div style={{ fontFamily: '"Bebas Neue", sans-serif', fontSize: 64, color: "#FFFFFF", lineHeight: 1.05 }}>{bp.spec_value}</div>
                    </div>
                    <div style={{ background: "rgba(127,29,29,0.28)", border: "3px solid #EF4444", borderRadius: 18, padding: "22px 24px" }}>
                        <div style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 19, color: "#FCA5A5", fontWeight: 800 }}>{bp.actual_label}</div>
                        <div style={{ fontFamily: '"Bebas Neue", sans-serif', fontSize: 68, color: "#EF4444", lineHeight: 1.05 }}>{bp.actual_value}</div>
                    </div>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                        <span style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 38, fontWeight: 900, color: isCritical ? "#EF4444" : theme.accent }}>
                            {Math.round(currentPct)}%
                        </span>
                        <span style={{ background: "#DC2626", color: "#FFFFFF", fontFamily: '"JetBrains Mono", monospace', fontSize: 22, fontWeight: 900, padding: "8px 18px", borderRadius: 8 }}>
                            {bp.status_badge}
                        </span>
                    </div>
                </div>
            </div>
        </div>
    );
};
