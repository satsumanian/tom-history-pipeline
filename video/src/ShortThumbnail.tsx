/**
 * YouTube Shorts 専用カスタムサムネイル自動生成コンポジション (ShortThumbnail)
 * - 1080x1920 (9:16 縦長・YouTube Shorts 公式仕様準拠)
 * - すべての重要文字・矢印・バッジを中央の 2:3 縦安全領域 (Y: 220〜1640px) に凝縮し、
 *   ホーム画面のShorts棚クロップ・チャンネル一覧・検索結果すべてで文字切れゼロ＆高CTRを実現する。
 */

import React from "react";
import { AbsoluteFill, Img, staticFile } from "remotion";
import { GeoShortProps } from "./GeoShort";
import { CaptionFontLoader } from "./MotionCaptions";
import { getTheme } from "./themes";
import { HandDrawnArrow } from "./VisualFX";

function getThumbDisplayFont(fontProfile?: string): string {
    if (fontProfile === "finance") return '"Oswald", "Anton", sans-serif';
    if (fontProfile === "science") return '"Bebas Neue", "Anton", sans-serif';
    return '"Anton", "Montserrat", sans-serif';
}

function isAccentToken(word: string): boolean {
    return /[$£€%?!\d]/.test(word) || /^(NO|ZERO|FREE|BANNED|ILLEGAL|NEVER|FAKE|LOST|SUED|DEADLY|SECRET)$/i.test(word.replace(/[^A-Za-z]/g, ""));
}

