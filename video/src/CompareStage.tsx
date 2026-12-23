/**
 * V6 比較・因果図解・キネティック文字ステージ (scale_compare) — 全10バリアント
 * 1.  kinetic_big_punch    : 紙も枠もゼロの全面キネティック・タイポグラフィ（呼吸＆最強インパクト）
 * 2.  domino_cause_chain   : 3段因果フローチャート（原因→増幅→結果が発光矢印で連鎖点灯）
 * 3.  timeline_rail_scroll : 横スクロール年表レール（時代ノードが次々点灯）
 * 4.  scale_balance_tilt   : 物理的にガタンと傾く天秤（バランススケール）比較
 * 5.  checklist_fail_stamp : 安全チェックリスト（緑✓→緑✓→真っ赤な✗ FAILED衝撃スタンプ）
 * 6.  unit_grid            : 1基準ブロック vs N個高速点灯グリッド
 * 7.  area_bars            : 横幅比率バー比較
 * 8.  versus_cards         : VS 対決カード
 * 9.  timeline_jump        : 2時点ジャンプ比較
 * 10. big_stat             : 巨大カウントアップ数値カード
 */

import React from "react";
import { interpolate, spring } from "remotion";
import { GeoTheme } from "./themes";
import { GeoBeat } from "./types";
import { DRAW_EASE, HandDrawnUnderline, ImpactStamp, StageBackdrop } from "./VisualFX";

