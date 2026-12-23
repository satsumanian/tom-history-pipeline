/**
 * V6 文書・テキスト・証拠UIステージ (document_highlight) — 表現12倍化（全12バリアント）
 * 1.  newspaper_frontpage  : 新聞一面切り抜き＋破れ紙フチ＋12fpsジッター＋赤アンダーライン
 * 2.  cia_redacted         : 黒塗り機密解除ファイル（黒バーが剥がれて機密文字露出＋DECLASSIFIED印）
 * 3.  fine_print_magnifier : 契約書細字＋ガラス虫眼鏡ズーム拡大レンズ
 * 4.  bank_check           : 米国銀行小切手リアル造形＋赤丸囲み
 * 5.  breaking_news_tv     : 赤帯 BREAKING NEWS ニュース速報テレビ画面＋流れるティッカー
 * 6.  smartphone_sms       : ダークモードiOS風SMSチャット（入力中→衝撃返信）
 * 7.  leaked_email         : 社内リークメール画面（ドラッグ選択ハイライト）
 * 8.  search_bar_reveal    : 検索バータイピング＋擬似マウスカーソルクリック＋結果強調
 * 9.  terminal_error_log   : 黒画面ターミナルログ高速スクロール＋FATAL ERROR赤点滅
 * 10. court_verdict_card   : 連邦法廷判決カード（金罫線＋天秤＋強打スタンプ）
 * 11. sticky_note_board    : コルクボード付箋メモ＋画鋲＋手描き赤矢印（12fps揺れ）
 * 12. archival_dossier     : クラシック公文書改良版（1動画最大1回）
 */

import React from "react";
import { interpolate, spring } from "remotion";
import { GeoTheme } from "./themes";
import { GeoBeat } from "./types";
import {
    DRAW_EASE,
    FakeCursor,
    HandDrawnArrow,
    HandDrawnCircle,
    HandDrawnUnderline,
    ImpactStamp,
    jitterOffset,
    jitterRot,
    StageBackdrop,
    stutterFrame,
    TORN_PAPER_CLIP_A,
    TORN_PAPER_CLIP_B,
} from "./VisualFX";

function extractAmountOrNumber(text: string): string {
    const m = text.match(/[$£€]\s?[\d,.]+[MBKmbk]?|\b\d[\d,.]*\s?(?:million|billion|thousand|points|cents|%)\b/i);
    return m ? m[0].toUpperCase() : "VERIFIED";
}

