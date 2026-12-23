/**
 * V6 金融・マネー・チャートステージ (financial_chart) — 表現8倍化（全8バリアント）
 * 1. candlestick_crash   : リアルな緑/赤ローソク足暴落チャート＋最終大陰線赤フラッシュ
 * 2. neon_area_surge     : ネオン発光エリア曲線（急騰）＋ピーク発光マーカー
 * 3. waterfall_cost_bars : ウォーターフォール段階棒グラフ（本来価格→差額矢印→実負担額）
 * 4. donut_share_ring    : アニメーション円グラフ／ドーナツ占有率リング＋中央カウントアップ
 * 5. cash_stack_tower    : $100札束タワー積み上げ比較（視覚メタファー）
 * 6. stock_ticker_tape   : ウォール街LED電光ティッカーボード＋中央損失パネル
 * 7. receipt_itemized    : 感熱紙レシート風コスト明細書（ギザギザ上下端＋赤二重線TOTAL）
 * 8. vault_counter_flip  : 空港ボード風パタパタ数字カウンター (Split-Flap)
 */

import React from "react";
import { Easing, interpolate, spring } from "remotion";
import { GeoTheme } from "./themes";
import { GeoBeat } from "./types";
import { DRAW_EASE, ImpactStamp, StageBackdrop, TORN_PAPER_CLIP_A } from "./VisualFX";

const LINE_EASE = Easing.bezier(0.2, 0.9, 0.25, 1);

