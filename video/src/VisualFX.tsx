/**
 * V6 表現10倍化 共通ビジュアルFX・脱AI質感エンジン (VisualFX)
 * - Vox / Johnny Harris 流の 12fps コマ落とし (Working on Twos) ヘルパー
 * - ギザギザ破れ紙 clip-path ライブラリ
 * - リアルタイム描画の手描き赤矢印・二重丸・波線アンダーライン SVG
 * - 擬似マウスカーソル＆クリック波紋
 * - 共通グリッド／方眼／ドット／スキャンライン背景
 */

import React from "react";
import { Easing, interpolate, spring } from "remotion";
import { GeoTheme } from "./themes";

export const DRAW_EASE = Easing.bezier(0.22, 1, 0.36, 1);
export const SNAP_EASE = Easing.bezier(0.16, 1, 0.3, 1);

/**
 * 30fps タイムライン内でアナログ要素だけ擬似 10〜12fps（ストップモーション質感）に変換する
 */
export function stutterFrame(frame: number, step = 3): number {
    return Math.floor(Math.max(0, frame) / step) * step;
}

/**
 * 12fps でわずかに揺れる紙・付箋・切り抜き用の微小回転角度（度）
 */
export function jitterRot(frame: number, seed = 1, amp = 0.7): number {
    const sf = stutterFrame(frame, 4);
    return Math.sin(sf * 0.9 + seed * 3.7) * amp;
}

/**
 * 12fps でわずかに揺れる紙・切り抜き用の微小位置ズレ（px）
 */
export function jitterOffset(frame: number, seed = 1, amp = 2.5): { x: number; y: number } {
    const sf = stutterFrame(frame, 4);
    return {
        x: Math.sin(sf * 1.13 + seed * 2.1) * amp,
        y: Math.cos(sf * 0.87 + seed * 4.3) * amp,
    };
}

/**
 * 破れ紙コラージュ・新聞切り抜き用のギザギザ polygon パターン集
 */
export const TORN_PAPER_CLIP_A =
    "polygon(1% 2%, 8% 0.5%, 16% 2.2%, 24% 0.8%, 33% 2%, 41% 0.4%, 50% 1.8%, 59% 0.6%, 68% 2.1%, 77% 0.7%, 85% 1.9%, 93% 0.5%, 99% 2%, 98.4% 12%, 99.6% 24%, 98.2% 37%, 99.5% 51%, 98.3% 65%, 99.4% 78%, 98.6% 91%, 99% 98%, 91% 99.4%, 82% 97.8%, 73% 99.3%, 64% 98%, 55% 99.5%, 46% 97.9%, 37% 99.2%, 28% 98.1%, 19% 99.4%, 10% 97.8%, 2% 99%, 0.6% 87%, 1.8% 74%, 0.5% 60%, 1.7% 46%, 0.4% 31%, 1.6% 17%)";

export const TORN_PAPER_CLIP_B =
    "polygon(0.5% 1.5%, 11% 0.3%, 21% 2.4%, 32% 0.5%, 44% 2.1%, 56% 0.4%, 67% 2.3%, 79% 0.6%, 90% 2.2%, 99.2% 0.8%, 98.6% 18%, 99.8% 35%, 98.3% 54%, 99.7% 72%, 98.5% 89%, 99.4% 98.5%, 88% 99.6%, 76% 97.6%, 63% 99.4%, 51% 97.8%, 38% 99.5%, 25% 97.7%, 13% 99.3%, 1% 98%, 1.5% 82%, 0.3% 64%, 1.6% 45%, 0.4% 26%)";

/**
 * 共通背景グリッド／ドット／コルク／ダークスレート演出
 */