export const CompareStage: React.FC<{
    beat: GeoBeat;
    theme: GeoTheme;
    beatLocalFrame: number;
    fps: number;
}> = ({ beat, theme, beatLocalFrame, fps }) => {
    const cmp = beat.compare;
    const variant = (beat.visual_variant || cmp.compare_type || "versus_cards").toLowerCase();

    const enter = spring({ frame: beatLocalFrame, fps, config: { damping: 15, stiffness: 155 } });
    const delayed = spring({ frame: Math.max(0, beatLocalFrame - 10), fps, config: { damping: 14, stiffness: 145 } });
    const drawP = interpolate(beatLocalFrame, [6, 22], [0, 1], { easing: DRAW_EASE, extrapolateLeft: "clamp", extrapolateRight: "clamp" });

    const leftRatio = Math.max(0.08, Math.min(1, cmp.left_ratio || 0.85));
    const rightRatio = Math.max(0.08, Math.min(1, cmp.right_ratio || 0.15));

    const numMatch = (cmp.left_value || "").match(/[\d,]+/);
    const rawNum = numMatch ? Number(numMatch[0].replace(/,/g, "")) : 0;
    const animNum = Math.round(interpolate(enter, [0, 1], [0, rawNum]));

    // === 1. 全面キネティック・タイポグラフィ (kinetic_big_punch — 紙なし呼吸カット) ===
    if (variant === "kinetic_big_punch") {
        const heroWord = (
            cmp.callout_note ||
            (beat.highlight_words && beat.highlight_words.join(" ")) ||
            cmp.left_value ||
            cmp.headline ||
            "WAIT FOR IT"
        ).toUpperCase();
        const subHeadline = (cmp.headline || beat.top_banner || "THE HIDDEN TRUTH").toUpperCase();
        const punchScale = spring({ frame: beatLocalFrame, fps, config: { damping: 12, stiffness: 190 } });
        return (
            <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", justifyContent: "center", alignItems: "center", padding: "0 72px 240px 72px", overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="solid_noir" />
                {/* 背面ラジアルグロー */}
                <div
                    style={{
                        position: "absolute",
                        width: 760,
                        height: 760,
                        borderRadius: 999,
                        background: `radial-gradient(circle, ${theme.primaryHighlight}38 0%, transparent 70%)`,
                        transform: `scale(${interpolate(punchScale, [0, 1], [0.5, 1.15])})`,
                    }}
                />
                <div style={{ zIndex: 3, fontFamily: '"JetBrains Mono", monospace', fontSize: 26, fontWeight: 900, letterSpacing: 4, color: theme.accent, marginBottom: 20, opacity: enter }}>
                    {subHeadline}
                </div>
                <div
                    style={{
                        zIndex: 3,
                        fontFamily: '"Anton", "Oswald", sans-serif',
                        fontSize: heroWord.length > 14 ? 92 : 128,
                        lineHeight: 1.0,
                        color: "#FFFFFF",
                        textAlign: "center",
                        letterSpacing: 2,
                        textShadow: "0 18px 46px rgba(0,0,0,0.85)",
                        transform: `scale(${interpolate(punchScale, [0, 1], [1.35, 1])})`,
                        opacity: punchScale,
                    }}
                >
                    {heroWord}
                </div>
                <HandDrawnUnderline progress={drawP} color={theme.primaryHighlight} width={560} style={{ zIndex: 3, marginTop: 22 }} />
                {cmp.left_value && cmp.right_value && (
                    <div style={{ zIndex: 3, marginTop: 34, fontFamily: '"JetBrains Mono", monospace', fontSize: 26, fontWeight: 900, color: theme.textMuted, opacity: delayed }}>
                        {cmp.left_label}: <span style={{ color: "#FFFFFF" }}>{cmp.left_value}</span>  //  {cmp.right_label}: <span style={{ color: theme.accent }}>{cmp.right_value}</span>
                    </div>
                )}
            </div>
        );
    }

    // === 2. 3段因果フローチャート (domino_cause_chain) ===
    if (variant === "domino_cause_chain") {
        const steps = [
            { num: "01", title: cmp.left_label || "TRIGGER", val: cmp.left_value || cmp.headline, col: theme.secondaryHighlight, delay: 0 },
            { num: "02", title: cmp.right_label || "ESCALATION", val: cmp.right_value || "CRITICAL SHIFT", col: theme.accent, delay: 8 },
            { num: "03", title: "OUTCOME", val: cmp.callout_note || "IRREVERSIBLE FALLOUT", col: theme.primaryHighlight, delay: 16 },
        ];
        return (
            <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", alignItems: "center", padding: "310px 62px 0 62px", overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="dots" />
                <div style={{ zIndex: 3, fontFamily: '"Anton", sans-serif', fontSize: 54, letterSpacing: 1.5, color: theme.accent, textTransform: "uppercase", marginBottom: 28, opacity: enter }}>
                    {cmp.headline || "CHAIN REACTION"}
                </div>
                <div style={{ zIndex: 3, width: "100%", display: "flex", flexDirection: "column", alignItems: "center", gap: 14 }}>
                    {steps.map((st, idx) => {
                        const sp = spring({ frame: Math.max(0, beatLocalFrame - st.delay), fps, config: { damping: 14, stiffness: 170 } });
                        return (
                            <React.Fragment key={idx}>
                                <div
                                    style={{
                                        width: "100%",
                                        background: theme.cardBg,
                                        borderLeft: `12px solid ${st.col}`,
                                        borderRadius: 18,
                                        padding: "26px 32px",
                                        boxShadow: "0 20px 50px rgba(0,0,0,0.55)",
                                        display: "flex",
                                        alignItems: "center",
                                        gap: 24,
                                        transform: `translateY(${interpolate(sp, [0, 1], [40, 0])}px) scale(${interpolate(sp, [0, 1], [0.92, 1])})`,
                                        opacity: sp,
                                    }}
                                >
                                    <div style={{ fontFamily: '"Anton", sans-serif', fontSize: 54, color: st.col, minWidth: 74 }}>{st.num}</div>
                                    <div>
                                        <div style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 19, fontWeight: 900, color: st.col, textTransform: "uppercase" }}>{st.title}</div>
                                        <div style={{ fontSize: 36, fontWeight: 900, color: theme.textPrimary, lineHeight: 1.2, marginTop: 4 }}>{st.val}</div>
                                    </div>
                                </div>
                                {idx < 2 && (
                                    <div style={{ fontSize: 36, fontWeight: 900, color: st.col, opacity: sp }}>▼</div>
                                )}
                            </React.Fragment>
                        );
                    })}
                </div>
            </div>
        );
    }

    // === 3. 横スクロール年表レール (timeline_rail_scroll) ===
    if (variant === "timeline_rail_scroll") {
        const railP = interpolate(beatLocalFrame, [4, 24], [0, 1], { easing: DRAW_EASE, extrapolateLeft: "clamp", extrapolateRight: "clamp" });
        const nodes = [
            { tag: cmp.left_label || "START", body: cmp.left_value || "ORIGIN", col: theme.secondaryHighlight },
            { tag: cmp.right_label || "TURNING POINT", body: cmp.right_value || "CRISIS", col: theme.accent },
            { tag: "IMPACT", body: cmp.callout_note || "HISTORY CHANGED", col: theme.primaryHighlight },
        ];
        return (
            <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", alignItems: "center", padding: "330px 56px 0 56px", overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="grid" />
                <div style={{ zIndex: 3, fontFamily: '"Anton", sans-serif', fontSize: 56, color: theme.accent, textTransform: "uppercase", marginBottom: 42, opacity: enter }}>
                    {cmp.headline || "HISTORICAL TIMELINE"}
                </div>
                <div style={{ zIndex: 3, width: "100%", position: "relative", paddingTop: 28 }}>
                    {/* 水平接続レール */}
                    <div style={{ position: "absolute", top: 68, left: 60, right: 60, height: 10, background: "rgba(148,163,184,0.22)", borderRadius: 999 }}>
                        <div style={{ width: `${railP * 100}%`, height: "100%", background: theme.accent, borderRadius: 999 }} />
                    </div>
                    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 18 }}>
                        {nodes.map((n, i) => {
                            const sp = spring({ frame: Math.max(0, beatLocalFrame - i * 8), fps, config: { damping: 14, stiffness: 165 } });
                            return (
                                <div key={i} style={{ display: "flex", flexDirection: "column", alignItems: "center", opacity: sp, transform: `translateY(${interpolate(sp, [0, 1], [35, 0])}px)` }}>
                                    <div style={{ width: 52, height: 52, borderRadius: 999, background: n.col, border: "6px solid #090D16", boxShadow: `0 0 24px ${n.col}`, marginBottom: 24, zIndex: 4 }} />
                                    <div style={{ width: "100%", minHeight: 280, background: theme.cardBg, border: `3px solid ${n.col}`, borderRadius: 20, padding: "24px 18px", textAlign: "center" }}>
                                        <div style={{ fontFamily: '"Anton", sans-serif', fontSize: 38, color: n.col, marginBottom: 12 }}>{n.tag}</div>
                                        <div style={{ fontSize: 27, fontWeight: 800, color: theme.textPrimary, lineHeight: 1.3 }}>{n.body}</div>
                                    </div>
                                </div>
                            );
                        })}
                    </div>
                </div>
            </div>
        );
    }

    // === 4. 物理傾斜バランス天秤比較 (scale_balance_tilt) ===
    if (variant === "scale_balance_tilt") {
        const tiltDir = leftRatio >= rightRatio ? -1 : 1;
        const tiltDeg = interpolate(enter, [0, 1], [0, tiltDir * 13]);
        return (
            <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", alignItems: "center", padding: "305px 56px 0 56px", overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="solid_noir" />
                <div style={{ zIndex: 3, fontFamily: '"Anton", sans-serif', fontSize: 56, color: theme.accent, textTransform: "uppercase", marginBottom: 16, opacity: enter }}>
                    {cmp.headline || "WEIGHT OF THE DEAL"}
                </div>
                <div style={{ zIndex: 3, width: "100%", position: "relative", height: 610, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center" }}>
                    {/* 天秤の傾斜バー＋左右の重りカード */}
                    <div
                        style={{
                            width: 880,
                            display: "flex",
                            justifyContent: "space-between",
                            alignItems: "flex-end",
                            borderBottom: `12px solid ${theme.accent}`,
                            paddingBottom: 20,
                            transform: `rotate(${tiltDeg}deg)`,
                            transformOrigin: "50% 100%",
                        }}
                    >
                        <div style={{ width: 390, background: theme.cardBg, border: `4px solid ${theme.primaryHighlight}`, borderRadius: 22, padding: "26px 24px", textAlign: "center", transform: `rotate(${-tiltDeg}deg)` }}>
                            <div style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 21, fontWeight: 900, color: theme.primaryHighlight }}>{cmp.left_label}</div>
                            <div style={{ fontFamily: '"Anton", sans-serif', fontSize: 60, color: "#FFFFFF", marginTop: 8 }}>{cmp.left_value}</div>
                        </div>
                        <div style={{ width: 390, background: theme.cardBg, border: `4px solid ${theme.secondaryHighlight}`, borderRadius: 22, padding: "26px 24px", textAlign: "center", transform: `rotate(${-tiltDeg}deg)` }}>
                            <div style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 21, fontWeight: 900, color: theme.secondaryHighlight }}>{cmp.right_label}</div>
                            <div style={{ fontFamily: '"Anton", sans-serif', fontSize: 60, color: "#FFFFFF", marginTop: 8 }}>{cmp.right_value}</div>
                        </div>
                    </div>
                    {/* 支点ピラミッド */}
                    <svg width={180} height={110} viewBox="0 0 180 110">
                        <polygon points="90,4 166,104 14,104" fill={theme.accent} />
                    </svg>
                </div>
                {cmp.callout_note && (
                    <div style={{ zIndex: 3, background: theme.primaryHighlight, color: "#FFFFFF", fontSize: 30, fontWeight: 900, padding: "12px 34px", borderRadius: 999, opacity: delayed }}>
                        {cmp.callout_note.toUpperCase()}
                    </div>
                )}
            </div>
        );
    }

    // === 5. 安全チェックリスト崩壊 (checklist_fail_stamp) ===
    if (variant === "checklist_fail_stamp") {
        const rows = [
            { text: `${cmp.left_label || "CONDITION 1"}: ${cmp.left_value || "SET"}`, ok: true, delay: 2 },
            { text: `${cmp.right_label || "CONDITION 2"}: ${cmp.right_value || "VERIFIED"}`, ok: true, delay: 9 },
            { text: cmp.callout_note || "CRITICAL SAFEGUARD CHECK", ok: false, delay: 16 },
        ];
        return (
            <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", alignItems: "center", padding: "310px 60px 0 60px", overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="terminal" />
                <div style={{ zIndex: 3, fontFamily: '"Anton", sans-serif', fontSize: 56, color: theme.accent, textTransform: "uppercase", marginBottom: 28, opacity: enter }}>
                    {cmp.headline || "SAFETY AUDIT CHECK"}
                </div>
                <div style={{ zIndex: 3, width: "100%", background: "#0B1120", border: "3px solid #334155", borderRadius: 24, padding: "34px 36px 50px 36px", position: "relative" }}>
                    <div style={{ display: "flex", flexDirection: "column", gap: 22 }}>
                        {rows.map((r, i) => {
                            const sp = spring({ frame: Math.max(0, beatLocalFrame - r.delay), fps, config: { damping: 14, stiffness: 175 } });
                            return (
                                <div
                                    key={i}
                                    style={{
                                        display: "flex",
                                        alignItems: "center",
                                        gap: 22,
                                        background: r.ok ? "rgba(16,185,129,0.12)" : "rgba(239,68,68,0.2)",
                                        border: `3px solid ${r.ok ? "#10B981" : "#EF4444"}`,
                                        borderRadius: 16,
                                        padding: "24px 26px",
                                        transform: `translateX(${interpolate(sp, [0, 1], [-50, 0])}px)`,
                                        opacity: sp,
                                    }}
                                >
                                    <div style={{ width: 54, height: 54, borderRadius: 12, background: r.ok ? "#10B981" : "#EF4444", color: "#FFFFFF", display: "flex", justifyContent: "center", alignItems: "center", fontSize: 34, fontWeight: 900, flexShrink: 0 }}>
                                        {r.ok ? "✓" : "✗"}
                                    </div>
                                    <div style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 29, fontWeight: 900, color: "#FFFFFF", lineHeight: 1.25 }}>
                                        {r.text}
                                    </div>
                                </div>
                            );
                        })}
                    </div>
                    <ImpactStamp label="FAILED" frame={beatLocalFrame} triggerFrame={20} fps={fps} color="#EF4444" rotateDeg={-10} style={{ position: "absolute", bottom: 20, right: 36 }} />
                </div>
            </div>
        );
    }

    // === 6〜10. 既存5種（unit_grid / area_bars / versus_cards / timeline_jump / big_stat） ===
    const leftIsLarger = leftRatio >= rightRatio;
    const largerLabel = leftIsLarger ? cmp.left_label : cmp.right_label;
    const largerVal = leftIsLarger ? cmp.left_value : cmp.right_value;
    const smallerLabel = leftIsLarger ? cmp.right_label : cmp.left_label;
    const smallerVal = leftIsLarger ? cmp.right_value : cmp.left_value;
    const totalBlocks = Math.max(6, Math.min(42, cmp.grid_count || 35));
    const litBlocks = Math.min(totalBlocks, Math.max(1, Math.floor(interpolate(beatLocalFrame, [4, 28], [0, totalBlocks], { extrapolateRight: "clamp" }))));
    const legacyMode =
        variant === "unit_grid" || variant === "area_bars" || variant === "timeline_jump" || variant === "big_stat" || variant === "versus_cards"
            ? variant
            : cmp.compare_type;

    return (
        <div
            style={{
                position: "absolute",
                inset: 0,
                display: "flex",
                flexDirection: "column",
                justifyContent: "flex-start",
                alignItems: "center",
                padding: "325px 64px 0 64px",
            }}
        >
            <StageBackdrop theme={theme} styleMode="grid" />
            <div
                style={{
                    zIndex: 2,
                    fontFamily: '"Anton", "Montserrat", sans-serif',
                    fontSize: 56,
                    letterSpacing: 1.5,
                    color: theme.accent,
                    textAlign: "center",
                    textTransform: "uppercase",
                    marginBottom: 34,
                    transform: `translateY(${interpolate(enter, [0, 1], [-24, 0])}px)`,
                    opacity: enter,
                }}
            >
                {cmp.headline || "SCALE COMPARISON"}
            </div>

            {legacyMode === "unit_grid" && (
                <div style={{ zIndex: 2, width: "100%", display: "flex", flexDirection: "column", gap: 24 }}>
                    <div style={{ background: theme.cardBg, border: `3px solid ${theme.secondaryHighlight}`, borderRadius: 20, padding: "22px 30px", display: "flex", justifyContent: "space-between", alignItems: "center", opacity: enter }}>
                        <div style={{ display: "flex", alignItems: "center", gap: 20 }}>
                            <div style={{ width: 44, height: 44, borderRadius: 8, background: theme.secondaryHighlight }} />
                            <div>
                                <div style={{ fontSize: 28, fontWeight: 900, color: theme.textPrimary }}>{smallerLabel}</div>
                                <div style={{ fontSize: 18, fontWeight: 700, color: theme.textMuted }}>1 BASE UNIT</div>
                            </div>
                        </div>
                        <div style={{ fontSize: 40, fontWeight: 900, color: theme.secondaryHighlight, fontFamily: '"Anton", sans-serif' }}>{smallerVal}</div>
                    </div>
                    <div style={{ background: theme.cardBg, border: `3px solid ${theme.primaryHighlight}`, borderRadius: 20, padding: "26px 30px", opacity: delayed }}>
                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginBottom: 20 }}>
                            <span style={{ fontSize: 30, fontWeight: 900, color: theme.textPrimary }}>{largerLabel}</span>
                            <span style={{ fontSize: 44, fontWeight: 900, color: theme.primaryHighlight, fontFamily: '"Anton", sans-serif' }}>{largerVal}</span>
                        </div>
                        <div style={{ display: "grid", gridTemplateColumns: "repeat(7, 1fr)", gap: 12 }}>
                            {Array.from({ length: totalBlocks }).map((_, idx) => (
                                <div
                                    key={idx}
                                    style={{
                                        height: 40,
                                        borderRadius: 8,
                                        background: idx < litBlocks ? theme.primaryHighlight : "rgba(148,163,184,0.14)",
                                    }}
                                />
                            ))}
                        </div>
                    </div>
                </div>
            )}

            {legacyMode === "area_bars" && (
                <div style={{ zIndex: 2, width: "100%", display: "flex", flexDirection: "column", gap: 32 }}>
                    {[
                        { label: cmp.left_label, value: cmp.left_value, ratio: leftRatio, color: theme.primaryHighlight, delay: enter },
                        { label: cmp.right_label, value: cmp.right_value, ratio: rightRatio, color: theme.secondaryHighlight, delay: delayed },
                    ].map((row, i) => (
                        <div key={i} style={{ background: theme.cardBg, border: `3px solid ${row.color}`, borderRadius: 22, padding: "28px 34px", opacity: row.delay }}>
                            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginBottom: 18 }}>
                                <span style={{ fontSize: 32, fontWeight: 900, color: theme.textPrimary }}>{row.label}</span>
                                <span style={{ fontSize: 44, fontWeight: 900, color: row.color, fontFamily: '"Anton", sans-serif' }}>{row.value}</span>
                            </div>
                            <div style={{ width: "100%", height: 34, borderRadius: 17, background: "rgba(148,163,184,0.2)", overflow: "hidden" }}>
                                <div style={{ width: `${Math.max(8, row.ratio * 100 * row.delay)}%`, height: "100%", borderRadius: 17, background: row.color }} />
                            </div>
                        </div>
                    ))}
                </div>
            )}

            {(legacyMode === "versus_cards" || legacyMode === "none") && (
                <div style={{ zIndex: 2, width: "100%", display: "flex", flexDirection: "column", alignItems: "center", gap: 22 }}>
                    <div style={{ width: "100%", background: theme.cardBg, border: `4px solid ${theme.secondaryHighlight}`, borderRadius: 24, padding: "30px 36px", transform: `translateX(${interpolate(enter, [0, 1], [-80, 0])}px)`, opacity: enter }}>
                        <div style={{ fontSize: 26, fontWeight: 800, color: theme.secondaryHighlight, textTransform: "uppercase" }}>{cmp.left_label}</div>
                        <div style={{ fontSize: 64, fontWeight: 900, color: theme.textPrimary, fontFamily: '"Anton", sans-serif', marginTop: 6 }}>{cmp.left_value}</div>
                    </div>
                    <div style={{ width: 78, height: 78, borderRadius: 999, background: theme.accent, color: theme.accentText, display: "flex", justifyContent: "center", alignItems: "center", fontSize: 32, fontWeight: 900, margin: "-12px 0", zIndex: 5, transform: `scale(${delayed})` }}>
                        VS
                    </div>
                    <div style={{ width: "100%", background: theme.cardBg, border: `4px solid ${theme.primaryHighlight}`, borderRadius: 24, padding: "30px 36px", transform: `translateX(${interpolate(delayed, [0, 1], [80, 0])}px)`, opacity: delayed }}>
                        <div style={{ fontSize: 26, fontWeight: 800, color: theme.primaryHighlight, textTransform: "uppercase" }}>{cmp.right_label}</div>
                        <div style={{ fontSize: 64, fontWeight: 900, color: theme.textPrimary, fontFamily: '"Anton", sans-serif', marginTop: 6 }}>{cmp.right_value}</div>
                    </div>
                </div>
            )}

            {legacyMode === "timeline_jump" && (
                <div style={{ zIndex: 2, width: "100%", display: "flex", flexDirection: "column", gap: 32 }}>
                    {[
                        { title: cmp.left_label, val: cmp.left_value, col: theme.secondaryHighlight, anim: enter },
                        { title: cmp.right_label, val: cmp.right_value, col: theme.primaryHighlight, anim: delayed },
                    ].map((node, i) => (
                        <div key={i} style={{ display: "flex", alignItems: "center", gap: 26, background: theme.cardBg, borderLeft: `10px solid ${node.col}`, borderRadius: 18, padding: "28px 34px", opacity: node.anim }}>
                            <div style={{ fontSize: 54, fontWeight: 900, color: node.col, fontFamily: '"Anton", sans-serif', minWidth: 180 }}>{node.title}</div>
                            <div style={{ fontSize: 30, fontWeight: 800, color: theme.textPrimary, lineHeight: 1.3 }}>{node.val}</div>
                        </div>
                    ))}
                </div>
            )}

            {legacyMode === "big_stat" && (
                <div style={{ zIndex: 2, width: "100%", background: theme.cardBg, border: `4px solid ${theme.accent}`, borderRadius: 28, padding: "54px 40px", textAlign: "center", transform: `scale(${interpolate(enter, [0, 1], [0.88, 1])})`, opacity: enter }}>
                    <div style={{ fontSize: 32, fontWeight: 800, color: theme.textMuted, textTransform: "uppercase" }}>{cmp.left_label}</div>
                    <div style={{ fontSize: 112, fontWeight: 900, color: theme.accent, fontFamily: '"Anton", sans-serif', lineHeight: 1.05, margin: "16px 0" }}>
                        {rawNum > 0 ? cmp.left_value.replace(numMatch![0], animNum.toLocaleString()) : cmp.left_value}
                    </div>
                    <div style={{ fontSize: 30, fontWeight: 800, color: theme.textPrimary }}>
                        {cmp.right_label} {cmp.right_value}
                    </div>
                </div>
            )}

            {cmp.callout_note && (
                <div style={{ zIndex: 2, marginTop: 34, background: theme.accent, color: theme.accentText, fontSize: 27, fontWeight: 900, padding: "13px 32px", borderRadius: 999, opacity: delayed, textAlign: "center" }}>
                    {cmp.callout_note.toUpperCase()}
                </div>
            )}
        </div>
    );
};