export const DocumentStage: React.FC<{
    beat: GeoBeat;
    theme: GeoTheme;
    beatLocalFrame: number;
    beatDurationFrames: number;
    fps: number;
}> = ({ beat, theme, beatLocalFrame, beatDurationFrames, fps }) => {
    const doc = beat.document || {
        doc_header: "OFFICIAL RECORD",
        doc_year: "",
        quote_before: "",
        highlighted_phrase: beat.display_line || beat.line,
        quote_after: "",
        stamp_label: "VERIFIED",
    };

    const variant = (beat.visual_variant || "newspaper_frontpage").toLowerCase();
    const subtext = beat.visual_subtext || doc.doc_header || "ARCHIVE FILE";
    const header = (doc.doc_header || "OFFICIAL RECORD").toUpperCase();
    const year = doc.doc_year || "";
    const before = (doc.quote_before || "").trim();
    const phrase = (doc.highlighted_phrase || beat.display_line || beat.line || "").trim();
    const after = (doc.quote_after || "").trim();
    const stamp = (doc.stamp_label || "CONFIRMED").toUpperCase();
    const fullQuote = [before, phrase, after].filter(Boolean).join(" ");

    const enter = spring({ frame: beatLocalFrame, fps, config: { damping: 15, stiffness: 150 } });
    const progress = interpolate(beatLocalFrame, [0, Math.max(1, beatDurationFrames)], [0, 1], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
    });
    const markerSweep = interpolate(beatLocalFrame, [9, 23], [0, 100], {
        easing: DRAW_EASE,
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
    });
    const drawP = interpolate(beatLocalFrame, [10, 26], [0, 1], {
        easing: DRAW_EASE,
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
    });

    const sf = stutterFrame(beatLocalFrame, 3);
    const jRot = jitterRot(beatLocalFrame, beat.beat_id, 0.75);
    const jPos = jitterOffset(beatLocalFrame, beat.beat_id, 2.2);

    // === 1. 新聞一面切り抜き (newspaper_frontpage) ===
    if (variant === "newspaper_frontpage") {
        const paperScale = interpolate(enter, [0, 1], [0.88, 1]) * interpolate(progress, [0, 1], [1.0, 1.05]);
        return (
            <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="newsprint" />
                <div
                    style={{
                        position: "absolute",
                        top: 325,
                        left: 62,
                        right: 62,
                        transform: `translate(${jPos.x}px, ${interpolate(enter, [0, 1], [70, 0]) + jPos.y}px) rotate(${-1.4 + jRot}deg) scale(${paperScale})`,
                        opacity: enter,
                    }}
                >
                    <div
                        style={{
                            position: "absolute",
                            inset: 0,
                            transform: "translate(14px, 18px)",
                            background: "rgba(0,0,0,0.48)",
                            clipPath: TORN_PAPER_CLIP_A,
                        }}
                    />
                    <div
                        style={{
                            position: "relative",
                            background: "linear-gradient(170deg, #F2ECE1 0%, #E2D9C8 55%, #D5CBB7 100%)",
                            clipPath: TORN_PAPER_CLIP_A,
                            padding: "46px 52px 62px 52px",
                            color: "#18181B",
                        }}
                    >
                        {/* マストヘッド（新聞題字） */}
                        <div
                            style={{
                                borderTop: "6px solid #18181B",
                                borderBottom: "3px solid #18181B",
                                padding: "12px 0",
                                display: "flex",
                                justifyContent: "space-between",
                                alignItems: "center",
                                marginBottom: 22,
                            }}
                        >
                            <span style={{ fontFamily: '"Courier New", monospace', fontSize: 19, fontWeight: 900, letterSpacing: 1.5 }}>
                                {year ? `VOL. ${year} // SPECIAL EDITION` : "DAILY ARCHIVE DISPATCH"}
                            </span>
                            <span style={{ fontFamily: 'Georgia, serif', fontSize: 22, fontWeight: 900, letterSpacing: 3 }}>
                                THE CHRONICLE
                            </span>
                            <span style={{ fontFamily: '"Courier New", monospace', fontSize: 18, fontWeight: 800 }}>
                                {stamp}
                            </span>
                        </div>

                        {/* 見出し */}
                        <div
                            style={{
                                fontFamily: 'Georgia, "Times New Roman", serif',
                                fontSize: 54,
                                fontWeight: 900,
                                lineHeight: 1.12,
                                textTransform: "uppercase",
                                letterSpacing: -0.5,
                                color: "#09090B",
                                marginBottom: 14,
                            }}
                        >
                            {header}
                        </div>
                        <HandDrawnUnderline progress={drawP} color="#DC2626" width={780} style={{ marginBottom: 26 }} />

                        {/* 2段組記事本文＋重要語ハイライト */}
                        <div style={{ display: "grid", gridTemplateColumns: "1.45fr 0.75fr", gap: 30, alignItems: "start" }}>
                            <div style={{ fontFamily: 'Georgia, serif', fontSize: 38, lineHeight: 1.44, fontWeight: 700, color: "#1C1917" }}>
                                {before && <span>{before} </span>}
                                <span
                                    style={{
                                        backgroundImage: "linear-gradient(90deg, rgba(250,204,21,0.92), rgba(254,240,138,0.95))",
                                        backgroundRepeat: "no-repeat",
                                        backgroundSize: `${markerSweep}% 90%`,
                                        backgroundPosition: "0 72%",
                                        padding: "2px 6px",
                                        fontWeight: 900,
                                    }}
                                >
                                    {phrase}
                                </span>
                                {after && <span> {after}</span>}
                            </div>
                            {/* 右カラムの擬似記事ブロック */}
                            <div style={{ borderLeft: "2px solid #71717A", paddingLeft: 20, opacity: 0.45 }}>
                                <div style={{ fontSize: 16, fontWeight: 900, marginBottom: 12, fontFamily: '"Courier New", monospace' }}>
                                    ARCHIVE CLIP #{beat.beat_id}
                                </div>
                                {[94, 88, 96, 72, 90, 84, 65, 92, 78].map((w, i) => (
                                    <div key={i} style={{ width: `${w}%`, height: 10, background: "#27272A", marginBottom: 12, borderRadius: 2 }} />
                                ))}
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        );
    }

    // === 2. CIA黒塗り機密解除ファイル (cia_redacted) ===
    if (variant === "cia_redacted") {
        // 10フレーム目から黒塗りバーが右へ「シュッ」と剥がれて機密文字が出現！
        const barReveal = interpolate(beatLocalFrame, [10, 25], [0, 100], {
            easing: DRAW_EASE,
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
        });
        return (
            <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="solid_noir" />
                {/* 背面フォルダータブ */}
                <div
                    style={{
                        position: "absolute",
                        top: 300,
                        left: 70,
                        width: 340,
                        height: 62,
                        background: "#C2B296",
                        borderRadius: "14px 18px 0 0",
                        padding: "12px 24px",
                        fontFamily: '"Courier New", monospace',
                        fontSize: 20,
                        fontWeight: 900,
                        color: "#1C1917",
                        letterSpacing: 2,
                        opacity: enter,
                    }}
                >
                    TOP SECRET // {year || "FILE"}
                </div>
                <div
                    style={{
                        position: "absolute",
                        top: 350,
                        left: 70,
                        right: 70,
                        background: "linear-gradient(175deg, #E8DFCE 0%, #D8CCB4 100%)",
                        borderRadius: "0 14px 12px 12px",
                        padding: "46px 52px 66px 52px",
                        boxShadow: "0 36px 84px rgba(0,0,0,0.8)",
                        transform: `scale(${interpolate(enter, [0, 1], [0.9, 1])}) rotate(${0.5 + jRot * 0.4}deg)`,
                        opacity: enter,
                    }}
                >
                    {/* 上部機密バー */}
                    <div
                        style={{
                            display: "flex",
                            justifyContent: "space-between",
                            borderBottom: "3px dashed #292524",
                            paddingBottom: 16,
                            marginBottom: 28,
                            fontFamily: '"Courier New", monospace',
                            color: "#292524",
                            fontWeight: 900,
                        }}
                    >
                        <span style={{ fontSize: 22, letterSpacing: 2 }}>CASE FILE: {header}</span>
                        <span style={{ fontSize: 20, background: "#18181B", color: "#F8FAFC", padding: "3px 12px" }}>
                            EYES ONLY
                        </span>
                    </div>

                    {/* 上の黒塗り検閲行 */}
                    <div style={{ display: "flex", gap: 14, marginBottom: 24, flexWrap: "wrap" }}>
                        <div style={{ width: 220, height: 22, background: "#09090B" }} />
                        <div style={{ width: 340, height: 22, background: "#09090B" }} />
                        <div style={{ width: 160, height: 22, background: "#09090B" }} />
                    </div>

                    {/* メイン機密テキスト：黒バーが右に消えながら文字露出！ */}
                    <div
                        style={{
                            fontFamily: '"Courier New", Consolas, monospace',
                            fontSize: 40,
                            lineHeight: 1.56,
                            fontWeight: 900,
                            color: "#111827",
                        }}
                    >
                        {before && <span>{before} </span>}
                        <span style={{ position: "relative", display: "inline-block", padding: "2px 10px", background: "rgba(239,68,68,0.16)", borderBottom: "4px solid #DC2626" }}>
                            <span style={{ color: "#991B1B" }}>{phrase}</span>
                            <span
                                style={{
                                    position: "absolute",
                                    top: 0,
                                    bottom: 0,
                                    right: 0,
                                    width: `${Math.max(0, 100 - barReveal)}%`,
                                    background: "#09090B",
                                }}
                            />
                        </span>
                        {after && <span> {after}</span>}
                    </div>

                    {/* 下の黒塗り検閲行 */}
                    <div style={{ display: "flex", gap: 16, marginTop: 28 }}>
                        <div style={{ width: 390, height: 22, background: "#09090B" }} />
                        <div style={{ width: 210, height: 22, background: "#09090B" }} />
                    </div>

                    <ImpactStamp
                        label={stamp === "VERIFIED" ? "DECLASSIFIED" : stamp}
                        frame={beatLocalFrame}
                        triggerFrame={20}
                        fps={fps}
                        color="#DC2626"
                        rotateDeg={-9}
                        style={{ position: "absolute", bottom: 26, right: 34 }}
                    />
                </div>
            </div>
        );
    }

    // === 3. 契約書細字＋虫眼鏡ズーム (fine_print_magnifier) ===
    if (variant === "fine_print_magnifier") {
        const lensX = interpolate(beatLocalFrame, [4, 22], [-180, 0], {
            easing: DRAW_EASE,
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
        });
        const lensScale = spring({ frame: Math.max(0, beatLocalFrame - 5), fps, config: { damping: 14, stiffness: 155 } });
        const finePrintWall =
            "SECTION 14.2 TERMS AND CONDITIONS — ALL PARTICIPANTS AGREE TO BINDING PROMOTIONAL RULES, SHIPPING SCHEDULES, EXEMPTIONS, VOID WHERE PROHIBITED BY LAW. REDEMPTION CLAIMS REQUIRE OFFICIAL CATALOG VERIFICATION AND APPLICABLE PROCESSING FEES. ";
        return (
            <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="dots" />
                {/* 背面：びっしり細かい規約契約書 */}
                <div
                    style={{
                        position: "absolute",
                        top: 320,
                        left: 72,
                        right: 72,
                        height: 820,
                        background: "#F8FAFC",
                        borderRadius: 12,
                        padding: "36px 40px",
                        boxShadow: "0 30px 70px rgba(0,0,0,0.7)",
                        opacity: enter,
                        overflow: "hidden",
                    }}
                >
                    <div
                        style={{
                            borderBottom: "3px solid #0F172A",
                            paddingBottom: 14,
                            marginBottom: 18,
                            display: "flex",
                            justifyContent: "space-between",
                            color: "#0F172A",
                            fontFamily: '"Courier New", monospace',
                            fontWeight: 900,
                            fontSize: 22,
                        }}
                    >
                        <span>{header}</span>
                        <span>{year || "FINE PRINT"}</span>
                    </div>
                    <div
                        style={{
                            fontFamily: 'Georgia, serif',
                            fontSize: 19,
                            lineHeight: 1.55,
                            color: "#94A3B8",
                            opacity: 0.65,
                        }}
                    >
                        {finePrintWall.repeat(6)}
                    </div>
                </div>

                {/* 前面：拡大された虫眼鏡レンズカード（細字の罠をドアップで暴く！） */}
                <div
                    style={{
                        position: "absolute",
                        top: 525,
                        left: 56,
                        right: 56,
                        transform: `translateX(${lensX}px) scale(${interpolate(lensScale, [0, 1], [0.76, 1])})`,
                        opacity: lensScale,
                        zIndex: 8,
                    }}
                >
                    <div
                        style={{
                            background: "linear-gradient(160deg, #FFFFFF 0%, #FEF9C3 100%)",
                            border: `10px solid #1E293B`,
                            borderRadius: 36,
                            padding: "42px 46px",
                            boxShadow: "0 34px 90px rgba(0,0,0,0.82), inset 0 0 0 4px rgba(56,189,248,0.45)",
                            position: "relative",
                        }}
                    >
                        <div
                            style={{
                                position: "absolute",
                                top: -22,
                                left: 42,
                                background: theme.primaryHighlight,
                                color: "#FFFFFF",
                                fontFamily: '"JetBrains Mono", monospace',
                                fontSize: 19,
                                fontWeight: 900,
                                padding: "6px 18px",
                                borderRadius: 999,
                                letterSpacing: 1.8,
                            }}
                        >
                            400% MAGNIFIED CLAUSE
                        </div>
                        <div
                            style={{
                                fontFamily: 'Georgia, "Times New Roman", serif',
                                fontSize: 44,
                                lineHeight: 1.42,
                                color: "#0F172A",
                                fontWeight: 800,
                            }}
                        >
                            {before && <span>{before} </span>}
                            <span
                                style={{
                                    backgroundImage: "linear-gradient(90deg, rgba(250,204,21,0.95), rgba(253,224,71,0.95))",
                                    backgroundRepeat: "no-repeat",
                                    backgroundSize: `${markerSweep}% 90%`,
                                    backgroundPosition: "0 72%",
                                    padding: "2px 8px",
                                    fontWeight: 900,
                                }}
                            >
                                {phrase}
                            </span>
                            {after && <span> {after}</span>}
                        </div>
                        <ImpactStamp
                            label={stamp}
                            frame={beatLocalFrame}
                            triggerFrame={19}
                            fps={fps}
                            color="#DC2626"
                            rotateDeg={-7}
                            style={{ position: "absolute", bottom: -26, right: 36, background: "#FEF2F2" }}
                        />
                    </div>
                </div>
            </div>
        );
    }

    // === 4. 銀行小切手リアル造形 (bank_check) ===
    if (variant === "bank_check") {
        const amountStr = extractAmountOrNumber(fullQuote + " " + beat.line);
        return (
            <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="solid_noir" />
                <div
                    style={{
                        position: "absolute",
                        top: 390,
                        left: 52,
                        right: 52,
                        transform: `translateY(${interpolate(enter, [0, 1], [65, 0])}px) rotate(${-1.5 + jRot * 0.4}deg) scale(${interpolate(progress, [0, 1], [0.98, 1.04])})`,
                        opacity: enter,
                    }}
                >
                    <div
                        style={{
                            background: "linear-gradient(155deg, #ECFDF5 0%, #D1FAE5 48%, #E2E8F0 100%)",
                            border: "5px solid #065F46",
                            borderRadius: 14,
                            padding: "36px 42px 44px 42px",
                            boxShadow: "0 36px 85px rgba(0,0,0,0.8)",
                            color: "#064E3B",
                            position: "relative",
                        }}
                    >
                        {/* 上部銀行ヘッダー */}
                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 28 }}>
                            <div>
                                <div style={{ fontFamily: '"Montserrat", sans-serif', fontSize: 28, fontWeight: 900, letterSpacing: 1.5 }}>
                                    {header}
                                </div>
                                <div style={{ fontFamily: '"Courier New", monospace', fontSize: 18, fontWeight: 700, opacity: 0.75 }}>
                                    {subtext}
                                </div>
                            </div>
                            <div style={{ textAlign: "right", fontFamily: '"Courier New", monospace' }}>
                                <div style={{ fontSize: 26, fontWeight: 900 }}>NO. {1040 + beat.beat_id * 17}</div>
                                <div style={{ fontSize: 20, fontWeight: 700, borderBottom: "2px solid #065F46", paddingBottom: 2 }}>
                                    DATE: {year || "OFFICIAL"}
                                </div>
                            </div>
                        </div>

                        {/* PAY TO & 金額ボックス */}
                        <div style={{ display: "flex", alignItems: "center", gap: 20, marginBottom: 26 }}>
                            <div style={{ flex: 1, borderBottom: "3px solid #065F46", paddingBottom: 10 }}>
                                <div style={{ fontSize: 15, fontWeight: 900, letterSpacing: 1.4, opacity: 0.7 }}>PAY TO THE ORDER OF</div>
                                <div style={{ fontFamily: 'Georgia, serif', fontSize: 34, fontWeight: 900, color: "#0F172A", marginTop: 4 }}>
                                    {phrase}
                                </div>
                            </div>
                            <div
                                style={{
                                    position: "relative",
                                    background: "#FFFFFF",
                                    border: "4px solid #065F46",
                                    borderRadius: 10,
                                    padding: "14px 22px",
                                    minWidth: 230,
                                    textAlign: "center",
                                }}
                            >
                                <div style={{ fontFamily: '"Courier New", monospace', fontSize: 32, fontWeight: 900, color: "#0F172A" }}>
                                    {amountStr}
                                </div>
                                <HandDrawnCircle
                                    progress={drawP}
                                    color="#DC2626"
                                    width={280}
                                    height={112}
                                    style={{ position: "absolute", top: -22, left: -24 }}
                                />
                            </div>
                        </div>

                        {/* 摘要欄 */}
                        <div style={{ borderBottom: "2px solid #065F46", paddingBottom: 14, marginBottom: 28, fontFamily: 'Georgia, serif', fontSize: 28, fontWeight: 700, color: "#1E293B" }}>
                            {fullQuote}
                        </div>

                        {/* 下部 MICR 口座番号バー */}
                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end" }}>
                            <div style={{ fontFamily: '"Courier New", monospace', fontSize: 22, fontWeight: 900, letterSpacing: 3.5, opacity: 0.78 }}>
                                ⑆021000021⑆ 0084920194⑈ {1040 + beat.beat_id}
                            </div>
                            <div style={{ borderTop: "2px solid #065F46", paddingTop: 6, width: 240, textAlign: "center", fontFamily: 'Georgia, italic, serif', fontSize: 22, fontStyle: "italic", fontWeight: 700 }}>
                                Authorized Signer
                            </div>
                        </div>

                        <ImpactStamp
                            label={stamp}
                            frame={beatLocalFrame}
                            triggerFrame={19}
                            fps={fps}
                            color="#DC2626"
                            rotateDeg={-12}
                            style={{ position: "absolute", top: 24, right: 240 }}
                        />
                    </div>
                </div>
            </div>
        );
    }

    // === 5. テレビニュース速報画面 (breaking_news_tv) ===
    if (variant === "breaking_news_tv") {
        const tickerX = -(beatLocalFrame * 7) % 1400;
        const liveBlink = Math.floor(beatLocalFrame / 10) % 2 === 0;
        return (
            <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="solid_noir" />
                <div
                    style={{
                        position: "absolute",
                        top: 345,
                        left: 52,
                        right: 52,
                        borderRadius: 18,
                        overflow: "hidden",
                        border: "4px solid #EF4444",
                        background: "linear-gradient(180deg, #0F172A 0%, #1E293B 100%)",
                        boxShadow: "0 34px 80px rgba(239,68,68,0.32)",
                        transform: `scale(${interpolate(enter, [0, 1], [0.9, 1])})`,
                        opacity: enter,
                    }}
                >
                    {/* 上部 赤 BREAKING NEWS バー */}
                    <div
                        style={{
                            background: "linear-gradient(90deg, #B91C1C 0%, #DC2626 55%, #991B1B 100%)",
                            padding: "18px 28px",
                            display: "flex",
                            justifyContent: "space-between",
                            alignItems: "center",
                        }}
                    >
                        <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
                            <div
                                style={{
                                    width: 18,
                                    height: 18,
                                    borderRadius: 999,
                                    background: "#FFFFFF",
                                    opacity: liveBlink ? 1 : 0.25,
                                }}
                            />
                            <span style={{ fontFamily: '"Anton", "Montserrat", sans-serif', fontSize: 38, letterSpacing: 2.5, color: "#FFFFFF" }}>
                                BREAKING NEWS
                            </span>
                        </div>
                        <span
                            style={{
                                background: "#090D16",
                                color: "#FDE047",
                                fontFamily: '"JetBrains Mono", monospace',
                                fontSize: 22,
                                fontWeight: 900,
                                padding: "6px 16px",
                                borderRadius: 6,
                            }}
                        >
                            {year || "LIVE"}
                        </span>
                    </div>

                    {/* 中央メイン見出しエリア */}
                    <div style={{ padding: "44px 42px 48px 42px" }}>
                        <div
                            style={{
                                color: "#38BDF8",
                                fontFamily: '"JetBrains Mono", monospace',
                                fontSize: 22,
                                fontWeight: 800,
                                letterSpacing: 2,
                                marginBottom: 18,
                                textTransform: "uppercase",
                            }}
                        >
                            {header} // {subtext}
                        </div>
                        <div
                            style={{
                                fontFamily: '"Montserrat", sans-serif',
                                fontSize: 48,
                                fontWeight: 900,
                                lineHeight: 1.28,
                                color: "#FFFFFF",
                            }}
                        >
                            {before && <span>{before} </span>}
                            <span
                                style={{
                                    background: "#EF4444",
                                    color: "#FFFFFF",
                                    padding: "2px 12px",
                                    borderRadius: 6,
                                }}
                            >
                                {phrase}
                            </span>
                            {after && <span> {after}</span>}
                        </div>
                    </div>

                    {/* 下部スクロールティッカー帯 */}
                    <div
                        style={{
                            background: "#FACC15",
                            color: "#090D16",
                            padding: "14px 0",
                            overflow: "hidden",
                            whiteSpace: "nowrap",
                            fontFamily: '"JetBrains Mono", monospace',
                            fontSize: 22,
                            fontWeight: 900,
                            letterSpacing: 1.4,
                        }}
                    >
                        <div style={{ transform: `translateX(${tickerX}px)` }}>
                            {` +++ ${stamp} +++ ${header} +++ ${fullQuote.toUpperCase()} `.repeat(4)}
                        </div>
                    </div>
                </div>
            </div>
        );
    }

    // === 6. スマホSMS／チャット画面 (smartphone_sms) ===
    if (variant === "smartphone_sms") {
        const msg1Pop = spring({ frame: Math.max(0, beatLocalFrame - 4), fps, config: { damping: 14, stiffness: 180 } });
        const msg2Pop = spring({ frame: Math.max(0, beatLocalFrame - 16), fps, config: { damping: 13, stiffness: 190 } });
        const showTyping = beatLocalFrame >= 8 && beatLocalFrame < 16;
        return (
            <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="dots" />
                {/* スマートフォン本体ベゼル */}
                <div
                    style={{
                        position: "absolute",
                        top: 300,
                        left: 110,
                        right: 110,
                        background: "#0B1120",
                        border: "8px solid #334155",
                        borderRadius: 48,
                        padding: "28px 32px 44px 32px",
                        boxShadow: "0 38px 90px rgba(0,0,0,0.85)",
                        transform: `translateY(${interpolate(enter, [0, 1], [80, 0])}px)`,
                        opacity: enter,
                    }}
                >
                    {/* ノッチ＋連絡先ヘッダー */}
                    <div style={{ width: 140, height: 18, background: "#020617", borderRadius: 999, margin: "0 auto 22px auto" }} />
                    <div
                        style={{
                            display: "flex",
                            alignItems: "center",
                            gap: 18,
                            borderBottom: "2px solid rgba(148,163,184,0.2)",
                            paddingBottom: 20,
                            marginBottom: 28,
                        }}
                    >
                        <div
                            style={{
                                width: 64,
                                height: 64,
                                borderRadius: 999,
                                background: theme.primaryHighlight,
                                display: "flex",
                                justifyContent: "center",
                                alignItems: "center",
                                color: "#FFFFFF",
                                fontSize: 30,
                                fontWeight: 900,
                            }}
                        >
                            {header.slice(0, 1)}
                        </div>
                        <div>
                            <div style={{ color: "#F8FAFC", fontSize: 28, fontWeight: 900 }}>{header}</div>
                            <div style={{ color: "#38BDF8", fontSize: 18, fontWeight: 700, fontFamily: '"JetBrains Mono", monospace' }}>
                                {subtext} • {year || "DIRECT MSG"}
                            </div>
                        </div>
                    </div>

                    {/* バブル1（左側・受信） */}
                    <div
                        style={{
                            alignSelf: "flex-start",
                            maxWidth: "86%",
                            background: "#1E293B",
                            color: "#E2E8F0",
                            borderRadius: "24px 24px 24px 6px",
                            padding: "22px 28px",
                            fontSize: 32,
                            fontWeight: 700,
                            lineHeight: 1.38,
                            marginBottom: 22,
                            transform: `scale(${msg1Pop})`,
                            transformOrigin: "left bottom",
                            opacity: msg1Pop,
                        }}
                    >
                        {before || `URGENT UPDATE (${year || "FILE"}):`}
                    </div>

                    {/* 入力中ドット or バブル2（右側・衝撃の核心メッセージ） */}
                    {showTyping ? (
                        <div
                            style={{
                                marginLeft: "auto",
                                width: 130,
                                background: "#2563EB",
                                borderRadius: 24,
                                padding: "18px 24px",
                                display: "flex",
                                justifyContent: "space-around",
                            }}
                        >
                            {[0, 1, 2].map((d) => (
                                <div
                                    key={d}
                                    style={{
                                        width: 14,
                                        height: 14,
                                        borderRadius: 999,
                                        background: "#FFFFFF",
                                        opacity: 0.4 + 0.6 * Math.abs(Math.sin((beatLocalFrame + d * 3) * 0.45)),
                                    }}
                                />
                            ))}
                        </div>
                    ) : (
                        <div
                            style={{
                                marginLeft: "auto",
                                maxWidth: "88%",
                                background: `linear-gradient(135deg, ${theme.primaryHighlight} 0%, #B91C1C 100%)`,
                                color: "#FFFFFF",
                                borderRadius: "24px 24px 6px 24px",
                                padding: "26px 30px",
                                fontSize: 38,
                                fontWeight: 900,
                                lineHeight: 1.32,
                                boxShadow: "0 16px 36px rgba(239,68,68,0.4)",
                                transform: `scale(${msg2Pop})`,
                                transformOrigin: "right bottom",
                                opacity: msg2Pop,
                            }}
                        >
                            “{phrase}”
                            {after && <div style={{ fontSize: 24, fontWeight: 700, opacity: 0.88, marginTop: 10 }}>{after}</div>}
                        </div>
                    )}

                    <div style={{ textAlign: "right", color: "#94A3B8", fontSize: 18, fontWeight: 700, marginTop: 14 }}>
                        READ • {stamp}
                    </div>
                </div>
            </div>
        );
    }

    // === 7. 社内リークメール画面 (leaked_email) ===
    if (variant === "leaked_email") {
        const cursorX = interpolate(beatLocalFrame, [4, 15], [760, 420], { easing: DRAW_EASE, extrapolateLeft: "clamp", extrapolateRight: "clamp" });
        const cursorY = interpolate(beatLocalFrame, [4, 15], [880, 720], { easing: DRAW_EASE, extrapolateLeft: "clamp", extrapolateRight: "clamp" });
        const clickP = interpolate(beatLocalFrame, [15, 25], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
        return (
            <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="grid" />
                <div
                    style={{
                        position: "absolute",
                        top: 325,
                        left: 58,
                        right: 58,
                        background: "#0F172A",
                        border: "3px solid #475569",
                        borderRadius: 18,
                        overflow: "hidden",
                        boxShadow: "0 36px 84px rgba(0,0,0,0.8)",
                        transform: `scale(${interpolate(enter, [0, 1], [0.92, 1])})`,
                        opacity: enter,
                    }}
                >
                    {/* ウィンドウタイトルバー */}
                    <div
                        style={{
                            background: "#1E293B",
                            padding: "16px 24px",
                            display: "flex",
                            justifyContent: "space-between",
                            alignItems: "center",
                        }}
                    >
                        <div style={{ display: "flex", gap: 10 }}>
                            <div style={{ width: 16, height: 16, borderRadius: 999, background: "#EF4444" }} />
                            <div style={{ width: 16, height: 16, borderRadius: 999, background: "#FACC15" }} />
                            <div style={{ width: 16, height: 16, borderRadius: 999, background: "#22C55E" }} />
                        </div>
                        <span style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 18, fontWeight: 800, color: "#94A3B8" }}>
                            INBOX // {subtext}
                        </span>
                        <span style={{ background: "#DC2626", color: "#FFFFFF", fontSize: 16, fontWeight: 900, padding: "4px 12px", borderRadius: 6 }}>
                            {stamp}
                        </span>
                    </div>

                    {/* メールメタデータ */}
                    <div style={{ padding: "24px 36px", borderBottom: "2px solid #334155", fontFamily: '"JetBrains Mono", monospace', fontSize: 21, color: "#CBD5E1", lineHeight: 1.7 }}>
                        <div><span style={{ color: "#64748B" }}>FROM:</span> internal-desk@archive.org</div>
                        <div><span style={{ color: "#64748B" }}>SUBJECT:</span> <strong style={{ color: "#F8FAFC" }}>{header}</strong></div>
                        <div><span style={{ color: "#64748B" }}>DATE:</span> {year || "CONFIDENTIAL MEMO"}</div>
                    </div>

                    {/* 本文＋ドラッグ選択風青ハイライト */}
                    <div style={{ padding: "36px 40px 54px 40px", fontFamily: '"Inter", sans-serif', fontSize: 40, lineHeight: 1.48, color: "#E2E8F0", fontWeight: 700 }}>
                        {before && <span>{before} </span>}
                        <span
                            style={{
                                backgroundImage: "linear-gradient(90deg, rgba(56,189,248,0.88), rgba(37,99,235,0.88))",
                                backgroundRepeat: "no-repeat",
                                backgroundSize: `${markerSweep}% 100%`,
                                padding: "4px 10px",
                                borderRadius: 6,
                                color: "#FFFFFF",
                                fontWeight: 900,
                            }}
                        >
                            {phrase}
                        </span>
                        {after && <span> {after}</span>}
                    </div>
                </div>
                <FakeCursor x={cursorX} y={cursorY} clickProgress={clickP} />
            </div>
        );
    }

    // === 8. ブラウザ検索バー＆結果ハイライト (search_bar_reveal) ===
    if (variant === "search_bar_reveal") {
        const query = subtext || phrase;
        const typedLen = Math.min(query.length, Math.max(1, Math.floor((beatLocalFrame - 1) * 1.9)));
        const typedQuery = query.slice(0, typedLen);
        const resultPop = spring({ frame: Math.max(0, beatLocalFrame - 12), fps, config: { damping: 14, stiffness: 160 } });
        const curX = interpolate(beatLocalFrame, [2, 12], [780, 865], { easing: DRAW_EASE, extrapolateLeft: "clamp", extrapolateRight: "clamp" });
        const curY = interpolate(beatLocalFrame, [2, 12], [580, 412], { easing: DRAW_EASE, extrapolateLeft: "clamp", extrapolateRight: "clamp" });
        const clickP = interpolate(beatLocalFrame, [11, 20], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

        return (
            <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="dots" />
                {/* 検索バー */}
                <div
                    style={{
                        position: "absolute",
                        top: 345,
                        left: 62,
                        right: 62,
                        background: "#FFFFFF",
                        borderRadius: 999,
                        padding: "22px 34px",
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "space-between",
                        boxShadow: "0 24px 60px rgba(0,0,0,0.65)",
                        border: `4px solid ${theme.accent}`,
                        opacity: enter,
                    }}
                >
                    <div style={{ display: "flex", alignItems: "center", gap: 18 }}>
                        <span style={{ fontSize: 34 }}>🔍</span>
                        <span style={{ fontFamily: '"Inter", sans-serif', fontSize: 32, fontWeight: 800, color: "#0F172A" }}>
                            {typedQuery}
                            <span style={{ color: "#2563EB", opacity: beatLocalFrame % 12 < 6 ? 1 : 0 }}>|</span>
                        </span>
                    </div>
                    <div style={{ background: "#2563EB", color: "#FFFFFF", fontSize: 20, fontWeight: 900, padding: "10px 22px", borderRadius: 999 }}>
                        SEARCH
                    </div>
                </div>

                {/* 検索結果カード */}
                <div
                    style={{
                        position: "absolute",
                        top: 485,
                        left: 62,
                        right: 62,
                        background: "#F8FAFC",
                        borderRadius: 24,
                        padding: "40px 44px 50px 44px",
                        boxShadow: "0 34px 80px rgba(0,0,0,0.75)",
                        transform: `translateY(${interpolate(resultPop, [0, 1], [55, 0])}px) scale(${interpolate(resultPop, [0, 1], [0.92, 1])})`,
                        opacity: resultPop,
                    }}
                >
                    <div style={{ color: "#15803D", fontFamily: '"JetBrains Mono", monospace', fontSize: 20, fontWeight: 800, marginBottom: 8 }}>
                        https://archives.verified.org/case/{year || "record"}
                    </div>
                    <div style={{ color: "#1D4ED8", fontSize: 38, fontWeight: 900, marginBottom: 20 }}>
                        {header}
                    </div>
                    <div style={{ fontFamily: '"Inter", sans-serif', fontSize: 38, lineHeight: 1.46, color: "#1E293B", fontWeight: 700 }}>
                        {before && <span>{before} </span>}
                        <span
                            style={{
                                backgroundImage: "linear-gradient(90deg, rgba(250,204,21,0.92), rgba(253,224,71,0.95))",
                                backgroundRepeat: "no-repeat",
                                backgroundSize: `${markerSweep}% 90%`,
                                padding: "2px 8px",
                                fontWeight: 900,
                                color: "#090D16",
                            }}
                        >
                            {phrase}
                        </span>
                        {after && <span> {after}</span>}
                    </div>
                </div>

                <FakeCursor x={curX} y={curY} clickProgress={clickP} />
            </div>
        );
    }

    // === 9. ターミナル／システム異常ログ (terminal_error_log) ===
    if (variant === "terminal_error_log") {
        const blink = Math.floor(beatLocalFrame / 7) % 2 === 0;
        const linesShown = Math.min(5, Math.floor(beatLocalFrame / 3) + 1);
        const logLines = [
            `[SYS_INIT] LOADING MODULE: ${header}`,
            `[CHECK_01] TIMESTAMP=${year || "LIVE"} // VERIFYING INPUT...`,
            `[WARN_02] ${before || "ANOMALY DETECTED IN CORE SPECIFICATION"}`,
            `[CRITICAL] ${subtext}`,
            `[ABORT_03] ${after || "SYSTEM OVERRIDE FAILED"}`,
        ];
        return (
            <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="terminal" />
                <div
                    style={{
                        position: "absolute",
                        top: 325,
                        left: 56,
                        right: 56,
                        background: "#020617",
                        border: "3px solid #10B981",
                        borderRadius: 16,
                        padding: "30px 36px 44px 36px",
                        boxShadow: "0 0 60px rgba(16,185,129,0.22), 0 30px 70px rgba(0,0,0,0.85)",
                        fontFamily: '"JetBrains Mono", "Courier New", monospace',
                        opacity: enter,
                    }}
                >
                    <div style={{ display: "flex", justifyContent: "space-between", borderBottom: "2px solid #065F46", paddingBottom: 14, marginBottom: 22, color: "#34D399", fontSize: 20, fontWeight: 900 }}>
                        <span>&gt;_ FORENSIC_TERMINAL.SH</span>
                        <span>PID:{9000 + beat.beat_id}</span>
                    </div>

                    <div style={{ display: "flex", flexDirection: "column", gap: 14, marginBottom: 30 }}>
                        {logLines.slice(0, linesShown).map((ln, idx) => (
                            <div
                                key={idx}
                                style={{
                                    fontSize: 23,
                                    fontWeight: 700,
                                    color: idx >= 2 ? "#FBBF24" : "#10B981",
                                    lineHeight: 1.35,
                                }}
                            >
                                &gt; {ln}
                            </div>
                        ))}
                    </div>

                    {/* 致命的エラー赤反転ボックス */}
                    <div
                        style={{
                            background: blink ? "#DC2626" : "#991B1B",
                            border: "4px solid #FCA5A5",
                            borderRadius: 12,
                            padding: "26px 30px",
                            color: "#FFFFFF",
                            boxShadow: "0 0 36px rgba(239,68,68,0.55)",
                        }}
                    >
                        <div style={{ fontSize: 20, fontWeight: 900, letterSpacing: 2, color: "#FEF08A", marginBottom: 8 }}>
                            ▲ FATAL EXCEPTION // {stamp}
                        </div>
                        <div style={{ fontSize: 42, fontWeight: 900, lineHeight: 1.24 }}>
                            {phrase}
                        </div>
                    </div>
                </div>
            </div>
        );
    }

    // === 10. 連邦法廷判決カード (court_verdict_card) ===
    if (variant === "court_verdict_card") {
        return (
            <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="solid_noir" />
                <div
                    style={{
                        position: "absolute",
                        top: 325,
                        left: 62,
                        right: 62,
                        background: "linear-gradient(165deg, #0F172A 0%, #1E293B 100%)",
                        border: "4px solid #D4AF37",
                        borderRadius: 18,
                        padding: "44px 48px 66px 48px",
                        boxShadow: "0 36px 90px rgba(0,0,0,0.85), inset 0 0 0 8px rgba(212,175,55,0.12)",
                        transform: `scale(${interpolate(enter, [0, 1], [0.9, 1])})`,
                        opacity: enter,
                    }}
                >
                    <div style={{ textAlign: "center", borderBottom: "2px solid rgba(212,175,55,0.5)", paddingBottom: 22, marginBottom: 30 }}>
                        <div style={{ fontSize: 46, marginBottom: 6 }}>⚖️</div>
                        <div style={{ fontFamily: '"Courier New", monospace', fontSize: 20, fontWeight: 900, letterSpacing: 3, color: "#D4AF37" }}>
                            {subtext} {year ? `// ${year}` : ""}
                        </div>
                        <div style={{ fontFamily: 'Georgia, serif', fontSize: 38, fontWeight: 900, color: "#F8FAFC", marginTop: 8 }}>
                            {header}
                        </div>
                    </div>

                    <div style={{ fontFamily: 'Georgia, "Times New Roman", serif', fontSize: 42, lineHeight: 1.48, color: "#E2E8F0", fontWeight: 700, textAlign: "center" }}>
                        {before && <span>{before} </span>}
                        <span
                            style={{
                                color: "#FDE047",
                                borderBottom: "5px solid #D4AF37",
                                paddingBottom: 4,
                                fontWeight: 900,
                            }}
                        >
                            {phrase}
                        </span>
                        {after && <span> {after}</span>}
                    </div>

                    <ImpactStamp
                        label={stamp}
                        frame={beatLocalFrame}
                        triggerFrame={17}
                        fps={fps}
                        color="#EF4444"
                        rotateDeg={-8}
                        style={{ position: "absolute", bottom: 24, right: 34, background: "rgba(127,29,29,0.35)" }}
                    />
                </div>
            </div>
        );
    }

    // === 11. コルクボード付箋メモ (sticky_note_board) ===
    if (variant === "sticky_note_board") {
        const notePop = spring({ frame: sf, fps, config: { damping: 13, stiffness: 170 } });
        return (
            <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="cork" />
                {/* 補助のピンク付箋（右上にチラ見せ） */}
                <div
                    style={{
                        position: "absolute",
                        top: 300,
                        right: 76,
                        width: 310,
                        background: "#FDA4AF",
                        padding: "24px 26px",
                        transform: `rotate(${4.5 + jRot}deg) scale(${notePop})`,
                        boxShadow: "0 20px 40px rgba(0,0,0,0.5)",
                        color: "#881337",
                        fontFamily: '"Courier New", monospace',
                        fontSize: 22,
                        fontWeight: 900,
                    }}
                >
                    <div style={{ width: 20, height: 20, borderRadius: 999, background: "#DC2626", margin: "-12px auto 12px auto", boxShadow: "0 4px 8px rgba(0,0,0,0.5)" }} />
                    {year || "ALERT"} // {stamp}
                </div>

                {/* 主役の巨大イエロー付箋 */}
                <div
                    style={{
                        position: "absolute",
                        top: 410,
                        left: 84,
                        right: 110,
                        background: "linear-gradient(165deg, #FEF08A 0%, #FDE047 100%)",
                        padding: "48px 50px 60px 50px",
                        boxShadow: "0 34px 70px rgba(0,0,0,0.68)",
                        transform: `translate(${jPos.x}px, ${jPos.y}px) rotate(${-2.5 + jRot}deg) scale(${interpolate(notePop, [0, 1], [0.85, 1])})`,
                        color: "#1C1917",
                    }}
                >
                    {/* 赤画鋲 */}
                    <div
                        style={{
                            position: "absolute",
                            top: -16,
                            left: "50%",
                            transform: "translateX(-50%)",
                            width: 34,
                            height: 34,
                            borderRadius: 999,
                            background: "radial-gradient(circle at 35% 35%, #FCA5A5, #DC2626 70%)",
                            boxShadow: "0 8px 16px rgba(0,0,0,0.6)",
                        }}
                    />
                    <div style={{ fontFamily: '"Courier New", monospace', fontSize: 23, fontWeight: 900, letterSpacing: 1.5, color: "#78350F", marginBottom: 20 }}>
                        NOTE: {header}
                    </div>
                    <div style={{ fontFamily: '"Montserrat", sans-serif', fontSize: 44, lineHeight: 1.38, fontWeight: 900, color: "#09090B" }}>
                        {before && <span>{before} </span>}
                        <span style={{ color: "#B91C1C", textDecoration: "underline", textDecorationThickness: "5px" }}>
                            {phrase}
                        </span>
                        {after && <span> {after}</span>}
                    </div>
                    <HandDrawnArrow
                        progress={drawP}
                        color="#DC2626"
                        width={150}
                        height={115}
                        style={{ position: "absolute", bottom: -34, right: 24 }}
                    />
                </div>
            </div>
        );
    }

    // === 12. クラシック公文書・改良版 (archival_dossier) ===
    return (
        <div
            style={{
                position: "absolute",
                inset: 0,
                display: "flex",
                justifyContent: "center",
                alignItems: "flex-start",
                paddingTop: 380,
                perspective: "1100px",
                overflow: "hidden",
            }}
        >
            <StageBackdrop theme={theme} styleMode="grid" />
            <div
                style={{
                    width: 930,
                    background: "linear-gradient(165deg, #FCF9F2 0%, #EFE6D5 100%)",
                    clipPath: TORN_PAPER_CLIP_B,
                    padding: "46px 54px 62px 54px",
                    boxShadow: "0 36px 80px rgba(0, 0, 0, 0.72)",
                    transform: `rotateX(${interpolate(progress, [0, 1], [10, 4])}deg) rotateZ(${interpolate(progress, [0, 1], [-2.0, -0.6]) + jRot * 0.4}deg) scale(${interpolate(enter, [0, 1], [0.88, 1]) * interpolate(progress, [0, 1], [1.0, 1.05])})`,
                    opacity: enter,
                    position: "relative",
                }}
            >
                <div
                    style={{
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                        borderBottom: "3px solid #292524",
                        paddingBottom: 18,
                        marginBottom: 32,
                    }}
                >
                    <div style={{ fontFamily: '"Courier New", Consolas, monospace', fontSize: 23, fontWeight: 900, letterSpacing: 2.2, color: "#44403C" }}>
                        {header}
                    </div>
                    {year && (
                        <div style={{ background: "#1C1917", color: "#FDE047", fontFamily: '"Courier New", monospace', fontSize: 24, fontWeight: 900, padding: "4px 16px", borderRadius: 4 }}>
                            {year}
                        </div>
                    )}
                </div>

                <div style={{ fontFamily: 'Georgia, "Times New Roman", serif', fontSize: 44, lineHeight: 1.48, color: "#1C1917", fontWeight: 700 }}>
                    {before && <span>{before} </span>}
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
                        {phrase}
                    </span>
                    {after && <span> {after}</span>}
                </div>

                <ImpactStamp
                    label={stamp}
                    frame={beatLocalFrame}
                    triggerFrame={18}
                    fps={fps}
                    color="#DC2626"
                    rotateDeg={-11}
                    style={{ position: "absolute", bottom: 26, right: 38 }}
                />
            </div>
        </div>
    );
};
