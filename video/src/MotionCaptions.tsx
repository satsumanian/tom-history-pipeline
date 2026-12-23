/**
 * V5 マルチチャンネル対応ハイブリッド字幕・成長フックUIエンジン
 * 1. チャンネル別フォントプロファイル (geo: Anton+Montserrat / finance: Oswald+Inter / science: Bebas Neue+Space Grotesk)
 * 2. 0.0秒ネタバレ完全防止：Beat 1 では場所・企業名を隠し「シリーズ図鑑番号＋好奇心フック看板」のみ表示、Beat 2 でアンロック！
 * 3. ループ非破壊の「二択コメント誘導ピル (CommentPromptOverlay)」をラスト約4.5秒に表示し、コメント閲覧中の裏ループ再生を誘発！
 */

import React, { useEffect, useMemo, useState } from "react";
import { continueRender, delayRender, Easing, interpolate, spring } from "remotion";
import { GeoTheme } from "./themes";
import { CaptionStyle, FontProfile, WordTiming } from "./types";

interface CaptionChunk {
    words: WordTiming[];
    start_ms: number;
    end_ms: number;
}

const FONT_STACKS: Record<FontProfile, { display: string; body: string }> = {
    geo: {
        display: '"Anton", "Montserrat", "Arial Black", sans-serif',
        body: '"Montserrat", "Segoe UI", "DejaVu Sans", Arial, sans-serif',
    },
    finance: {
        display: '"Oswald", "Anton", "Arial Black", sans-serif',
        body: '"Inter", "Segoe UI", "DejaVu Sans", Arial, sans-serif',
    },
    science: {
        display: '"Bebas Neue", "Anton", "Arial Black", sans-serif',
        body: '"Space Grotesk", "Segoe UI", "DejaVu Sans", Arial, sans-serif',
    },
};

const SWEEP_EASE = Easing.bezier(0.18, 1, 0.32, 1);

export const CaptionFontLoader: React.FC = () => {
    const [handle] = useState(() => delayRender("Loading fonts"));

    useEffect(() => {
        let settled = false;
        const done = () => {
            if (!settled) {
                settled = true;
                continueRender(handle);
            }
        };
        const timer = setTimeout(done, 2500);
        if (typeof document !== "undefined" && document.fonts) {
            document.fonts.ready.then(done).catch(done);
        } else {
            done();
        }
        return () => clearTimeout(timer);
    }, [handle]);

    return (
        <style>{`
      @import url('https://fonts.googleapis.com/css2?family=Anton&family=Bebas+Neue&family=Inter:wght@700;800;900&family=JetBrains+Mono:wght@700;800&family=Montserrat:wght@700;800;900&family=Oswald:wght@600;700&family=Space+Grotesk:wght@700&display=swap');
    `}</style>
    );
};

function buildCaptionChunks(words: WordTiming[], maxWordsPerChunk = 3): CaptionChunk[] {
    if (!words || words.length === 0) return [];
    const chunks: CaptionChunk[] = [];
    let bucket: WordTiming[] = [];
    let charCount = 0;

    for (let i = 0; i < words.length; i++) {
        const w = words[i];
        const cleanLen = w.word.length;
        const isStrongBreak = /[.!?;:—]$/.test(w.word);
        const isSoftBreak = /[,]$/.test(w.word);

        if (bucket.length > 0 && (bucket.length >= maxWordsPerChunk || charCount + cleanLen > 20)) {
            chunks.push({
                words: bucket,
                start_ms: bucket[0].start_ms,
                end_ms: bucket[bucket.length - 1].end_ms,
            });
            bucket = [];
            charCount = 0;
        }

        bucket.push(w);
        charCount += cleanLen + 1;

        if (isStrongBreak || (isSoftBreak && bucket.length >= 2)) {
            chunks.push({
                words: bucket,
                start_ms: bucket[0].start_ms,
                end_ms: bucket[bucket.length - 1].end_ms,
            });
            bucket = [];
            charCount = 0;
        }
    }

    if (bucket.length > 0) {
        if (bucket.length === 1 && chunks.length > 0 && chunks[chunks.length - 1].words.length <= 2) {
            const prev = chunks[chunks.length - 1];
            prev.words.push(bucket[0]);
            prev.end_ms = bucket[0].end_ms;
        } else {
            chunks.push({
                words: bucket,
                start_ms: bucket[0].start_ms,
                end_ms: bucket[bucket.length - 1].end_ms,
            });
        }
    }
    return chunks;
}