export const ShortThumbnail: React.FC<GeoShortProps> = ({ timeline }) => {
    const theme = getTheme(timeline.visual_theme);
    const fontProfile = timeline.font_profile || "geo";
    const displayFont = getThumbDisplayFont(fontProfile);
    const mediaManifest = timeline.media_manifest || [];
    const beats = timeline.beats || [];

    // Beat 1 または最もインパクトの強い実写アーカイブ写真を主役背景に選出
    const openerMediaId = beats[0]?.archive_media_id || "";
    const heroAsset =
        mediaManifest.find((m) => m.media_id === openerMediaId) ||
        mediaManifest[0] ||
        null;

    const hookBadge = (timeline.hook_badge || timeline.title || "UNTOLD TRUE STORY").trim().toUpperCase();
    const hookWords = hookBadge.split(/\s+/).filter(Boolean);
    const seriesBadge = (timeline.series_badge || timeline.channel_display_name || "TRUE CASE").toUpperCase();
    const regionLabel = (timeline.region_label || "").toUpperCase();

    // 下部サブフックはタイトルを簡潔に整形（最大64文字まで切れずに収める）
    const rawTitle = (timeline.title || "").replace(/\s*#shorts\b/gi, "").trim();
    const subPunch = rawTitle.length > 64 ? `${rawTitle.slice(0, 62).trim()}…` : rawTitle;
    const subPunchFontSize = subPunch.length > 44 ? 38 : 44;

    // チャンネル別の強調スタンプ
    const cornerStamp =
        fontProfile === "finance"
            ? "REAL LOOPHOLE"
            : fontProfile === "science"
              ? "FATAL FLAW"
              : "REAL MAP GLITCH";

    return (
        <AbsoluteFill style={{ backgroundColor: theme.bg, overflow: "hidden", fontFamily: '"Montserrat", sans-serif' }}>
            <CaptionFontLoader />

            {/* 全面フルブリード実写背景（わずかに拡大して迫力を最大化） */}
            {heroAsset ? (
                <Img
                    src={staticFile(`media/${heroAsset.filename}`)}
                    style={{
                        position: "absolute",
                        inset: 0,
                        width: "100%",
                        height: "100%",
                        objectFit: "cover",
                        transform: "scale(1.10)",
                    }}
                />
            ) : (
                <div
                    style={{
                        position: "absolute",
                        inset: 0,
                        background: `radial-gradient(circle at 50% 45%, ${theme.bgSecondary} 0%, ${theme.bg} 100%)`,
                    }}
                />
            )}

            {/* 上下の深いシネマティック暗転グラデーション（中央の被写体は鮮明に残す） */}
            <div
                style={{
                    position: "absolute",
                    inset: 0,
                    background:
                        "linear-gradient(180deg, rgba(2,6,23,0.92) 0%, rgba(2,6,23,0.72) 25%, rgba(2,6,23,0.08) 48%, rgba(2,6,23,0.14) 68%, rgba(2,6,23,0.94) 100%)",
                }}
            />

            {/* 外周の引き締めアクセントフレーム */}
            <div
                style={{
                    position: "absolute",
                    inset: 22,
                    border: `4px solid ${theme.accent}66`,
                    borderRadius: 28,
                    pointerEvents: "none",
                }}
            />

            {/* === 上部安全ゾーン（2:3 クロップ内: Y=235px〜）：シリーズ番号＋超巨大フック見出し === */}
            <div
                style={{
                    position: "absolute",
                    top: 235,
                    left: 56,
                    right: 56,
                    display: "flex",
                    flexDirection: "column",
                    alignItems: "center",
                    zIndex: 5,
                }}
            >
                <div
                    style={{
                        display: "inline-flex",
                        alignItems: "center",
                        gap: 14,
                        background: "rgba(2,6,23,0.86)",
                        border: `3px solid ${theme.accent}`,
                        borderRadius: 999,
                        padding: "10px 28px",
                        marginBottom: 26,
                        boxShadow: "0 14px 32px rgba(0,0,0,0.72)",
                    }}
                >
                    <span
                        style={{
                            width: 14,
                            height: 14,
                            borderRadius: 999,
                            background: theme.primaryHighlight,
                        }}
                    />
                    <span
                        style={{
                            fontFamily: '"JetBrains Mono", monospace',
                            fontSize: 26,
                            fontWeight: 900,
                            letterSpacing: 2.2,
                            color: theme.accent,
                        }}
                    >
                        {seriesBadge}
                    </span>
                </div>

                {/* サムネ主役：スマホ親指サイズでも0.3秒で読める極太見出し */}
                <div
                    style={{
                        display: "flex",
                        flexWrap: "wrap",
                        justifyContent: "center",
                        gap: "8px 20px",
                        textAlign: "center",
                        lineHeight: 0.98,
                    }}
                >
                    {hookWords.map((w, idx) => {
                        const isHi = isAccentToken(w) || idx === 0;
                        return (
                            <span
                                key={idx}
                                style={{
                                    fontFamily: displayFont,
                                    fontSize: hookBadge.length > 20 ? 116 : 138,
                                    fontWeight: 900,
                                    letterSpacing: 2,
                                    color: isHi ? "#FDE047" : "#FFFFFF",
                                    WebkitTextStroke: "4px #020617",
                                    paintOrder: "stroke fill",
                                    textShadow: "0 14px 28px rgba(0,0,0,0.92)",
                                }}
                            >
                                {w}
                            </span>
                        );
                    })}
                </div>

                {/* 見出しから写真中央の被写体を指し示す太い手描き矢印 */}
                <div style={{ marginTop: 12, marginLeft: 180 }}>
                    <HandDrawnArrow progress={1} color={theme.primaryHighlight} width={220} height={165} />
                </div>
            </div>

            {/* === 下部安全ゾーン（2:3 クロップ内: bottom=255px〜）：サブ見出し帯＋衝撃スタンプ === */}
            <div
                style={{
                    position: "absolute",
                    bottom: 255,
                    left: 56,
                    right: 56,
                    display: "flex",
                    flexDirection: "column",
                    alignItems: "center",
                    gap: 18,
                    zIndex: 6,
                }}
            >
                {/* 斜めの強打スタンプバッジ */}
                <div
                    style={{
                        alignSelf: "flex-end",
                        marginRight: 16,
                        marginBottom: -10,
                        background: theme.primaryHighlight,
                        color: "#FFFFFF",
                        border: "5px solid #FFFFFF",
                        borderRadius: 12,
                        padding: "10px 26px",
                        fontFamily: '"Anton", "Montserrat", sans-serif',
                        fontSize: 36,
                        letterSpacing: 2.4,
                        transform: "rotate(-4.5deg)",
                        boxShadow: "0 18px 40px rgba(0,0,0,0.78)",
                    }}
                >
                    {cornerStamp}
                </div>

                {/* 下部インパクト帯 */}
                <div
                    style={{
                        width: "100%",
                        background: "rgba(9, 13, 22, 0.90)",
                        borderLeft: `12px solid ${theme.accent}`,
                        borderRight: `4px solid rgba(255,255,255,0.18)`,
                        borderTop: `2px solid rgba(255,255,255,0.14)`,
                        borderBottom: `2px solid rgba(255,255,255,0.14)`,
                        borderRadius: 20,
                        padding: "26px 34px",
                        boxShadow: "0 24px 60px rgba(0,0,0,0.82)",
                    }}
                >
                    {regionLabel && (
                        <div
                            style={{
                                fontFamily: '"JetBrains Mono", monospace',
                                fontSize: 22,
                                fontWeight: 900,
                                letterSpacing: 2.2,
                                color: theme.accent,
                                marginBottom: 8,
                            }}
                        >
                            {regionLabel}
                        </div>
                    )}
                    <div
                        style={{
                            fontFamily: '"Montserrat", sans-serif',
                            fontSize: subPunchFontSize,
                            fontWeight: 900,
                            lineHeight: 1.22,
                            color: "#FFFFFF",
                        }}
                    >
                        {subPunch}
                    </div>
                </div>
            </div>
        </AbsoluteFill>
    );
};