export const StageBackdrop: React.FC<{
    theme: GeoTheme;
    styleMode?: "grid" | "dots" | "cork" | "terminal" | "newsprint" | "solid_noir";
}> = ({ theme, styleMode = "grid" }) => {
    if (styleMode === "cork") {
        return (
            <div
                style={{
                    position: "absolute",
                    inset: 0,
                    backgroundColor: "#3E2A1A",
                    backgroundImage:
                        "radial-gradient(rgba(253,230,138,0.16) 1.5px, transparent 1.5px), radial-gradient(circle at 50% 38%, #5C4028 0%, #3E2A1A 55%, #23160D 100%)",
                    backgroundSize: "26px 26px, 100% 100%",
                }}
            />
        );
    }

    if (styleMode === "terminal") {
        return (
            <div
                style={{
                    position: "absolute",
                    inset: 0,
                    background: "radial-gradient(circle at 50% 35%, #071A14 0%, #030A08 75%, #010403 100%)",
                }}
            >
                <div
                    style={{
                        position: "absolute",
                        inset: 0,
                        backgroundImage:
                            "repeating-linear-gradient(0deg, rgba(16,185,129,0.06) 0px, rgba(16,185,129,0.06) 2px, transparent 2px, transparent 6px)",
                    }}
                />
            </div>
        );
    }

    if (styleMode === "newsprint") {
        return (
            <div
                style={{
                    position: "absolute",
                    inset: 0,
                    backgroundColor: "#141416",
                    backgroundImage:
                        "radial-gradient(rgba(228,228,231,0.10) 1.3px, transparent 1.3px), radial-gradient(circle at 50% 35%, #27272A 0%, #141416 70%, #09090B 100%)",
                    backgroundSize: "20px 20px, 100% 100%",
                }}
            />
        );
    }

    if (styleMode === "solid_noir") {
        return (
            <div
                style={{
                    position: "absolute",
                    inset: 0,
                    background: `radial-gradient(circle at 50% 42%, ${theme.bgSecondary} 0%, #04070E 100%)`,
                }}
            />
        );
    }

    if (styleMode === "dots") {
        return (
            <div
                style={{
                    position: "absolute",
                    inset: 0,
                    backgroundColor: theme.bg,
                    backgroundImage: `radial-gradient(${theme.landStroke} 1.8px, transparent 1.8px), radial-gradient(circle at 50% 40%, ${theme.bgSecondary} 0%, ${theme.bg} 100%)`,
                    backgroundSize: "36px 36px, 100% 100%",
                }}
            />
        );
    }

    return (
        <div
            style={{
                position: "absolute",
                inset: 0,
                background: `radial-gradient(circle at 50% 40%, ${theme.bgSecondary} 0%, ${theme.bg} 100%)`,
            }}
        >
            <svg width={1080} height={1920} style={{ position: "absolute", inset: 0, opacity: theme.gridOpacity }}>
                {Array.from({ length: 18 }).map((_, i) => (
                    <line key={`vg-${i}`} x1={i * 64} y1={0} x2={i * 64} y2={1920} stroke={theme.landStroke} strokeWidth={1.5} />
                ))}
                {Array.from({ length: 30 }).map((_, i) => (
                    <line key={`hg-${i}`} x1={0} y1={i * 64} x2={1080} y2={i * 64} stroke={theme.landStroke} strokeWidth={1.5} />
                ))}
            </svg>
        </div>
    );
};

/**
 * リアルタイムにシュッと描かれる手描き風・赤矢印 SVG
 */