export const TopOverlayHeader: React.FC<{
    hookBadge: string;
    regionLabel: string;
    seriesBadge?: string;
    topBanner: string;
    activeIndex: number;
    hideBanner?: boolean;
    fontProfile?: FontProfile;
    theme: GeoTheme;
    frame: number;
    beatLocalFrame: number;
    fps: number;
}> = ({
    hookBadge,
    regionLabel,
    seriesBadge = "",
    topBanner,
    activeIndex,
    hideBanner = false,
    fontProfile = "geo",
    theme,
    frame,
    beatLocalFrame,
    fps,
}) => {
    const fonts = FONT_STACKS[fontProfile] || FONT_STACKS.geo;
    const isBeatOne = activeIndex === 0;
    const showHook = isBeatOne || frame < Math.round(fps * 2.4);
    const enter = spring({
        frame: showHook ? frame : beatLocalFrame,
        fps,
        config: { damping: 15, stiffness: 195 },
    });

    // 0秒ネタバレ防止：Beat 1 では国名・企業名ピルを隠し、シリーズ図鑑番号だけを表示。Beat 2 でアンロック！
    const showLocationPill = !isBeatOne && Boolean(regionLabel);
    const activeText = hideBanner ? "" : showHook ? hookBadge : topBanner;
    if (!activeText && !showLocationPill && !seriesBadge) return null;

    return (
        <div
            style={{
                position: "absolute",
                top: 78,
                left: 50,
                right: 50,
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                gap: 10,
                pointerEvents: "none",
                zIndex: 12,
            }}
        >
            {/* 上段ピル行：シリーズ図鑑番号（登録トリガー）＋ Beat 2 以降アンロックされる場所/事件ピル */}
            <div style={{ display: "flex", alignItems: "center", justifyContent: "center", gap: 10, flexWrap: "wrap" }}>
                {seriesBadge && (
                    <div
                        style={{
                            background: theme.accent,
                            color: theme.accentText,
                            fontFamily: '"JetBrains Mono", monospace',
                            fontSize: 18,
                            fontWeight: 800,
                            letterSpacing: 1.6,
                            padding: "5px 16px",
                            borderRadius: 999,
                            textTransform: "uppercase",
                            boxShadow: "0 6px 18px rgba(0,0,0,0.45)",
                        }}
                    >
                        {seriesBadge}
                    </div>
                )}

                {showLocationPill && (
                    <div
                        style={{
                            background: "rgba(7, 13, 25, 0.86)",
                            border: `1.5px solid ${theme.secondaryHighlight}`,
                            color: "#F8FAFC",
                            fontFamily: fonts.body,
                            fontSize: 18,
                            fontWeight: 800,
                            letterSpacing: 2.0,
                            padding: "5px 18px",
                            borderRadius: 999,
                            textTransform: "uppercase",
                        }}
                    >
                        {regionLabel}
                    </div>
                )}
            </div>

            {activeText && (
                <div
                    style={{
                        background: showHook ? theme.primaryHighlight : theme.accent,
                        color: showHook ? "#FFFFFF" : theme.accentText,
                        fontFamily: fonts.display,
                        fontSize: showHook ? (fontProfile === "science" ? 60 : 52) : fontProfile === "science" ? 46 : 38,
                        letterSpacing: fontProfile === "science" ? 2.4 : 1.4,
                        lineHeight: 1.06,
                        padding: showHook ? "11px 30px" : "8px 24px",
                        borderRadius: 12,
                        boxShadow: "0 16px 38px rgba(0, 0, 0, 0.62)",
                        textTransform: "uppercase",
                        textAlign: "center",
                        transform: `scale(${interpolate(enter, [0, 1], [showHook ? 0.92 : 0.88, 1])})`,
                        opacity: showHook ? 1 : enter,
                    }}
                >
                    {activeText}
                </div>
            )}
        </div>
    );
};

