/**
 * V3 ハイブリッド字幕・タイポグラフィエンジン
 * 1. lower_focus (80%): 発話中ワードのアクティブバウンス ＋ キーワード背後に左から右へ伸びる「Vox風蛍光マーカー座布団」
 * 2. center_impact (20%・1〜2ビート限定): 画面中央に巨大な2〜3段キネティック文字が音ハメで積み上がるクライマックス演出
 */

import React, { useEffect, useMemo, useState } from "react";
import { continueRender, delayRender, Easing, interpolate, spring } from "remotion";
import { GeoTheme } from "./themes";
import { CaptionStyle, WordTiming } from "./types";

interface CaptionChunk {
    words: WordTiming[];
    start_ms: number;
    end_ms: number;
}

const DISPLAY_FONT = '"Anton", "Montserrat", "Arial Black", sans-serif';
const BODY_FONT = '"Montserrat", "Segoe UI", "DejaVu Sans", Arial, sans-serif';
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
        const timer = setTimeout(done, 2000);
        if (typeof document !== "undefined" && document.fonts) {
            document.fonts.ready.then(done).catch(done);
        } else {
            done();
        }
        return () => clearTimeout(timer);
    }, [handle]);

    return (
        <style>{`
      @import url('https://fonts.googleapis.com/css2?family=Anton&family=Montserrat:wght@700;800;900&display=swap');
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
    topBanner: string;
    hideBanner?: boolean;
    theme: GeoTheme;
    frame: number;
    beatLocalFrame: number;
    fps: number;
}> = ({ hookBadge, regionLabel, topBanner, hideBanner = false, theme, frame, beatLocalFrame, fps }) => {
    const showHook = frame < Math.round(fps * 3.0);
    const enter = spring({
        frame: showHook ? frame : beatLocalFrame,
        fps,
        config: { damping: 16, stiffness: 185 },
    });

    const activeText = hideBanner ? "" : showHook ? hookBadge : topBanner;
    if (!activeText && !regionLabel) return null;

    return (
        <div
            style={{
                position: "absolute",
                top: 82,
                left: 54,
                right: 54,
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                gap: 10,
                pointerEvents: "none",
                zIndex: 12,
            }}
        >
            {regionLabel && (
                <div
                    style={{
                        background: "rgba(7, 13, 25, 0.84)",
                        border: `1.5px solid ${theme.secondaryHighlight}`,
                        color: "#F8FAFC",
                        fontFamily: BODY_FONT,
                        fontSize: 18,
                        fontWeight: 800,
                        letterSpacing: 2.2,
                        padding: "5px 18px",
                        borderRadius: 999,
                        textTransform: "uppercase",
                    }}
                >
                    {regionLabel}
                </div>
            )}

            {activeText && (
                <div
                    style={{
                        background: showHook ? theme.primaryHighlight : theme.accent,
                        color: showHook ? "#FFFFFF" : theme.accentText,
                        fontFamily: DISPLAY_FONT,
                        fontSize: showHook ? 48 : 38,
                        letterSpacing: 1.4,
                        lineHeight: 1.1,
                        padding: showHook ? "10px 28px" : "8px 24px",
                        borderRadius: 12,
                        boxShadow: "0 14px 36px rgba(0, 0, 0, 0.58)",
                        textTransform: "uppercase",
                        textAlign: "center",
                        transform: `scale(${interpolate(enter, [0, 1], [showHook ? 0.94 : 0.88, 1])})`,
                        opacity: showHook ? 1 : enter,
                    }}
                >
                    {activeText}
                </div>
            )}
        </div>
    );
};

export const KineticCaption: React.FC<{
    beatId: number;
    captionStyle?: CaptionStyle;
    wordTimings: WordTiming[];
    fallbackLine: string;
    highlightWords: string[];
    theme: GeoTheme;
    currentMs: number;
    fps: number;
}> = ({ beatId, captionStyle = "lower_focus", wordTimings, fallbackLine, highlightWords, theme, currentMs, fps }) => {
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
        // 5行以上になる長文ビートでも末尾の単語が欠落しないよう、3行ずつのページに自動分割して発話進行に同期させる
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
                                            fontFamily: DISPLAY_FONT,
                                            fontSize: isFourLines ? (isKey ? 82 : 70) : isKey ? 92 : 78,
                                            lineHeight: 1.05,
                                            letterSpacing: 1.6,
                                            textTransform: "uppercase",
                                            color: isKey ? "#070D19" : "#FFFFFF",
                                            background: isKey ? "#FACC15" : "transparent",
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

    /* === B. 通常パート（80%）：伸びる蛍光マーカー座布団 ＋ 発話フォーカス字幕 === */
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
                                {/* 左から右へシュッと伸びる蛍光マーカー座布団 */}
                                <span
                                    style={{
                                        position: "absolute",
                                        inset: 0,
                                        background: "#FACC15",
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
                                        fontFamily: DISPLAY_FONT,
                                        fontWeight: 900,
                                        fontSize: 64,
                                        lineHeight: 1.08,
                                        letterSpacing: 1.2,
                                        color: sweepPct > 0.45 ? "#070D19" : "#FACC15",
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
                                fontFamily: BODY_FONT,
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
