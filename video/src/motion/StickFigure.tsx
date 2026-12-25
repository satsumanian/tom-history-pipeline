/**
 * V7 骨格リグ付き棒人間コンポーネント (StickFigure)
 * - 関節角度ベース（肩・肘・腰・膝・胴体傾き）で滑らかに動き、12fps コマ落としで手描き解説アニメ感を演出
 * - 将来的にポーズやコスチューム（role）をいくらでも追加できる拡張設計
 */

import React from "react";
import { stutterFrame } from "../VisualFX";

export type StickPose =
    | "idle"
    | "walk"
    | "run"
    | "offer"
    | "reject"
    | "point"
    | "celebrate"
    | "shock"
    | "sneak"
    | "gavel"
    | "push"
    | "megaphone"
    | "ignore";

export type StickExpression = "neutral" | "happy" | "shock" | "angry" | "smug";

export interface StickFigureProps {
    x: number;
    y: number;
    scale?: number;
    facing?: 1 | -1;
    pose: StickPose;
    role?: string;
    expression?: StickExpression;
    color?: string;
    accentColor?: string;
    frame: number;
    /** 0〜1 のアクション進捗（振り下ろし・突き返し・飛び跳ね等に使用） */
    actionProgress?: number;
    label?: string;
    labelBg?: string;
    labelColor?: string;
    speechBubble?: string;
    speechBg?: string;
    speechColor?: string;
}

function degToRad(d: number): number {
    return (d * Math.PI) / 180;
}

function limbEnd(sx: number, sy: number, len: number, angleDeg: number): [number, number] {
    const r = degToRad(angleDeg);
    return [sx + Math.sin(r) * len, sy + Math.cos(r) * len];
}