function formatCompactMoney(val: string, prefix: string): string {
    const clean = (val || "").trim();
    if (!clean) return "-";
    if (/^[$£€]/.test(clean) || /[A-Za-z%]/.test(clean)) return clean;
    const n = Number(clean.replace(/,/g, ""));
    if (!Number.isFinite(n)) return `${prefix}${clean}`;
    const p = prefix === "$" || prefix === "£" || prefix === "€" ? prefix : "";
    const suf = p ? "" : prefix ? ` ${prefix}` : "";
    if (n >= 1_000_000_000) return `${p}${(n / 1_000_000_000).toFixed(1)}B${suf}`;
    if (n >= 1_000_000) return `${p}${(n / 1_000_000).toFixed(1)}M${suf}`;
    if (n >= 1_000) return `${p}${Math.round(n).toLocaleString()}${suf}`;
    return `${p}${n}${suf}`;
}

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

    const variant = (
        beat.visual_variant ||
        (c.chart_type === "cost_breakdown"
            ? "waterfall_cost_bars"
            : c.chart_type === "spike_line"
              ? "neon_area_surge"
              : "candlestick_crash")
    ).toLowerCase();

    const enter = spring({ frame: beatLocalFrame, fps, config: { damping: 15, stiffness: 150 } });
    const drawP = interpolate(beatLocalFrame, [4, 28], [0, 1], { easing: LINE_EASE, extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    const tagPop = spring({ frame: Math.max(0, beatLocalFrame - 15), fps, config: { damping: 12, stiffness: 210 } });

    const startDisp = formatCompactMoney(c.start_value, c.unit_prefix);
    const peakDisp = formatCompactMoney(c.peak_value, c.unit_prefix);
    const endDisp = formatCompactMoney(c.end_value, c.unit_prefix);
    const pts = c.points && c.points.length >= 2 ? c.points : [24, 48, 76, 94, 55, 18, 7];

    const renderHeading = (text: string) => (
        <div
            style={{
                zIndex: 3,
                fontFamily: '"Oswald", "Anton", sans-serif',
                fontSize: 54,
                fontWeight: 700,
                letterSpacing: 1.8,
                color: theme.accent,
                textTransform: "uppercase",
                textAlign: "center",
                marginBottom: 24,
                opacity: enter,
                transform: `translateY(${interpolate(enter, [0, 1], [-18, 0])}px)`,
            }}
        >
            {text}
        </div>
    );

    // === 1. ローソク足大暴落チャート (candlestick_crash) ===
    if (variant === "candlestick_crash") {
        const candles = pts.map((v, i) => {
            const prev = i === 0 ? Math.max(10, v - 12) : pts[i - 1];
            const open = prev;
            const close = v;
            const hi = Math.min(99, Math.max(open, close) + 7);
            const lo = Math.max(2, Math.min(open, close) - 7);
            return { open, close, hi, lo, up: close >= open };
        });
        const shownCount = Math.max(1, Math.ceil(drawP * candles.length));
        const svgW = 880;
        const svgH = 440;
        const toY = (val: number) => svgH - 36 - (val / 100) * (svgH - 72);
        const crashFlash = drawP > 0.85 && Math.floor(beatLocalFrame / 5) % 2 === 0;

        return (
            <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", alignItems: "center", padding: "305px 58px 0 58px", overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="terminal" />
                {renderHeading(c.headline)}
                <div
                    style={{
                        zIndex: 3,
                        width: "100%",
                        background: "#0B1120",
                        border: `3px solid ${crashFlash ? "#EF4444" : "#334155"}`,
                        borderRadius: 22,
                        padding: "26px 30px 30px 30px",
                        boxShadow: crashFlash ? "0 0 50px rgba(239,68,68,0.45)" : "0 28px 65px rgba(0,0,0,0.65)",
                        opacity: enter,
                    }}
                >
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
                        <span style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 19, fontWeight: 800, color: "#94A3B8" }}>
                            BLOOMBERG-STYLE OHLC // LIVE CANDLES
                        </span>
                        <span style={{ background: "#DC2626", color: "#FFFFFF", fontFamily: '"JetBrains Mono", monospace', fontSize: 21, fontWeight: 900, padding: "6px 16px", borderRadius: 8, transform: `scale(${tagPop})`, opacity: tagPop }}>
                            {c.callout_tag}
                        </span>
                    </div>
                    <svg width="100%" viewBox={`0 0 ${svgW} ${svgH}`} style={{ display: "block" }}>
                        {[20, 45, 70, 90].map((lv) => (
                            <line key={lv} x1={20} y1={toY(lv)} x2={svgW - 20} y2={toY(lv)} stroke="#334155" strokeWidth={1.5} strokeDasharray="6 8" />
                        ))}
                        {candles.slice(0, shownCount).map((cd, i) => {
                            const cx = 65 + (i / Math.max(1, candles.length - 1)) * (svgW - 130);
                            const yTop = toY(Math.max(cd.open, cd.close));
                            const yBot = toY(Math.min(cd.open, cd.close));
                            const bodyH = Math.max(14, yBot - yTop);
                            const col = cd.up ? "#10B981" : "#EF4444";
                            return (
                                <g key={i}>
                                    <line x1={cx} y1={toY(cd.hi)} x2={cx} y2={toY(cd.lo)} stroke={col} strokeWidth={5} />
                                    <rect x={cx - 26} y={yTop} width={52} height={bodyH} rx={5} fill={col} stroke="#020617" strokeWidth={2} />
                                </g>
                            );
                        })}
                    </svg>
                </div>
                <div style={{ zIndex: 3, width: "100%", display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 16, marginTop: 22 }}>
                    {[
                        { l: c.start_label || "OPEN", v: startDisp, col: "#E2E8F0" },
                        { l: c.peak_label || "HIGH", v: peakDisp, col: "#10B981" },
                        { l: c.end_label || "CLOSE", v: endDisp, col: "#EF4444" },
                    ].map((k, idx) => (
                        <div key={idx} style={{ background: "#0F172A", border: `2.5px solid ${idx === 2 ? "#EF4444" : "#334155"}`, borderRadius: 16, padding: "18px 14px", textAlign: "center" }}>
                            <div style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 17, fontWeight: 700, color: "#94A3B8" }}>{k.l}</div>
                            <div style={{ fontFamily: '"Oswald", sans-serif', fontSize: 40, fontWeight: 700, color: k.col, marginTop: 4 }}>{k.v}</div>
                        </div>
                    ))}
                </div>
            </div>
        );
    }

    // === 3. ウォーターフォール段階コスト棒グラフ (waterfall_cost_bars) ===
    if (variant === "waterfall_cost_bars") {
        const bar1H = interpolate(beatLocalFrame, [3, 18], [0, 380], { easing: DRAW_EASE, extrapolateLeft: "clamp", extrapolateRight: "clamp" });
        const bar2H = interpolate(beatLocalFrame, [10, 24], [0, 290], { easing: DRAW_EASE, extrapolateLeft: "clamp", extrapolateRight: "clamp" });
        const bar3H = interpolate(beatLocalFrame, [16, 28], [0, 96], { easing: DRAW_EASE, extrapolateLeft: "clamp", extrapolateRight: "clamp" });
        return (
            <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", alignItems: "center", padding: "305px 58px 0 58px", overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="dots" />
                {renderHeading(c.headline)}
                <div
                    style={{
                        zIndex: 3,
                        width: "100%",
                        background: theme.cardBg,
                        border: `3px solid ${theme.cardBorder}`,
                        borderRadius: 24,
                        padding: "36px 36px 34px 36px",
                        boxShadow: "0 30px 70px rgba(0,0,0,0.65)",
                        opacity: enter,
                    }}
                >
                    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 28, height: 470, alignItems: "end" }}>
                        {/* Bar 1: 本来価格 */}
                        <div style={{ display: "flex", flexDirection: "column", alignItems: "center" }}>
                            <div style={{ fontFamily: '"Oswald", sans-serif', fontSize: 40, fontWeight: 700, color: "#F8FAFC", marginBottom: 10 }}>{startDisp}</div>
                            <div style={{ width: "86%", height: bar1H, borderRadius: "14px 14px 4px 4px", background: `linear-gradient(180deg, ${theme.secondaryHighlight}, #1D4ED8)` }} />
                            <div style={{ marginTop: 14, fontFamily: '"JetBrains Mono", monospace', fontSize: 19, fontWeight: 800, color: theme.textMuted }}>{c.start_label || "NORMAL"}</div>
                        </div>
                        {/* Bar 2: 落差（赤） */}
                        <div style={{ display: "flex", flexDirection: "column", alignItems: "center" }}>
                            <div style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 28, fontWeight: 900, color: "#EF4444", marginBottom: 10 }}>▼ {c.callout_tag}</div>
                            <div style={{ width: "86%", height: bar2H, marginBottom: 96, borderRadius: 12, background: "repeating-linear-gradient(45deg, #DC2626, #DC2626 12px, #991B1B 12px, #991B1B 24px)", border: "3px solid #FCA5A5" }} />
                            <div style={{ marginTop: 14, fontFamily: '"JetBrains Mono", monospace', fontSize: 19, fontWeight: 800, color: "#FCA5A5" }}>DELTA GAP</div>
                        </div>
                        {/* Bar 3: 最終コスト（ハイライト） */}
                        <div style={{ display: "flex", flexDirection: "column", alignItems: "center" }}>
                            <div style={{ fontFamily: '"Oswald", sans-serif', fontSize: 44, fontWeight: 700, color: theme.accent, marginBottom: 10 }}>{endDisp}</div>
                            <div style={{ width: "86%", height: bar3H, borderRadius: "14px 14px 4px 4px", background: theme.accent, boxShadow: `0 0 28px ${theme.accent}77` }} />
                            <div style={{ marginTop: 14, fontFamily: '"JetBrains Mono", monospace', fontSize: 19, fontWeight: 900, color: theme.accent }}>{c.end_label || "ACTUAL"}</div>
                        </div>
                    </div>
                </div>
            </div>
        );
    }

    // === 4. 円グラフ／ドーナツ占有率リング (donut_share_ring) ===
    if (variant === "donut_share_ring") {
        const pctMatch = (c.callout_tag + " " + c.end_value + " " + beat.line).match(/(\d{1,3})\s*%/);
        const targetPct = pctMatch ? Math.max(8, Math.min(99, Number(pctMatch[1]))) : 88;
        const animPct = Math.round(interpolate(drawP, [0, 1], [0, targetPct]));
        const r = 185;
        const circ = 2 * Math.PI * r;
        return (
            <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", alignItems: "center", padding: "305px 58px 0 58px", overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="dots" />
                {renderHeading(c.headline)}
                <div style={{ zIndex: 3, width: "100%", background: theme.cardBg, border: `3px solid ${theme.cardBorder}`, borderRadius: 28, padding: "40px 36px", display: "flex", flexDirection: "column", alignItems: "center", opacity: enter }}>
                    <div style={{ position: "relative", width: 450, height: 450 }}>
                        <svg width={450} height={450} viewBox="0 0 450 450" style={{ transform: "rotate(-90deg)" }}>
                            <circle cx={225} cy={225} r={r} fill="none" stroke="rgba(148,163,184,0.18)" strokeWidth={42} />
                            <circle
                                cx={225}
                                cy={225}
                                r={r}
                                fill="none"
                                stroke={theme.primaryHighlight}
                                strokeWidth={42}
                                strokeLinecap="round"
                                strokeDasharray={circ}
                                strokeDashoffset={circ * (1 - (animPct / 100))}
                            />
                        </svg>
                        <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", justifyContent: "center", alignItems: "center" }}>
                            <div style={{ fontFamily: '"Anton", sans-serif', fontSize: 118, color: theme.accent, lineHeight: 1 }}>{animPct}%</div>
                            <div style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 22, fontWeight: 900, color: theme.textPrimary, marginTop: 6 }}>{c.callout_tag}</div>
                        </div>
                    </div>
                    <div style={{ width: "100%", display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20, marginTop: 28 }}>
                        <div style={{ background: "rgba(2,6,23,0.5)", borderRadius: 14, padding: "16px 20px", textAlign: "center", border: `2px solid ${theme.secondaryHighlight}` }}>
                            <div style={{ fontSize: 18, color: theme.textMuted, fontWeight: 800 }}>{c.start_label || "BEFORE"}</div>
                            <div style={{ fontSize: 38, fontFamily: '"Oswald", sans-serif', color: "#FFFFFF", fontWeight: 700 }}>{startDisp}</div>
                        </div>
                        <div style={{ background: "rgba(2,6,23,0.5)", borderRadius: 14, padding: "16px 20px", textAlign: "center", border: `2px solid ${theme.primaryHighlight}` }}>
                            <div style={{ fontSize: 18, color: theme.textMuted, fontWeight: 800 }}>{c.end_label || "AFTER"}</div>
                            <div style={{ fontSize: 38, fontFamily: '"Oswald", sans-serif', color: theme.primaryHighlight, fontWeight: 700 }}>{endDisp}</div>
                        </div>
                    </div>
                </div>
            </div>
        );
    }

    // === 5. 札束タワー積み上げ比較 (cash_stack_tower) ===
    if (variant === "cash_stack_tower") {
        const tallStacks = Math.min(14, Math.max(1, Math.floor(drawP * 14)));
        const shortStacks = Math.min(3, Math.max(1, Math.floor(drawP * 3)));
        return (
            <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", alignItems: "center", padding: "305px 58px 0 58px", overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="solid_noir" />
                {renderHeading(c.headline)}
                <div style={{ zIndex: 3, width: "100%", background: theme.cardBg, border: `3px solid ${theme.cardBorder}`, borderRadius: 26, padding: "36px 40px 40px 40px", opacity: enter }}>
                    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 40, height: 540, alignItems: "end" }}>
                        {/* 左：巨額札束タワー */}
                        <div style={{ display: "flex", flexDirection: "column", alignItems: "center" }}>
                            <div style={{ fontFamily: '"Anton", sans-serif', fontSize: 52, color: "#22C55E", marginBottom: 14 }}>{startDisp}</div>
                            <div style={{ display: "flex", flexDirection: "column-reverse", gap: 6, width: "84%" }}>
                                {Array.from({ length: tallStacks }).map((_, i) => (
                                    <div
                                        key={i}
                                        style={{
                                            height: 24,
                                            borderRadius: 6,
                                            background: "linear-gradient(90deg, #15803D 0%, #22C55E 45%, #FDE047 50%, #22C55E 55%, #15803D 100%)",
                                            border: "2px solid #86EFAC",
                                            boxShadow: "0 4px 10px rgba(0,0,0,0.45)",
                                        }}
                                    />
                                ))}
                            </div>
                            <div style={{ marginTop: 16, fontFamily: '"JetBrains Mono", monospace', fontSize: 22, fontWeight: 900, color: theme.textPrimary }}>{c.start_label || "FULL VALUE"}</div>
                        </div>

                        {/* 右：低額タワー */}
                        <div style={{ display: "flex", flexDirection: "column", alignItems: "center" }}>
                            <div style={{ fontFamily: '"Anton", sans-serif', fontSize: 52, color: theme.accent, marginBottom: 14 }}>{endDisp}</div>
                            <div style={{ display: "flex", flexDirection: "column-reverse", gap: 6, width: "84%" }}>
                                {Array.from({ length: shortStacks }).map((_, i) => (
                                    <div
                                        key={i}
                                        style={{
                                            height: 24,
                                            borderRadius: 6,
                                            background: "linear-gradient(90deg, #B45309 0%, #F59E0B 45%, #FEF08A 50%, #F59E0B 55%, #B45309 100%)",
                                            border: "2px solid #FDE047",
                                        }}
                                    />
                                ))}
                            </div>
                            <div style={{ marginTop: 16, fontFamily: '"JetBrains Mono", monospace', fontSize: 22, fontWeight: 900, color: theme.accent }}>{c.end_label || "PAID"}</div>
                        </div>
                    </div>
                </div>
            </div>
        );
    }

    // === 6. ウォール街LED電光ティッカーボード (stock_ticker_tape) ===
    if (variant === "stock_ticker_tape") {
        const scrollX = -(beatLocalFrame * 8) % 1400;
        const tickerLine = ` ▲ ${c.start_label} ${startDisp}  //  ▼ ${c.end_label} ${endDisp}  //  ⚡ ${c.callout_tag}  //  `;
        return (
            <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="terminal" />
                {/* 上部LEDティッカー */}
                <div style={{ position: "absolute", top: 315, left: 0, right: 0, background: "#090D16", borderTop: "4px solid #EF4444", borderBottom: "4px solid #EF4444", padding: "16px 0", overflow: "hidden", whiteSpace: "nowrap" }}>
                    <div style={{ transform: `translateX(${scrollX}px)`, fontFamily: '"JetBrains Mono", monospace', fontSize: 28, fontWeight: 900, color: "#4ADE80", letterSpacing: 2 }}>
                        {tickerLine.repeat(4)}
                    </div>
                </div>

                {/* 中央ウォール街パネル */}
                <div
                    style={{
                        position: "absolute",
                        top: 430,
                        left: 60,
                        right: 60,
                        background: "#0B1120",
                        border: `4px solid ${theme.accent}`,
                        borderRadius: 24,
                        padding: "46px 40px",
                        textAlign: "center",
                        boxShadow: "0 34px 80px rgba(0,0,0,0.85)",
                        transform: `scale(${interpolate(enter, [0, 1], [0.9, 1])})`,
                        opacity: enter,
                    }}
                >
                    <div style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 24, fontWeight: 900, color: "#94A3B8", letterSpacing: 2.4 }}>
                        MARKET FLASH // {c.headline}
                    </div>
                    <div style={{ fontFamily: '"Anton", sans-serif', fontSize: 118, color: "#EF4444", lineHeight: 1.05, margin: "20px 0", textShadow: "0 0 36px rgba(239,68,68,0.45)" }}>
                        {endDisp}
                    </div>
                    <div style={{ display: "inline-block", background: "#EF4444", color: "#FFFFFF", fontFamily: '"JetBrains Mono", monospace', fontSize: 28, fontWeight: 900, padding: "10px 28px", borderRadius: 10 }}>
                        {c.callout_tag}
                    </div>
                </div>

                {/* 下部逆方向LEDティッカー */}
                <div style={{ position: "absolute", top: 960, left: 0, right: 0, background: "#090D16", borderTop: "3px solid #334155", borderBottom: "3px solid #334155", padding: "14px 0", overflow: "hidden", whiteSpace: "nowrap" }}>
                    <div style={{ transform: `translateX(${-scrollX - 600}px)`, fontFamily: '"JetBrains Mono", monospace', fontSize: 24, fontWeight: 900, color: "#FACC15", letterSpacing: 2 }}>
                        {tickerLine.repeat(4)}
                    </div>
                </div>
            </div>
        );
    }

    // === 7. 感熱紙レシート風コスト明細書 (receipt_itemized) ===
    if (variant === "receipt_itemized") {
        const items = [
            { k: c.start_label || "ITEM BASE VALUE", v: startDisp },
            { k: c.peak_label || "STANDARD COST", v: peakDisp },
            { k: "ADJUSTMENT / RULE", v: c.callout_tag },
        ];
        return (
            <div style={{ position: "absolute", inset: 0, display: "flex", justifyContent: "center", paddingTop: 315, overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="solid_noir" />
                <div
                    style={{
                        zIndex: 3,
                        width: 780,
                        height: "fit-content",
                        background: "#F8FAFC",
                        clipPath: TORN_PAPER_CLIP_A,
                        padding: "50px 54px 66px 54px",
                        color: "#0F172A",
                        fontFamily: '"Courier New", monospace',
                        boxShadow: "0 36px 80px rgba(0,0,0,0.85)",
                        transform: `translateY(${interpolate(enter, [0, 1], [85, 0])}px) rotate(-1.2deg)`,
                        opacity: enter,
                        position: "relative",
                    }}
                >
                    <div style={{ textAlign: "center", borderBottom: "3px dashed #334155", paddingBottom: 20, marginBottom: 26 }}>
                        <div style={{ fontSize: 34, fontWeight: 900, letterSpacing: 2 }}>OFFICIAL RECEIPT</div>
                        <div style={{ fontSize: 20, fontWeight: 700, color: "#475569", marginTop: 6 }}>{c.headline}</div>
                    </div>
                    <div style={{ display: "flex", flexDirection: "column", gap: 18, marginBottom: 26 }}>
                        {items.map((it, idx) => {
                            const visible = beatLocalFrame >= idx * 5 + 3;
                            return (
                                <div key={idx} style={{ display: "flex", justifyContent: "space-between", fontSize: 26, fontWeight: 800, opacity: visible ? 1 : 0 }}>
                                    <span>{it.k.toUpperCase()}</span>
                                    <span>{it.v}</span>
                                </div>
                            );
                        })}
                    </div>
                    <div style={{ borderTop: "4px double #0F172A", paddingTop: 22, display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
                        <span style={{ fontSize: 34, fontWeight: 900 }}>FINAL TOTAL</span>
                        <span style={{ fontSize: 54, fontWeight: 900, color: "#DC2626" }}>{endDisp}</span>
                    </div>
                    <ImpactStamp label={c.callout_tag} frame={beatLocalFrame} triggerFrame={18} fps={fps} color="#DC2626" rotateDeg={-9} style={{ position: "absolute", bottom: 20, left: 48 }} />
                </div>
            </div>
        );
    }

    // === 8. 機械式パタパタ数字カウンター (vault_counter_flip) ===
    if (variant === "vault_counter_flip") {
        const displayTarget = (endDisp !== "-" ? endDisp : peakDisp).toUpperCase().slice(0, 10);
        const chars = displayTarget.split("");
        const settled = Math.floor(interpolate(beatLocalFrame, [4, 24], [0, chars.length + 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }));
        const spinAlphabet = "0123456789$MK%";
        return (
            <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", alignItems: "center", padding: "330px 52px 0 52px", overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="solid_noir" />
                {renderHeading(c.headline)}
                <div
                    style={{
                        zIndex: 3,
                        width: "100%",
                        background: "#111827",
                        border: "5px solid #374151",
                        borderRadius: 24,
                        padding: "46px 26px",
                        boxShadow: "0 36px 85px rgba(0,0,0,0.85)",
                        opacity: enter,
                    }}
                >
                    <div style={{ display: "flex", justifyContent: "center", gap: 10, flexWrap: "nowrap" }}>
                        {chars.map((ch, i) => {
                            const shown = i < settled ? ch : spinAlphabet[(beatLocalFrame * 3 + i * 5) % spinAlphabet.length];
                            return (
                                <div
                                    key={i}
                                    style={{
                                        width: Math.min(98, Math.floor(820 / Math.max(4, chars.length))),
                                        height: 150,
                                        background: "linear-gradient(180deg, #1F2937 0%, #090D16 49%, #000000 50%, #1F2937 51%, #111827 100%)",
                                        border: "2px solid #4B5563",
                                        borderRadius: 12,
                                        display: "flex",
                                        justifyContent: "center",
                                        alignItems: "center",
                                        fontFamily: '"JetBrains Mono", monospace',
                                        fontSize: chars.length > 7 ? 62 : 84,
                                        fontWeight: 900,
                                        color: i < settled ? theme.accent : "#9CA3AF",
                                        boxShadow: "inset 0 0 14px rgba(0,0,0,0.9)",
                                    }}
                                >
                                    {shown}
                                </div>
                            );
                        })}
                    </div>
                    <div style={{ marginTop: 34, display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0 18px" }}>
                        <span style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 22, fontWeight: 800, color: "#9CA3AF" }}>
                            {c.start_label}: {startDisp}
                        </span>
                        <span style={{ background: theme.primaryHighlight, color: "#FFFFFF", fontFamily: '"JetBrains Mono", monospace', fontSize: 24, fontWeight: 900, padding: "8px 20px", borderRadius: 8 }}>
                            {c.callout_tag}
                        </span>
                    </div>
                </div>
            </div>
        );
    }

    // === 2. ネオン発光エリア曲線（急騰）(neon_area_surge) ===
    const lineColor = theme.secondaryHighlight;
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
    const linePath = coords.map(([x, y], i) => `${i === 0 ? "M" : "L"} ${x.toFixed(1)} ${y.toFixed(1)}`).join(" ");
    const areaPath = `${linePath} L ${coords[coords.length - 1][0].toFixed(1)} ${(svgH - padY).toFixed(1)} L ${coords[0][0].toFixed(1)} ${(svgH - padY).toFixed(1)} Z`;
    const lastPt = coords[coords.length - 1];

    return (
        <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", alignItems: "center", padding: "305px 58px 0 58px", overflow: "hidden" }}>
            <StageBackdrop theme={theme} styleMode="grid" />
            {renderHeading(c.headline)}
            <div style={{ zIndex: 3, width: "100%", background: theme.cardBg, border: `3px solid ${theme.cardBorder}`, borderRadius: 24, padding: "28px 32px 32px 32px", boxShadow: "0 28px 65px rgba(0,0,0,0.55)", opacity: enter }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
                    <span style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 20, fontWeight: 700, color: theme.textMuted }}>
                        LIVE LEDGER // SURGE TRAJECTORY
                    </span>
                    <span style={{ background: lineColor, color: "#FFFFFF", fontFamily: '"JetBrains Mono", monospace', fontSize: 20, fontWeight: 800, padding: "6px 16px", borderRadius: 8, transform: `scale(${tagPop})`, opacity: tagPop }}>
                        {c.callout_tag}
                    </span>
                </div>
                <svg width="100%" viewBox={`0 0 ${svgW} ${svgH}`} style={{ display: "block", overflow: "visible" }}>
                    <defs>
                        <linearGradient id="chartFillV6" x1="0" y1="0" x2="0" y2="1">
                            <stop offset="0%" stopColor={lineColor} stopOpacity="0.48" />
                            <stop offset="100%" stopColor={lineColor} stopOpacity="0.02" />
                        </linearGradient>
                        <clipPath id="chartClipV6">
                            <rect x={0} y={0} width={svgW * drawP} height={svgH} />
                        </clipPath>
                    </defs>
                    <g clipPath="url(#chartClipV6)">
                        <path d={areaPath} fill="url(#chartFillV6)" />
                        <path d={linePath} fill="none" stroke={lineColor} strokeWidth={8} strokeLinecap="round" strokeLinejoin="round" />
                        {coords.map(([x, y], i) => (
                            <circle key={i} cx={x} cy={y} r={8} fill={theme.bg} stroke={lineColor} strokeWidth={4.5} />
                        ))}
                    </g>
                    {drawP > 0.88 && (
                        <g transform={`translate(${lastPt[0]}, ${lastPt[1]})`}>
                            <circle r={26} fill={lineColor} opacity={0.32} />
                            <circle r={12} fill={lineColor} stroke="#FFFFFF" strokeWidth={3.5} />
                        </g>
                    )}
                </svg>
            </div>
            <div style={{ zIndex: 3, width: "100%", display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 18, marginTop: 24, opacity: enter }}>
                {[
                    { lbl: c.start_label || "START", val: startDisp, col: theme.textPrimary },
                    { lbl: c.peak_label || "PEAK", val: peakDisp, col: theme.accent },
                    { lbl: c.end_label || "OUTCOME", val: endDisp, col: lineColor },
                ].map((item, idx) => (
                    <div key={idx} style={{ background: theme.cardBg, border: `2.5px solid ${idx === 2 ? lineColor : theme.cardBorder}`, borderRadius: 16, padding: "20px 16px", textAlign: "center" }}>
                        <div style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 18, fontWeight: 700, color: theme.textMuted }}>{item.lbl}</div>
                        <div style={{ fontFamily: '"Oswald", "Anton", sans-serif', fontSize: 40, fontWeight: 700, color: item.col, marginTop: 6 }}>{item.val}</div>
                    </div>
                ))}
            </div>
        </div>
    );
};