/** ラスト4.5秒に音声ループを壊さず表示される二択コメント誘導オーバーレイ */
export const CommentPromptOverlay: React.FC<{
    promptText?: string;
    remainingMs: number;
    hide?: boolean;
    theme: GeoTheme;
    fontProfile?: FontProfile;
    fps: number;
}> = ({ promptText, remainingMs, hide = false, theme, fontProfile = "geo", fps }) => {
    const clean = (promptText || "").trim();
    if (!clean || hide || remainingMs > 4600 || remainingMs < 150) return null;

    const fonts = FONT_STACKS[fontProfile] || FONT_STACKS.geo;
    const elapsedFrames = Math.max(0, Math.round(((4600 - remainingMs) / 1000) * fps));
    const pop = spring({
        frame: elapsedFrames,
        fps,
        config: { damping: 14, stiffness: 210 },
    });
    const pulse = 1 + Math.sin(elapsedFrames * 0.25) * 0.025;

    return (
        <div
            style={{
                position: "absolute",
                bottom: 515,
                left: 56,
                right: 136,
                display: "flex",
                justifyContent: "center",
                pointerEvents: "none",
                zIndex: 16,
            }}
        >
            <div
                style={{
                    background: "rgba(7, 13, 25, 0.92)",
                    border: `2.5px solid ${theme.accent}`,
                    borderRadius: 999,
                    padding: "11px 24px",
                    display: "inline-flex",
                    alignItems: "center",
                    gap: 12,
                    boxShadow: "0 14px 34px rgba(0,0,0,0.68)",
                    transform: `translateY(${interpolate(pop, [0, 1], [22, 0])}px) scale(${(pop * pulse).toFixed(3)})`,
                    opacity: pop,
                }}
            >
                <span
                    style={{
                        background: theme.accent,
                        color: theme.accentText,
                        fontFamily: '"JetBrains Mono", monospace',
                        fontSize: 17,
                        fontWeight: 900,
                        padding: "3px 10px",
                        borderRadius: 999,
                    }}
                >
                    COMMENTS
                </span>
                <span
                    style={{
                        color: "#FFFFFF",
                        fontFamily: fonts.body,
                        fontSize: 22,
                        fontWeight: 900,
                        letterSpacing: 0.6,
                        textTransform: "uppercase",
                    }}
                >
                    {clean}
                </span>
            </div>
        </div>
    );
};