export const HandDrawnArrow: React.FC<{
    progress: number;
    color?: string;
    width?: number;
    height?: number;
    flipX?: boolean;
    style?: React.CSSProperties;
}> = ({ progress, color = "#EF4444", width = 180, height = 140, flipX = false, style }) => {
    const p = Math.max(0, Math.min(1, progress));
    const headP = interpolate(p, [0.68, 1], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    return (
        <svg
            width={width}
            height={height}
            viewBox="0 0 180 140"
            style={{
                transform: flipX ? "scaleX(-1)" : undefined,
                pointerEvents: "none",
                ...style,
            }}
        >
            <path
                d="M 19,26 C 65,22 115,52 155,118"
                fill="none"
                stroke="rgba(0,0,0,0.45)"
                strokeWidth={11}
                strokeLinecap="round"
                strokeDasharray={220}
                strokeDashoffset={(1 - p) * 220}
            />
            <path
                d="M 16,22 C 62,18 112,48 152,114"
                fill="none"
                stroke={color}
                strokeWidth={9}
                strokeLinecap="round"
                strokeDasharray={220}
                strokeDashoffset={(1 - p) * 220}
            />
            <path
                d="M 118,104 L 154,116 L 154,78"
                fill="none"
                stroke={color}
                strokeWidth={9}
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeDasharray={110}
                strokeDashoffset={(1 - headP) * 110}
            />
        </svg>
    );
};

/**
 * 手描き風・赤丸ぐるぐる囲み SVG
 */
export const HandDrawnCircle: React.FC<{
    progress: number;
    color?: string;
    width?: number;
    height?: number;
    style?: React.CSSProperties;
}> = ({ progress, color = "#EF4444", width = 340, height = 130, style }) => {
    const p = Math.max(0, Math.min(1, progress));
    return (
        <svg
            width={width}
            height={height}
            viewBox="0 0 340 130"
            style={{ pointerEvents: "none", ...style }}
        >
            <path
                d="M 38,65 C 40,18 302,14 312,64 C 322,114 36,118 28,68 C 22,28 285,22 304,68"
                fill="none"
                stroke={color}
                strokeWidth={7.5}
                strokeLinecap="round"
                strokeDasharray={1150}
                strokeDashoffset={(1 - p) * 1150}
            />
        </svg>
    );
};

/**
 * 手描き波線アンダーライン SVG
 */
export const HandDrawnUnderline: React.FC<{
    progress: number;
    color?: string;
    width?: number;
    style?: React.CSSProperties;
}> = ({ progress, color = "#EF4444", width = 420, style }) => {
    const p = Math.max(0, Math.min(1, progress));
    return (
        <svg width={width} height={24} viewBox="0 0 420 24" style={{ pointerEvents: "none", display: "block", ...style }}>
            <path
                d="M 6,15 Q 108,4 210,13 T 414,10"
                fill="none"
                stroke={color}
                strokeWidth={7}
                strokeLinecap="round"
                strokeDasharray={440}
                strokeDashoffset={(1 - p) * 440}
            />
        </svg>
    );
};

/**
 * 擬似マウスカーソル＆クリック波紋（検索バー・メール・Web記事UI用）
 */
export const FakeCursor: React.FC<{
    x: number;
    y: number;
    clickProgress?: number;
}> = ({ x, y, clickProgress = 0 }) => {
    const ringR = interpolate(clickProgress, [0, 1], [6, 44], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    const ringAlpha = interpolate(clickProgress, [0, 0.25, 1], [0, 0.85, 0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
    });
    const clickScale = clickProgress > 0 && clickProgress < 0.35 ? 0.86 : 1;

    return (
        <div
            style={{
                position: "absolute",
                left: x,
                top: y,
                zIndex: 25,
                pointerEvents: "none",
                transform: `scale(${clickScale})`,
            }}
        >
            {clickProgress > 0 && (
                <svg
                    width={100}
                    height={100}
                    style={{ position: "absolute", left: -46, top: -46, overflow: "visible" }}
                >
                    <circle cx={50} cy={50} r={ringR} fill="none" stroke="#38BDF8" strokeWidth={4} opacity={ringAlpha} />
                </svg>
            )}
            <svg width={44} height={52} viewBox="0 0 44 52">
                <path
                    d="M 4,4 L 4,40 L 14,30 L 22,46 L 29,42 L 21,26 L 36,26 Z"
                    fill="#FFFFFF"
                    stroke="#0F172A"
                    strokeWidth={3.2}
                    strokeLinejoin="round"
                />
            </svg>
        </div>
    );
};

/**
 * 勢いよく押印される公式・警告スタンプ
 */
export const ImpactStamp: React.FC<{
    label: string;
    frame: number;
    triggerFrame?: number;
    fps: number;
    color?: string;
    rotateDeg?: number;
    style?: React.CSSProperties;
}> = ({ label, frame, triggerFrame = 18, fps, color = "#DC2626", rotateDeg = -10, style }) => {
    if (frame < triggerFrame) return null;
    const pop = spring({
        frame: frame - triggerFrame,
        fps,
        config: { damping: 11, stiffness: 230 },
    });
    return (
        <div
            style={{
                border: `5px solid ${color}`,
                color,
                background: "rgba(255,255,255,0.06)",
                fontFamily: '"Courier New", Impact, sans-serif',
                fontSize: 26,
                fontWeight: 900,
                letterSpacing: 2.6,
                padding: "7px 20px",
                borderRadius: 6,
                textTransform: "uppercase",
                transform: `rotate(${rotateDeg}deg) scale(${interpolate(pop, [0, 1], [1.7, 1])})`,
                opacity: interpolate(pop, [0, 1], [0, 0.92]),
                boxShadow: "0 10px 24px rgba(0,0,0,0.35)",
                whiteSpace: "nowrap",
                ...style,
            }}
        >
            {label}
        </div>
    );
};