export const StickFigure: React.FC<StickFigureProps> = ({
    x,
    y,
    scale = 1,
    facing = 1,
    pose,
    role = "civilian",
    expression = "neutral",
    color = "#0F172A",
    accentColor = "#EF4444",
    frame,
    actionProgress = 0.5,
    label,
    labelBg = "rgba(15, 23, 42, 0.9)",
    labelColor = "#FFFFFF",
    speechBubble,
    speechBg = "#FFFFFF",
    speechColor = "#0F172A",
}) => {
    // 12fps手描きコマ落とし時間
    const sf = stutterFrame(frame, 3);
    const t = sf * 0.28;
    const p = Math.max(0, Math.min(1, actionProgress));

    // デフォルト関節角度（0度＝真下、+＝前方、-＝後方）
    let torsoTilt = 0;
    let bobY = Math.sin(t) * 3;
    let lShoulder = -22;
    let lElbow = -10;
    let rShoulder = 24;
    let rElbow = 38;
    let lHip = -14;
    let lKnee = -18;
    let rHip = 14;
    let rKnee = 10;

    if (pose === "walk") {
        const swing = Math.sin(t * 1.45) * 34;
        torsoTilt = 7;
        bobY = Math.abs(Math.sin(t * 1.45)) * -9;
        lHip = swing;
        lKnee = swing - 16;
        rHip = -swing;
        rKnee = -swing - 16;
        lShoulder = -swing * 0.85;
        lElbow = -swing * 0.6 + 22;
        rShoulder = swing * 0.85;
        rElbow = swing * 0.6 + 22;
    } else if (pose === "run") {
        const swing = Math.sin(t * 2.2) * 52;
        torsoTilt = 20;
        bobY = Math.abs(Math.sin(t * 2.2)) * -16;
        lHip = swing + 8;
        lKnee = swing - 35;
        rHip = -swing + 8;
        rKnee = -swing - 35;
        lShoulder = -swing;
        lElbow = -swing + 55;
        rShoulder = swing;
        rElbow = swing + 55;
    } else if (pose === "offer") {
        torsoTilt = 10 * p;
        lShoulder = 52 + p * 28;
        lElbow = 82 + p * 12;
        rShoulder = 60 + p * 30;
        rElbow = 90 + p * 10;
        lHip = -12;
        rHip = 16;
    } else if (pose === "reject") {
        torsoTilt = -12 * p;
        lShoulder = 75 + Math.sin(t * 2.4) * 14;
        lElbow = 115;
        rShoulder = 98 + Math.sin(t * 2.4) * 12;
        rElbow = 128;
        lHip = -18;
        rHip = 18;
    } else if (pose === "point") {
        torsoTilt = 8;
        lShoulder = -25;
        lElbow = -10;
        rShoulder = 86 + Math.sin(t * 1.5) * 6;
        rElbow = 92;
    } else if (pose === "celebrate") {
        bobY = -Math.abs(Math.sin(t * 1.9)) * 26;
        lShoulder = -142 + Math.sin(t * 2) * 12;
        lElbow = -155;
        rShoulder = 142 - Math.sin(t * 2) * 12;
        rElbow = 155;
        lHip = -24;
        rHip = 24;
    } else if (pose === "shock") {
        torsoTilt = -16;
        bobY = -8 + Math.sin(t * 3.5) * 4;
        lShoulder = -122;
        lElbow = -45;
        rShoulder = 122;
        rElbow = 45;
        lHip = -26;
        lKnee = -34;
        rHip = 26;
        rKnee = 34;
    } else if (pose === "sneak") {
        const swing = Math.sin(t * 1.8) * 28;
        torsoTilt = 32;
        bobY = 26 + Math.abs(Math.sin(t * 1.8)) * -8;
        lHip = swing + 25;
        lKnee = swing - 28;
        rHip = -swing + 25;
        rKnee = -swing - 28;
        lShoulder = 45;
        lElbow = 88;
        rShoulder = 68;
        rElbow = 105;
    } else if (pose === "gavel") {
        // 振り上げ → 一気にドンッと振り下ろす
        const swingAngle = p < 0.5 ? 150 - p * 40 : 130 - (p - 0.5) * 165;
        torsoTilt = p > 0.6 ? 12 : -6;
        rShoulder = swingAngle;
        rElbow = swingAngle + 14;
        lShoulder = -28;
        lElbow = 12;
    } else if (pose === "push") {
        torsoTilt = 24 + p * 10;
        lShoulder = 78;
        lElbow = 92;
        rShoulder = 86;
        rElbow = 96;
        lHip = -34;
        lKnee = -42;
        rHip = 22;
        rKnee = 4;
    } else if (pose === "megaphone") {
        torsoTilt = -6;
        rShoulder = 108;
        rElbow = 148;
        lShoulder = -32;
        lElbow = -55;
    } else if (pose === "ignore") {
        torsoTilt = -5;
        lShoulder = 22;
        lElbow = 105;
        rShoulder = -18;
        rElbow = -95;
    }

    // 骨格座標計算（足元 y=0 基準で上方向がマイナス）
    const hipX = 0;
    const hipY = -78 + bobY;
    const neck = limbEnd(hipX, hipY, -68, -torsoTilt);
    const neckX = neck[0];
    const neckY = neck[1];
    const headX = neckX + Math.sin(degToRad(torsoTilt)) * 22;
    const headY = neckY - 26;

    const lElb = limbEnd(neckX, neckY + 8, 36, lShoulder);
    const lHand = limbEnd(lElb[0], lElb[1], 34, lElbow);
    const rElb = limbEnd(neckX, neckY + 8, 36, rShoulder);
    const rHand = limbEnd(rElb[0], rElb[1], 34, rElbow);

    const lKn = limbEnd(hipX, hipY, 40, lHip);
    const lFoot = limbEnd(lKn[0], lKn[1], 40, lKnee);
    const rKn = limbEnd(hipX, hipY, 40, rHip);
    const rFoot = limbEnd(rKn[0], rKn[1], 40, rKnee);

    const roleClean = (role || "civilian").toLowerCase();
    const isLightInk = color.toUpperCase() === "#F8FAFC" || color.toUpperCase() === "#F0F9FF" || color.toUpperCase() === "#FFFFFF";
    const headFill = isLightInk ? "#0F172A" : "#FFFFFF";
    const judgeRobeFill = isLightInk ? "#334155" : color;

    return (
        <g transform={`translate(${x.toFixed(1)}, ${y.toFixed(1)})`}>
            {/* 足元の接地影 */}
            <ellipse cx={0} cy={6} rx={36 * scale} ry={8 * scale} fill="rgba(0,0,0,0.22)" />

            {/* 本体（向き反転＋スケール） */}
            <g transform={`scale(${facing * scale}, ${scale})`}>
                {/* 脚 */}
                <path
                    d={`M ${hipX},${hipY} L ${lKn[0]},${lKn[1]} L ${lFoot[0]},${lFoot[1]}`}
                    fill="none"
                    stroke={color}
                    strokeWidth={9}
                    strokeLinecap="round"
                    strokeLinejoin="round"
                />
                <path
                    d={`M ${hipX},${hipY} L ${rKn[0]},${rKn[1]} L ${rFoot[0]},${rFoot[1]}`}
                    fill="none"
                    stroke={color}
                    strokeWidth={9}
                    strokeLinecap="round"
                    strokeLinejoin="round"
                />

                {/* 胴体 */}
                <line x1={hipX} y1={hipY} x2={neckX} y2={neckY} stroke={color} strokeWidth={10} strokeLinecap="round" />

                {/* 役柄コスチューム（胴体装飾） */}
                {roleClean === "suit" && (
                    <polygon
                        points={`${neckX},${neckY + 8} ${neckX - 7},${neckY + 34} ${neckX},${neckY + 48} ${neckX + 7},${neckY + 34}`}
                        fill={accentColor}
                    />
                )}
                {roleClean === "judge" && (
                    <path
                        d={`M ${neckX - 18},${neckY + 6} L ${hipX - 24},${hipY + 8} L ${hipX + 24},${hipY + 8} L ${neckX + 18},${neckY + 6} Z`}
                        fill={judgeRobeFill}
                        stroke={color}
                        strokeWidth={3.5}
                    />
                )}

                {/* 腕 */}
                <path
                    d={`M ${neckX},${neckY + 8} L ${lElb[0]},${lElb[1]} L ${lHand[0]},${lHand[1]}`}
                    fill="none"
                    stroke={color}
                    strokeWidth={8.5}
                    strokeLinecap="round"
                    strokeLinejoin="round"
                />
                <path
                    d={`M ${neckX},${neckY + 8} L ${rElb[0]},${rElb[1]} L ${rHand[0]},${rHand[1]}`}
                    fill="none"
                    stroke={color}
                    strokeWidth={8.5}
                    strokeLinecap="round"
                    strokeLinejoin="round"
                />

                {/* 頭部 */}
                <circle cx={headX} cy={headY} r={24} fill={headFill} stroke={color} strokeWidth={7.5} />

                {/* 表情 */}
                <circle cx={headX + 5} cy={headY - 4} r={3.2} fill={color} />
                <circle cx={headX + 15} cy={headY - 4} r={3.2} fill={color} />
                {expression === "happy" && (
                    <path d={`M ${headX + 3},${headY + 6} Q ${headX + 11},${headY + 15} ${headX + 18},${headY + 6}`} fill="none" stroke={color} strokeWidth={3.5} strokeLinecap="round" />
                )}
                {expression === "shock" && (
                    <ellipse cx={headX + 11} cy={headY + 9} rx={5.5} ry={7.5} fill={accentColor} stroke={color} strokeWidth={2.5} />
                )}
                {expression === "angry" && (
                    <>
                        <line x1={headX + 1} y1={headY - 12} x2={headX + 9} y2={headY - 8} stroke={accentColor} strokeWidth={3.5} strokeLinecap="round" />
                        <line x1={headX + 19} y1={headY - 12} x2={headX + 11} y2={headY - 8} stroke={accentColor} strokeWidth={3.5} strokeLinecap="round" />
                        <path d={`M ${headX + 4},${headY + 12} Q ${headX + 11},${headY + 6} ${headX + 18},${headY + 12}`} fill="none" stroke={color} strokeWidth={3.5} strokeLinecap="round" />
                    </>
                )}
                {expression === "smug" && (
                    <path d={`M ${headX + 4},${headY + 9} Q ${headX + 13},${headY + 12} ${headX + 19},${headY + 4}`} fill="none" stroke={color} strokeWidth={3.5} strokeLinecap="round" />
                )}
                {expression === "neutral" && (
                    <line x1={headX + 5} y1={headY + 9} x2={headX + 16} y2={headY + 9} stroke={color} strokeWidth={3.5} strokeLinecap="round" />
                )}

                {/* 役柄ヘッドギア（一目で役割が伝わる！） */}
                {roleClean === "suit" && (
                    <g>
                        <rect x={headX - 24} y={headY - 26} width={48} height={6} rx={3} fill={color} />
                        <rect x={headX - 15} y={headY - 48} width={30} height={24} rx={4} fill={color} />
                        <rect x={headX - 15} y={headY - 31} width={30} height={5} fill={accentColor} />
                    </g>
                )}
                {roleClean === "engineer" && (
                    <g>
                        <path d={`M ${headX - 26},${headY - 14} A 26,22 0 0,1 ${headX + 26},${headY - 14} Z`} fill="#FACC15" stroke={color} strokeWidth={4} />
                        <rect x={headX - 30} y={headY - 16} width={60} height={7} rx={3} fill="#EAB308" stroke={color} strokeWidth={3} />
                    </g>
                )}
                {roleClean === "judge" && (
                    <g>
                        <circle cx={headX - 20} cy={headY - 12} r={10} fill="#E2E8F0" stroke={color} strokeWidth={3} />
                        <circle cx={headX - 22} cy={headY + 2} r={9} fill="#E2E8F0" stroke={color} strokeWidth={3} />
                        <circle cx={headX} cy={headY - 24} r={12} fill="#E2E8F0" stroke={color} strokeWidth={3} />
                        <circle cx={headX + 16} cy={headY - 20} r={10} fill="#E2E8F0" stroke={color} strokeWidth={3} />
                    </g>
                )}
                {roleClean === "pilot" && (
                    <g>
                        <path d={`M ${headX - 24},${headY - 10} A 24,22 0 0,1 ${headX + 24},${headY - 10}`} fill="none" stroke={accentColor} strokeWidth={8} />
                        <rect x={headX - 2} y={headY - 15} width={22} height={11} rx={5} fill="#38BDF8" stroke={color} strokeWidth={3} />
                    </g>
                )}
                {roleClean === "soldier" && (
                    <path d={`M ${headX - 27},${headY - 12} A 27,23 0 0,1 ${headX + 27},${headY - 12} Z`} fill="#15803D" stroke={color} strokeWidth={4} />
                )}
                {roleClean === "civilian" && (
                    <g>
                        <path d={`M ${headX - 22},${headY - 16} A 22,15 0 0,1 ${headX + 22},${headY - 16} Z`} fill={accentColor} stroke={color} strokeWidth={3.5} />
                        <line x1={headX + 14} y1={headY - 16} x2={headX + 34} y2={headY - 14} stroke={color} strokeWidth={5} strokeLinecap="round" />
                    </g>
                )}

                {/* gavelポーズの時は右手に木槌を持たせる */}
                {pose === "gavel" && (
                    <g transform={`translate(${rHand[0]}, ${rHand[1]}) rotate(${-rElbow + 70})`}>
                        <line x1={0} y1={0} x2={0} y2={-44} stroke="#92400E" strokeWidth={8} strokeLinecap="round" />
                        <rect x={-22} y={-58} width={44} height={22} rx={5} fill="#B45309" stroke={color} strokeWidth={4} />
                    </g>
                )}
            </g>

            {/* 吹き出し（反転されないよう外側で描画・帽子と被らない高さ） */}
            {speechBubble && (
                <g transform={`translate(0, ${(-252 * scale).toFixed(1)})`}>
                    <rect
                        x={-Math.max(66, speechBubble.length * 10 + 24)}
                        y={-34}
                        width={Math.max(132, speechBubble.length * 20 + 48)}
                        height={54}
                        rx={18}
                        fill={speechBg}
                        stroke={color}
                        strokeWidth={4}
                    />
                    <text
                        x={0}
                        y={2}
                        textAnchor="middle"
                        fill={speechColor}
                        fontSize={26}
                        fontWeight={900}
                        fontFamily="Montserrat, Anton, sans-serif"
                    >
                        {speechBubble}
                    </text>
                </g>
            )}

            {/* 足元ネームプレート */}
            {label && (
                <g transform={`translate(0, ${(36 * scale).toFixed(1)})`}>
                    <rect
                        x={-Math.max(70, label.length * 8.5 + 22)}
                        y={-20}
                        width={Math.max(140, label.length * 17 + 44)}
                        height={40}
                        rx={10}
                        fill={labelBg}
                    />
                    <text
                        x={0}
                        y={7}
                        textAnchor="middle"
                        fill={labelColor}
                        fontSize={22}
                        fontWeight={900}
                        fontFamily="JetBrains Mono, Montserrat, sans-serif"
                    >
                        {label.toUpperCase()}
                    </text>
                </g>
            )}
        </g>
    );
};