export const KineticCaption: React.FC<{
    beatId: number;
    captionStyle?: CaptionStyle;
    fontProfile?: FontProfile;
    wordTimings: WordTiming[];
    fallbackLine: string;
    highlightWords: string[];
    theme: GeoTheme;
    currentMs: number;
    fps: number;
}> = ({
    beatId,
    captionStyle = "lower_focus",
    fontProfile = "geo",
    wordTimings,
    fallbackLine,
    highlightWords,
    theme,
    currentMs,
    fps,
}) => {
    const fonts = FONT_STACKS[fontProfile] || FONT_STACKS.geo;
    const safeWords: WordTiming[] = useMemo(() => {
        if (wordTimings && wordTimings.length > 0) return wordTimings;
        return fallbackLine
            .split(/\s+/)
            .filter(Boolean)
            .map((w) => ({ word: w, start_ms: 0, end_ms: 999999 }));
    }, [wordTimings, fallbackLine]);

    const highlightSet = useMemo(() => {
        const set = new Set<string>();
        for (const item of highlightWords || []) {
            for (const tok of String(item).split(/\s+/)) {
                const c = tok.toLowerCase().replace(/[^a-z0-9]/g, "");
                if (c) set.add(c);
            }
        }
        return set;
    }, [highlightWords]);

    /* === A. クライマックス用：画面中央フルスクリーン・キネティック・スタック === */
    if (captionStyle === "center_impact") {
        const allLines = buildCaptionChunks(safeWords, 3);
        const pages: CaptionChunk[][] = [];
        if (allLines.length <= 4) {
            pages.push(allLines);
        } else {
            for (let i = 0; i < allLines.length; i += 3) {
                pages.push(allLines.slice(i, i + 3));
            }
        }
        let activePageIdx = 0;
        for (let p = 1; p < pages.length; p++) {
            const pageStartMs = pages[p][0]?.start_ms ?? Number.POSITIVE_INFINITY;
            if (currentMs >= pageStartMs - 55) {
                activePageIdx = p;
            }
        }
        const lines = pages[activePageIdx] || pages[0] || [];
        const isFourLines = lines.length >= 4;

        return (
            <div
                style={{
                    position: "absolute",
                    inset: 0,
                    background: "radial-gradient(circle at 50% 48%, rgba(4, 9, 20, 0.72) 0%, rgba(2, 6, 18, 0.86) 100%)",
                    display: "flex",
                    flexDirection: "column",
                    justifyContent: "center",
                    alignItems: "center",
                    padding: "0 68px 140px 68px",
                    gap: 18,
                    pointerEvents: "none",
                    zIndex: 15,
                }}
            >
                {lines.map((ln, lIdx) => {
                    const started = currentMs >= ln.start_ms - 60 || lIdx === 0;
                    if (!started) return null;
                    const elapsedF = Math.max(0, Math.round(((currentMs - ln.start_ms) / 1000) * fps));
                    const stamp = spring({ frame: elapsedF, fps, config: { damping: 13, stiffness: 240 } });

                    return (
                        <div
                            key={`imp-${beatId}-${activePageIdx}-${lIdx}`}
                            style={{
                                display: "flex",
                                flexWrap: "wrap",
                                justifyContent: "center",
                                alignItems: "center",
                                gap: "8px 18px",
                                transform: `scale(${interpolate(stamp, [0, 1], [1.32, 1])}) translateY(${interpolate(stamp, [0, 1], [18, 0])}px)`,
                                opacity: stamp,
                            }}
                        >
                            {ln.words.map((wt, wIdx) => {
                                const clean = wt.word.toLowerCase().replace(/[^a-z0-9]/g, "");
                                const isKey = highlightSet.has(clean) || /\d/.test(wt.word);
                                return (
                                    <span
                                        key={wIdx}
                                        style={{
                                            fontFamily: fonts.display,
                                            fontSize: isFourLines ? (isKey ? 82 : 70) : isKey ? 92 : 78,
                                            lineHeight: 1.05,
                                            letterSpacing: fontProfile === "science" ? 2.4 : 1.6,
                                            textTransform: "uppercase",
                                            color: isKey ? theme.accentText : "#FFFFFF",
                                            background: isKey ? theme.accent : "transparent",
                                            padding: isKey ? "4px 20px" : "0",
                                            borderRadius: 10,
                                            textShadow: isKey ? "none" : "0 10px 28px rgba(0,0,0,0.92)",
                                            transform: isKey ? "rotate(-1.5deg)" : undefined,
                                        }}
                                    >
                                        {wt.word}
                                    </span>
                                );
                            })}
                        </div>
                    );
                })}
            </div>
        );
    }

    /* === B. 通常パート：伸びる蛍光マーカー座布団 ＋ 発話フォーカス字幕 === */
    const chunks = buildCaptionChunks(safeWords, 3);
    let activeChunkIdx = 0;
    for (let i = 0; i < chunks.length; i++) {
        const nextStart = i + 1 < chunks.length ? chunks[i + 1].start_ms : Number.POSITIVE_INFINITY;
        if (currentMs >= chunks[i].start_ms - 45 && currentMs < nextStart - 25) {
            activeChunkIdx = i;
            break;
        }
        if (currentMs >= chunks[i].start_ms - 45) {
            activeChunkIdx = i;
        }
    }

    const chunk = chunks[activeChunkIdx] || chunks[0];
    if (!chunk) return null;

    const chunkElapsedFrames = Math.max(0, Math.round(((currentMs - chunk.start_ms) / 1000) * fps));
    const chunkPop = spring({ frame: chunkElapsedFrames, fps, config: { damping: 16, stiffness: 260 } });
    const markerBg = fontProfile === "geo" ? "#FACC15" : theme.accent;
    const markerFg = fontProfile === "geo" ? "#070D19" : theme.accentText;

    return (
        <div
            style={{
                position: "absolute",
                bottom: 365,
                left: 64,
                right: 144,
                display: "flex",
                justifyContent: "center",
                pointerEvents: "none",
                zIndex: 14,
            }}
        >
            <div
                style={{
                    width: "100%",
                    display: "flex",
                    flexWrap: "wrap",
                    justifyContent: "center",
                    alignItems: "center",
                    gap: "10px 16px",
                    transform: `translateY(${interpolate(chunkPop, [0, 1], [10, 0])}px)`,
                }}
            >
                {chunk.words.map((wt, idx) => {
                    const clean = wt.word.toLowerCase().replace(/[^a-z0-9]/g, "");
                    const isSpokenOrPast = currentMs >= wt.start_ms - 40;
                    const isCurrent = currentMs >= wt.start_ms - 35 && currentMs <= wt.end_ms + 85;
                    const isEmphasis =
                        highlightSet.has(clean) ||
                        /\d/.test(wt.word) ||
                        (wt.word === wt.word.toUpperCase() && clean.length >= 2);

                    const wordFrames = Math.max(0, Math.round(((currentMs - (wt.start_ms - 40)) / 1000) * fps));
                    const sweepPct = isEmphasis
                        ? interpolate(wordFrames, [0, 8], [0, 1], {
                              easing: SWEEP_EASE,
                              extrapolateLeft: "clamp",
                              extrapolateRight: "clamp",
                          })
                        : 0;

                    if (isEmphasis) {
                        return (
                            <span
                                key={`${beatId}-${activeChunkIdx}-${idx}`}
                                style={{
                                    position: "relative",
                                    display: "inline-block",
                                    padding: "3px 16px",
                                    transform: isCurrent ? "scale(1.08) rotate(-1deg)" : "scale(1) rotate(-1deg)",
                                }}
                            >
                                <span
                                    style={{
                                        position: "absolute",
                                        inset: 0,
                                        background: markerBg,
                                        borderRadius: 10,
                                        transformOrigin: "left center",
                                        transform: `scaleX(${sweepPct})`,
                                        boxShadow: "0 8px 22px rgba(0,0,0,0.65)",
                                        zIndex: 0,
                                    }}
                                />
                                <span
                                    style={{
                                        position: "relative",
                                        zIndex: 1,
                                        fontFamily: fonts.display,
                                        fontWeight: 900,
                                        fontSize: fontProfile === "science" ? 72 : 64,
                                        lineHeight: 1.08,
                                        letterSpacing: fontProfile === "science" ? 2.0 : 1.2,
                                        color: sweepPct > 0.45 ? markerFg : markerBg,
                                    }}
                                >
                                    {wt.word}
                                </span>
                            </span>
                        );
                    }

                    return (
                        <span
                            key={`${beatId}-${activeChunkIdx}-${idx}`}
                            style={{
                                fontFamily: fonts.body,
                                fontWeight: 900,
                                fontSize: 54,
                                lineHeight: 1.12,
                                color: "#FFFFFF",
                                opacity: isSpokenOrPast ? 1 : 0.72,
                                display: "inline-block",
                                WebkitTextStroke: "10px #070D19",
                                paintOrder: "stroke fill",
                                textShadow: "0 6px 18px rgba(0,0,0,0.9)",
                                transform: isCurrent ? "scale(1.06)" : "scale(1)",
                            }}
                        >
                            {wt.word}
                        </span>
                    );
                })}
            </div>
        </div>
    );
};
