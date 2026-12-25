/**
 * V7 棒人間＆物理小道具モーション解説ステージ (motion_explainer)
 * - 12種の動く解説アクションシーン × 4種のボード質感（ホワイトボード / ダーク黒板 / 方眼ノート / 青焼き図面）
 * - 将来シーンを追加する際は `renderScene` のハンドラを追加するだけで無限拡張可能
 * - 超軽量純粋SVG＋CSS構成（filter不使用）で1フレーム数ミリ秒の高速描画を実現
 */

import React from "react";
import { interpolate, spring } from "remotion";
import { GeoTheme } from "../themes";
import { GeoBeat } from "../types";
import { DRAW_EASE, ImpactStamp, jitterRot, stutterFrame } from "../VisualFX";
import { MotionProp } from "./MotionProps";
import { StickFigure } from "./StickFigure";

interface BoardPalette {
    outerBg: string;
    boardBg: string;
    boardBorder: string;
    ink: string;
    mutedInk: string;
    gridLine: string;
    accent: string;
    danger: string;
    labelBg: string;
    labelColor: string;
    speechBg: string;
    speechColor: string;
    badgeTag: string;
}

function getBoardPalette(boardStyle: string, theme: GeoTheme): BoardPalette {
    const style = (boardStyle || "whiteboard").toLowerCase();
    if (style === "chalkboard") {
        return {
            outerBg: "radial-gradient(circle at 50% 40%, #1E293B 0%, #090D16 100%)",
            boardBg: "#111A17",
            boardBorder: "#785334",
            ink: "#F8FAFC",
            mutedInk: "#94A3B8",
            gridLine: "rgba(248, 250, 252, 0.08)",
            accent: "#FACC15",
            danger: "#FB7185",
            labelBg: "rgba(250, 204, 21, 0.92)",
            labelColor: "#090D16",
            speechBg: "#1E293B",
            speechColor: "#FEF08A",
            badgeTag: "CHALKBOARD BREAKDOWN",
        };
    }
    if (style === "notebook") {
        return {
            outerBg: `radial-gradient(circle at 50% 40%, ${theme.bgSecondary} 0%, #090D16 100%)`,
            boardBg: "#FCF8EC",
            boardBorder: "#B45309",
            ink: "#1C1917",
            mutedInk: "#57534E",
            gridLine: "rgba(59, 130, 246, 0.16)",
            accent: "#EA580C",
            danger: "#DC2626",
            labelBg: "#1C1917",
            labelColor: "#FEF08A",
            speechBg: "#FEF08A",
            speechColor: "#1C1917",
            badgeTag: "SKETCHBOOK EXPLAINER",
        };
    }
    if (style === "blueprint_pad") {
        return {
            outerBg: "radial-gradient(circle at 50% 40%, #0C2D48 0%, #030A14 100%)",
            boardBg: "#0A2540",
            boardBorder: "#38BDF8",
            ink: "#F0F9FF",
            mutedInk: "#7DD3FC",
            gridLine: "rgba(56, 189, 248, 0.18)",
            accent: "#FACC15",
            danger: "#EF4444",
            labelBg: "#38BDF8",
            labelColor: "#020617",
            speechBg: "#0F172A",
            speechColor: "#38BDF8",
            badgeTag: "PHYSICS BLUEPRINT SIM",
        };
    }
    // デフォルト: whiteboard（一番見やすく親しみやすい白マーカーボード風）
    return {
        outerBg: `radial-gradient(circle at 50% 40%, ${theme.bgSecondary} 0%, #090D16 100%)`,
        boardBg: "#F8FAFC",
        boardBorder: "#334155",
        ink: "#0F172A",
        mutedInk: "#475569",
        gridLine: "rgba(15, 23, 42, 0.07)",
        accent: "#2563EB",
        danger: "#DC2626",
        labelBg: "#0F172A",
        labelColor: "#FFFFFF",
        speechBg: "#FEF08A",
        speechColor: "#0F172A",
        badgeTag: "VISUAL EXPLAINER",
    };
}

export const MotionExplainerStage: React.FC<{
    beat: GeoBeat;
    theme: GeoTheme;
    beatLocalFrame: number;
    beatDurationFrames: number;
    fps: number;
}> = ({ beat, theme, beatLocalFrame, beatDurationFrames, fps }) => {
    const m = beat.motion || {
        board_style: "whiteboard",
        headline: beat.top_banner || "HOW IT ACTUALLY WORKED",
        left_label: "PERSON",
        left_role: "civilian",
        right_label: "SYSTEM",
        right_role: "suit",
        prop_name: "money",
        action_caption: beat.display_line || beat.line,
        outcome_badge: "EXPOSED",
    };

    const variant = (beat.visual_variant || "trade_or_reject").toLowerCase();
    const pal = getBoardPalette(m.board_style || "whiteboard", theme);
    const enter = spring({ frame: beatLocalFrame, fps, config: { damping: 14, stiffness: 155 } });
    const p = interpolate(beatLocalFrame, [4, Math.max(24, beatDurationFrames - 8)], [0, 1], {
        easing: DRAW_EASE,
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
    });
    const phase1 = interpolate(p, [0, 0.48], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    const phase2 = interpolate(p, [0.46, 0.92], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    const sf = stutterFrame(beatLocalFrame, 3);
    const rot = jitterRot(beatLocalFrame, beat.beat_id, 0.35);

    const floorY = 585;

    const renderScene = () => {
        // === 1. 要求＆突き返し (trade_or_reject) ===
        if (variant === "trade_or_reject") {
            const leftX = interpolate(phase1, [0, 1], [150, 290]);
            const rejected = p >= 0.52;
            const propX = rejected ? interpolate(phase2, [0, 1], [540, 395]) : interpolate(phase1, [0, 1], [230, 540]);
            const propY = rejected ? 430 - Math.sin(phase2 * Math.PI) * 90 : 455 - Math.sin(phase1 * Math.PI) * 35;
            const propRot = rejected ? interpolate(phase2, [0, 1], [0, -24]) : 0;
            return (
                <g>
                    <line x1={60} y1={floorY} x2={880} y2={floorY} stroke={pal.ink} strokeWidth={5} strokeLinecap="round" />
                    <StickFigure
                        x={leftX}
                        y={floorY}
                        scale={1.08}
                        facing={1}
                        pose={rejected ? "shock" : phase1 < 0.7 ? "walk" : "offer"}
                        role={m.left_role}
                        expression={rejected ? "shock" : "happy"}
                        color={pal.ink}
                        accentColor={pal.accent}
                        frame={beatLocalFrame}
                        actionProgress={phase1}
                        label={m.left_label}
                        labelBg={pal.labelBg}
                        labelColor={pal.labelColor}
                        speechBubble={rejected ? "WHAT?!" : undefined}
                        speechBg={pal.speechBg}
                        speechColor={pal.speechColor}
                    />
                    <StickFigure
                        x={710}
                        y={floorY}
                        scale={1.12}
                        facing={-1}
                        pose={rejected ? "reject" : "idle"}
                        role={m.right_role}
                        expression={rejected ? "angry" : "smug"}
                        color={pal.ink}
                        accentColor={pal.danger}
                        frame={beatLocalFrame}
                        actionProgress={phase2}
                        label={m.right_label}
                        labelBg={pal.danger}
                        labelColor="#FFFFFF"
                        speechBubble={rejected ? "NO WAY!" : undefined}
                        speechBg={pal.danger}
                        speechColor="#FFFFFF"
                    />
                    <MotionProp
                        name={m.prop_name || "check"}
                        x={propX}
                        y={propY}
                        scale={1.05}
                        rotate={propRot}
                        inkColor={pal.ink}
                        accentColor={pal.accent}
                        dangerColor={pal.danger}
                    />
                    {rejected && (
                        <g transform="translate(555, 360)">
                            <circle r={54} fill={pal.danger} opacity={0.18} />
                            <line x1={-34} y1={-34} x2={34} y2={34} stroke={pal.danger} strokeWidth={14} strokeLinecap="round" />
                            <line x1={34} y1={-34} x2={-34} y2={34} stroke={pal.danger} strokeWidth={14} strokeLinecap="round" />
                        </g>
                    )}
                </g>
            );
        }

        // === 2. ルール壁の抜け穴すり抜け (loophole_escape) ===
        if (variant === "loophole_escape") {
            const passed = p >= 0.65;
            const actorX = interpolate(p, [0, 0.35, 0.68, 1], [135, 365, 545, 595]);
            const pose = p < 0.28 ? "walk" : p < 0.68 ? "sneak" : "celebrate";
            return (
                <g>
                    <line x1={50} y1={floorY} x2={890} y2={floorY} stroke={pal.ink} strokeWidth={5} />
                    {/* 巨大な「RULES」壁＋下の小さな抜け穴 */}
                    <rect x={390} y={130} width={86} height={315} rx={10} fill={pal.danger} stroke={pal.ink} strokeWidth={6} />
                    <text x={433} y={295} textAnchor="middle" fill="#FFFFFF" fontSize={30} fontWeight={900} fontFamily="Anton, sans-serif" transform="rotate(-90 433 295)">
                        RULES WALL
                    </text>
                    {/* 抜け穴アーチ強調 */}
                    <path d="M 378,445 L 488,445" stroke={pal.accent} strokeWidth={8} strokeDasharray="10 8" />
                    <text x={433} y={428} textAnchor="middle" fill={pal.accent} fontSize={22} fontWeight={900} fontFamily="JetBrains Mono, monospace">
                        LOOPHOLE ▼
                    </text>

                    {/* 右側に置かれた目標のお宝/ジェット */}
                    <MotionProp
                        name={m.prop_name || "jet"}
                        x={795}
                        y={passed ? 395 - Math.sin(sf * 0.4) * 14 : 430}
                        scale={1.08}
                        inkColor={pal.ink}
                        accentColor={pal.accent}
                        dangerColor={pal.danger}
                        label={m.right_label}
                    />

                    {/* すり抜ける棒人間 */}
                    <StickFigure
                        x={actorX}
                        y={floorY}
                        scale={1.06}
                        facing={1}
                        pose={pose}
                        role={m.left_role}
                        expression={passed ? "happy" : "smug"}
                        color={pal.ink}
                        accentColor={pal.accent}
                        frame={beatLocalFrame}
                        label={m.left_label}
                        labelBg={pal.labelBg}
                        labelColor={pal.labelColor}
                        speechBubble={passed ? "GOT IT!" : p > 0.35 ? "TINY GAP!" : undefined}
                        speechBg={pal.speechBg}
                        speechColor={pal.speechColor}
                    />
                </g>
            );
        }

        // === 3. 法廷バトル＆裁判官木槌ドン (courtroom_gavel) ===
        if (variant === "courtroom_gavel") {
            const struck = p >= 0.56;
            const waveR = struck ? interpolate(phase2, [0, 1], [15, 195]) : 0;
            const waveOp = struck ? interpolate(phase2, [0, 0.3, 1], [0.9, 0.7, 0]) : 0;
            return (
                <g>
                    <line x1={50} y1={floorY} x2={890} y2={floorY} stroke={pal.ink} strokeWidth={5} />
                    {/* 中央：裁判官の壇上 */}
                    <rect x={345} y={360} width={250} height={225} rx={12} fill="#78350F" stroke={pal.ink} strokeWidth={6} />
                    <rect x={325} y={345} width={290} height={26} rx={6} fill="#92400E" stroke={pal.ink} strokeWidth={5} />
                    <text x={470} y={485} textAnchor="middle" fill="#FDE047" fontSize={30} fontWeight={900} fontFamily="Anton, sans-serif">
                        COURT
                    </text>

                    {/* 裁判官棒人間（壇上） */}
                    <StickFigure
                        x={470}
                        y={360}
                        scale={0.96}
                        facing={1}
                        pose="gavel"
                        role="judge"
                        expression={struck ? "angry" : "neutral"}
                        color={pal.ink}
                        accentColor={pal.danger}
                        frame={beatLocalFrame}
                        actionProgress={p}
                        speechBubble={struck ? m.outcome_badge.slice(0, 14) : undefined}
                        speechBg={pal.danger}
                        speechColor="#FFFFFF"
                    />

                    {/* 衝撃波リング */}
                    {struck && (
                        <g transform="translate(530, 345)">
                            <circle r={waveR} fill="none" stroke={pal.accent} strokeWidth={8} opacity={waveOp} />
                            <circle r={waveR * 0.6} fill="none" stroke={pal.danger} strokeWidth={6} opacity={waveOp} />
                        </g>
                    )}

                    {/* 左：原告 / 右：被告 */}
                    <StickFigure
                        x={165}
                        y={floorY}
                        scale={1.0}
                        facing={1}
                        pose={struck ? "shock" : "point"}
                        role={m.left_role}
                        expression={struck ? "shock" : "neutral"}
                        color={pal.ink}
                        accentColor={pal.accent}
                        frame={beatLocalFrame}
                        label={m.left_label}
                        labelBg={pal.labelBg}
                        labelColor={pal.labelColor}
                    />
                    <StickFigure
                        x={775}
                        y={floorY}
                        scale={1.0}
                        facing={-1}
                        pose={struck ? "celebrate" : "ignore"}
                        role={m.right_role === "judge" ? "suit" : m.right_role}
                        expression={struck ? "smug" : "neutral"}
                        color={pal.ink}
                        accentColor={pal.danger}
                        frame={beatLocalFrame}
                        label={m.right_label}
                        labelBg={pal.danger}
                        labelColor="#FFFFFF"
                    />
                </g>
            );
        }

        // === 4. 構造荷重＆破断 (structural_load_break) ===
        if (variant === "structural_load_break") {
            const snapped = p >= 0.56;
            const dropAngle = snapped ? interpolate(phase2, [0, 1], [0, 26]) : 0;
            const loadArrows = p < 0.25 ? 1 : p < 0.48 ? 2 : 3;
            return (
                <g>
                    {/* 左右の橋脚 */}
                    <rect x={140} y={375} width={56} height={215} fill="#475569" stroke={pal.ink} strokeWidth={5} />
                    <rect x={744} y={375} width={56} height={215} fill="#475569" stroke={pal.ink} strokeWidth={5} />
                    {/* 折れる左右ビーム */}
                    <rect
                        x={170}
                        y={355}
                        width={300}
                        height={34}
                        rx={6}
                        fill="#64748B"
                        stroke={pal.ink}
                        strokeWidth={5}
                        transform={`rotate(${dropAngle} 170 372)`}
                    />
                    <rect
                        x={470}
                        y={355}
                        width={300}
                        height={34}
                        rx={6}
                        fill="#64748B"
                        stroke={pal.ink}
                        strokeWidth={5}
                        transform={`rotate(${-dropAngle} 770 372)`}
                    />
                    {/* 中央ボルト＆亀裂スパーク */}
                    <MotionProp name="bolt" x={470} y={snapped ? 395 + phase2 * 85 : 372} scale={0.95} rotate={snapped ? phase2 * 45 : 0} inkColor={pal.ink} accentColor={pal.accent} dangerColor={pal.danger} />

                    {/* 上から押し寄せる赤い荷重矢印（1→2→3本） */}
                    {Array.from({ length: loadArrows }).map((_, i) => {
                        const ax = 360 + i * 110;
                        const ay = 165 + Math.sin(sf * 0.6 + i) * 12;
                        return (
                            <g key={i} transform={`translate(${ax}, ${ay})`}>
                                <line x1={0} y1={0} x2={0} y2={125} stroke={pal.danger} strokeWidth={14} strokeLinecap="round" />
                                <polygon points="-22,110 22,110 0,148" fill={pal.danger} />
                            </g>
                        );
                    })}
                    <text x={470} y={145} textAnchor="middle" fill={pal.danger} fontSize={36} fontWeight={900} fontFamily="Anton, sans-serif">
                        {loadArrows === 3 ? "200% OVERLOAD!" : "STRESS RISING..."}
                    </text>

                    <StickFigure
                        x={105}
                        y={floorY}
                        scale={0.9}
                        facing={1}
                        pose={snapped ? "shock" : "point"}
                        role="engineer"
                        expression={snapped ? "shock" : "neutral"}
                        color={pal.ink}
                        accentColor={pal.accent}
                        frame={beatLocalFrame}
                        label={m.left_label}
                        labelBg={pal.labelBg}
                        labelColor={pal.labelColor}
                    />
                </g>
            );
        }

        // === 5. 飛行・軌道逸脱・急降下 (orbit_trajectory_miss) ===
        if (variant === "orbit_trajectory_miss") {
            const shipX = interpolate(p, [0, 1], [115, 580]);
            const shipY = interpolate(p, [0, 0.5, 1], [230, 210, 410]);
            const shipRot = interpolate(p, [0, 0.45, 1], [-6, 10, 26]);
            const arrived = p >= 0.78;
            return (
                <g>
                    <line x1={50} y1={floorY} x2={890} y2={floorY} stroke={pal.ink} strokeWidth={5} />
                    {/* 予定軌道（緑点線）vs 実際の逸脱／急降下ルート（赤実線） */}
                    <path d="M 115,230 Q 410,145 780,175" fill="none" stroke="#10B981" strokeWidth={5} strokeDasharray="14 12" opacity={0.75} />
                    <text x={715} y={150} textAnchor="middle" fill="#10B981" fontSize={22} fontWeight={900} fontFamily="JetBrains Mono, monospace">
                        EXPECTED PATH
                    </text>
                    <path d="M 115,230 Q 380,195 580,410" fill="none" stroke={pal.danger} strokeWidth={7} strokeDasharray="16 8" />

                    {/* 飛ぶ戦闘機／ロケット／飛行機 */}
                    <MotionProp
                        name={m.prop_name === "money" || m.prop_name === "check" ? "jet" : m.prop_name || "jet"}
                        x={shipX}
                        y={shipY}
                        scale={1.18}
                        rotate={shipRot}
                        inkColor={pal.ink}
                        accentColor={pal.accent}
                        dangerColor={pal.danger}
                    />

                    {/* 地上で見上げる棒人間 */}
                    <StickFigure
                        x={785}
                        y={floorY}
                        scale={1.04}
                        facing={-1}
                        pose={arrived ? "celebrate" : "point"}
                        role={m.left_role}
                        expression={arrived ? "happy" : "happy"}
                        color={pal.ink}
                        accentColor={pal.accent}
                        frame={beatLocalFrame}
                        label={m.left_label}
                        labelBg={pal.labelBg}
                        labelColor={pal.labelColor}
                        speechBubble={arrived ? m.outcome_badge.slice(0, 12) : undefined}
                        speechBg={pal.speechBg}
                        speechColor={pal.speechColor}
                    />
                </g>
            );
        }

        // === 6. 極限外圧・サバイバル (pressure_crush) ===
        if (variant === "pressure_crush") {
            const squeeze = interpolate(p, [0, 1], [150, 42]);
            const critical = p >= 0.7;
            return (
                <g>
                    <MotionProp
                        name={m.prop_name || "submarine"}
                        x={470}
                        y={380}
                        scale={critical ? 1.05 + Math.sin(sf * 2) * 0.05 : 1.15}
                        inkColor={pal.ink}
                        accentColor={pal.accent}
                        dangerColor={pal.danger}
                        label={m.left_label}
                    />
                    {/* 4方向から迫る赤い圧力矢印 */}
                    {[
                        { x1: 470, y1: 110, x2: 470, y2: 300 - squeeze * 0.4 },
                        { x1: 470, y1: 630, x2: 470, y2: 460 + squeeze * 0.4 },
                        { x1: 120, y1: 380, x2: 360 - squeeze * 0.6, y2: 380 },
                        { x1: 820, y1: 380, x2: 580 + squeeze * 0.6, y2: 380 },
                    ].map((a, i) => (
                        <line key={i} x1={a.x1} y1={a.y1} x2={a.x2} y2={a.y2} stroke={pal.danger} strokeWidth={14} strokeLinecap="round" />
                    ))}
                    {critical && (
                        <circle cx={470} cy={380} r={145} fill="none" stroke={pal.danger} strokeWidth={8} strokeDasharray="16 12" />
                    )}
                </g>
            );
        }

        // === 7. 国境の攻防・押し付け合い (border_standoff) ===
        if (variant === "border_standoff") {
            const pushBack = p >= 0.5;
            return (
                <g>
                    <line x1={50} y1={floorY} x2={890} y2={floorY} stroke={pal.ink} strokeWidth={5} />
                    {/* 中央の国境線＆無人地帯 */}
                    <rect x={370} y={180} width={200} height={405} fill={pal.danger} opacity={0.14} />
                    <line x1={470} y1={145} x2={470} y2={floorY} stroke={pal.danger} strokeWidth={7} strokeDasharray="16 12" />
                    <MotionProp name="flag" x={470} y={420} scale={1.1} inkColor={pal.ink} accentColor={pal.accent} dangerColor={pal.danger} label="BORDER" />

                    <StickFigure
                        x={220}
                        y={floorY}
                        scale={1.08}
                        facing={1}
                        pose={pushBack ? "reject" : "point"}
                        role={m.left_role}
                        expression={pushBack ? "angry" : "neutral"}
                        color={pal.ink}
                        accentColor={pal.accent}
                        frame={beatLocalFrame}
                        label={m.left_label}
                        labelBg={pal.labelBg}
                        labelColor={pal.labelColor}
                        speechBubble={pushBack ? "NOT OURS!" : "CLAIM?"}
                        speechBg={pal.speechBg}
                        speechColor={pal.speechColor}
                    />
                    <StickFigure
                        x={720}
                        y={floorY}
                        scale={1.08}
                        facing={-1}
                        pose={pushBack ? "reject" : "point"}
                        role={m.right_role}
                        expression="angry"
                        color={pal.ink}
                        accentColor={pal.danger}
                        frame={beatLocalFrame}
                        label={m.right_label}
                        labelBg={pal.danger}
                        labelColor="#FFFFFF"
                        speechBubble={pushBack ? "NO DEAL!" : "KEEP IT!"}
                        speechBg={pal.danger}
                        speechColor="#FFFFFF"
                    />
                </g>
            );
        }

        // === 8. 小さなミスからのドミノ連鎖崩壊 (domino_push) ===
        if (variant === "domino_push") {
            const dominos = [
                { x: 325, h: 110, w: 36, start: 0.16, lbl: "1 TINY BUG" },
                { x: 445, h: 175, w: 46, start: 0.34, lbl: "ERROR" },
                { x: 585, h: 250, w: 56, start: 0.52, lbl: "CRISIS" },
                { x: 745, h: 330, w: 68, start: 0.70, lbl: m.outcome_badge.slice(0, 10) },
            ];
            return (
                <g>
                    <line x1={50} y1={floorY} x2={890} y2={floorY} stroke={pal.ink} strokeWidth={5} />
                    <StickFigure
                        x={interpolate(phase1, [0, 1], [150, 225])}
                        y={floorY}
                        scale={1.04}
                        facing={1}
                        pose={p < 0.2 ? "walk" : "push"}
                        role={m.left_role}
                        expression="shock"
                        color={pal.ink}
                        accentColor={pal.accent}
                        frame={beatLocalFrame}
                        actionProgress={phase1}
                        label={m.left_label}
                        labelBg={pal.labelBg}
                        labelColor={pal.labelColor}
                    />
                    {dominos.map((d, i) => {
                        const fallP = interpolate(p, [d.start, d.start + 0.22], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
                        const deg = fallP * (i === 3 ? 68 : 48);
                        const fill = i === 3 ? pal.danger : i === 0 ? pal.accent : "#64748B";
                        return (
                            <g key={i} transform={`rotate(${deg.toFixed(1)} ${d.x} ${floorY})`}>
                                <rect x={d.x - d.w / 2} y={floorY - d.h} width={d.w} height={d.h} rx={8} fill={fill} stroke={pal.ink} strokeWidth={5} />
                                <text x={d.x} y={floorY - d.h - 14} textAnchor="middle" fill={pal.ink} fontSize={20} fontWeight={900} fontFamily="JetBrains Mono, monospace">
                                    {d.lbl}
                                </text>
                            </g>
                        );
                    })}
                </g>
            );
        }

        // === 9. 巨大格差シーソー爆飛び (scale_tip_push) ===
        if (variant === "scale_tip_push") {
            const dropY = interpolate(phase1, [0, 1], [150, 425]);
            const tipped = p >= 0.44;
            const boardDeg = tipped ? interpolate(phase2, [0, 1], [0, 18]) : 0;
            const launchY = tipped ? interpolate(phase2, [0, 1], [0, -96]) : 0;
            return (
                <g>
                    {/* 支点三角 */}
                    <polygon points="470,505 526,605 414,605" fill={pal.accent} stroke={pal.ink} strokeWidth={5} />
                    {/* 傾くシーソー板 */}
                    <g transform={`rotate(${boardDeg.toFixed(1)} 470 505)`}>
                        <rect x={140} y={492} width={660} height={24} rx={8} fill={pal.ink} />
                    </g>
                    {/* 左側：飛ばされる棒人間 */}
                    <StickFigure
                        x={225}
                        y={492 - (tipped ? 48 : 0) + launchY}
                        scale={1.02}
                        facing={1}
                        pose={tipped ? "shock" : "idle"}
                        role={m.left_role}
                        expression={tipped ? "shock" : "neutral"}
                        color={pal.ink}
                        accentColor={pal.accent}
                        frame={beatLocalFrame}
                        label={m.left_label}
                        labelBg={pal.labelBg}
                        labelColor={pal.labelColor}
                        speechBubble={tipped ? "WHOA!!" : undefined}
                        speechBg={pal.speechBg}
                        speechColor={pal.speechColor}
                    />
                    {/* 右側：ドスンと落ちてくる巨大オブジェクト */}
                    <MotionProp
                        name={m.prop_name || "jet"}
                        x={710}
                        y={tipped ? 488 : dropY}
                        scale={1.55}
                        inkColor={pal.ink}
                        accentColor={pal.accent}
                        dangerColor={pal.danger}
                        label={m.right_label}
                    />
                </g>
            );
        }

        // === 10. 1人の警告 vs 無視する集団 (crowd_vs_one) ===
        if (variant === "crowd_vs_one") {
            return (
                <g>
                    <line x1={50} y1={floorY} x2={890} y2={floorY} stroke={pal.ink} strokeWidth={5} />
                    <StickFigure
                        x={195}
                        y={floorY}
                        scale={1.1}
                        facing={1}
                        pose="megaphone"
                        role={m.left_role}
                        expression="angry"
                        color={pal.ink}
                        accentColor={pal.danger}
                        frame={beatLocalFrame}
                        label={m.left_label}
                        labelBg={pal.danger}
                        labelColor="#FFFFFF"
                        speechBubble="STOP! DANGER!"
                        speechBg={pal.danger}
                        speechColor="#FFFFFF"
                    />
                    <MotionProp name="megaphone" x={282} y={428} scale={0.78} inkColor={pal.ink} accentColor={pal.accent} dangerColor={pal.danger} />
                    {/* 広がる赤い警告音波 */}
                    {[1, 2, 3].map((r) => (
                        <path
                            key={r}
                            d={`M ${345 + r * 42},365 Q ${375 + r * 42},428 ${345 + r * 42},490`}
                            fill="none"
                            stroke={pal.danger}
                            strokeWidth={6}
                            opacity={p > r * 0.2 ? 0.85 : 0.15}
                        />
                    ))}
                    {/* 無視して背中を向ける3人の集団 */}
                    {[605, 705, 805].map((cx, idx) => (
                        <StickFigure
                            key={idx}
                            x={cx}
                            y={floorY}
                            scale={0.98}
                            facing={1}
                            pose="ignore"
                            role={m.right_role || "suit"}
                            expression="smug"
                            color={pal.ink}
                            accentColor={pal.mutedInk}
                            frame={beatLocalFrame + idx * 4}
                            label={idx === 1 ? m.right_label : undefined}
                            labelBg={pal.labelBg}
                            labelColor={pal.labelColor}
                        />
                    ))}
                </g>
            );
        }

        // === 11. ひらめき＆仕掛け起動 (eureka_plan) ===
        if (variant === "eureka_plan") {
            const lit = p >= 0.32;
            const gearDeg = beatLocalFrame * 5;
            return (
                <g>
                    <line x1={50} y1={floorY} x2={890} y2={floorY} stroke={pal.ink} strokeWidth={5} />
                    <StickFigure
                        x={245}
                        y={floorY}
                        scale={1.15}
                        facing={1}
                        pose={lit ? "celebrate" : "idle"}
                        role={m.left_role}
                        expression={lit ? "happy" : "neutral"}
                        color={pal.ink}
                        accentColor={pal.accent}
                        frame={beatLocalFrame}
                        label={m.left_label}
                        labelBg={pal.labelBg}
                        labelColor={pal.labelColor}
                    />
                    {/* 頭上でピカーンと光る電球 */}
                    {lit && (
                        <MotionProp
                            name="lightbulb"
                            x={245}
                            y={245}
                            scale={interpolate(phase2, [0, 0.35, 1], [0.5, 1.18, 1.05])}
                            inkColor={pal.ink}
                            accentColor={pal.accent}
                            dangerColor={pal.danger}
                        />
                    )}
                    {/* 右側：噛み合って回る歯車＆目標小道具 */}
                    <MotionProp name="gear" x={580} y={325} scale={1.1} rotate={gearDeg} inkColor={pal.ink} accentColor={pal.accent} />
                    <MotionProp name="gear" x={665} y={395} scale={0.85} rotate={-gearDeg * 1.3} inkColor={pal.ink} accentColor={pal.accent} />
                    <MotionProp
                        name={m.prop_name || "money"}
                        x={735}
                        y={485}
                        scale={1.15}
                        inkColor={pal.ink}
                        accentColor={pal.accent}
                        dangerColor={pal.danger}
                        label={m.right_label}
                    />
                </g>
            );
        }

        // === 12. 追跡・タイムリミット競争 (chase_or_race) ===
        const r1X = interpolate(p, [0, 1], [140, 760]);
        const r2X = interpolate(p, [0, 0.65, 1], [240, 560, 565]);
        const trapped = p >= 0.62;
        return (
            <g>
                <line x1={50} y1={floorY} x2={890} y2={floorY} stroke={pal.ink} strokeWidth={5} />
                {/* ゴール旗 */}
                <MotionProp name="flag" x={820} y={520} scale={1.0} inkColor={pal.ink} accentColor={pal.accent} dangerColor="#10B981" label="FINISH" />
                {/* 罠ブロック */}
                <rect x={545} y={540} width={54} height={45} rx={6} fill={pal.danger} stroke={pal.ink} strokeWidth={4} />
                <StickFigure
                    x={r1X}
                    y={floorY}
                    scale={1.0}
                    facing={1}
                    pose="run"
                    role={m.left_role}
                    expression="happy"
                    color={pal.ink}
                    accentColor={pal.accent}
                    frame={beatLocalFrame}
                    label={m.left_label}
                    labelBg={pal.labelBg}
                    labelColor={pal.labelColor}
                />
                <StickFigure
                    x={r2X}
                    y={floorY}
                    scale={1.0}
                    facing={1}
                    pose={trapped ? "shock" : "run"}
                    role={m.right_role}
                    expression={trapped ? "shock" : "angry"}
                    color={pal.ink}
                    accentColor={pal.danger}
                    frame={beatLocalFrame + 5}
                    label={m.right_label}
                    labelBg={pal.danger}
                    labelColor="#FFFFFF"
                />
            </g>
        );
    };

    return (
        <div style={{ position: "absolute", inset: 0, background: pal.outerBg, overflow: "hidden" }}>
            {/* メイン解説ボード枠（上部ヘッダー・下部字幕セーフゾーン完全遵守：Y=285..1310px） */}
            <div
                style={{
                    position: "absolute",
                    top: 285,
                    left: 52,
                    right: 52,
                    height: 985,
                    background: pal.boardBg,
                    border: `8px solid ${pal.boardBorder}`,
                    borderRadius: 24,
                    boxShadow: "0 34px 80px rgba(0,0,0,0.75)",
                    overflow: "hidden",
                    transform: `rotate(${rot}deg) scale(${interpolate(enter, [0, 1], [0.9, 1])})`,
                    opacity: enter,
                }}
            >
                {/* 背景グリッド／方眼線 */}
                <svg width={960} height={985} style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
                    {Array.from({ length: 24 }).map((_, i) => (
                        <line key={`mv-${i}`} x1={i * 42} y1={0} x2={i * 42} y2={985} stroke={pal.gridLine} strokeWidth={1.5} />
                    ))}
                    {Array.from({ length: 24 }).map((_, i) => (
                        <line key={`mh-${i}`} x1={0} y1={i * 42} x2={960} y2={i * 42} stroke={pal.gridLine} strokeWidth={1.5} />
                    ))}
                </svg>

                {/* ボード上部見出しバー */}
                <div
                    style={{
                        position: "relative",
                        zIndex: 3,
                        padding: "24px 32px 16px 32px",
                        borderBottom: `3px dashed ${pal.mutedInk}55`,
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                    }}
                >
                    <div
                        style={{
                            fontFamily: '"Anton", "Oswald", sans-serif',
                            fontSize: 44,
                            letterSpacing: 1.5,
                            color: pal.ink,
                            textTransform: "uppercase",
                        }}
                    >
                        {m.headline}
                    </div>
                    <div
                        style={{
                            background: pal.accent,
                            color: pal.boardBg === "#F8FAFC" || pal.boardBg === "#FCF8EC" ? "#FFFFFF" : "#090D16",
                            fontFamily: '"JetBrains Mono", monospace',
                            fontSize: 18,
                            fontWeight: 900,
                            padding: "6px 14px",
                            borderRadius: 8,
                            letterSpacing: 1.2,
                            whiteSpace: "nowrap",
                        }}
                    >
                        {pal.badgeTag}
                    </div>
                </div>

                {/* 中央：棒人間＆物理モーションキャンバス */}
                <svg width="100%" viewBox="0 0 940 690" style={{ position: "relative", zIndex: 4, display: "block" }}>
                    {renderScene()}
                </svg>

                {/* ボード下部：1行アクションキャプション */}
                <div
                    style={{
                        position: "absolute",
                        bottom: 24,
                        left: 30,
                        right: 30,
                        zIndex: 5,
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                        background: pal.boardBg === "#F8FAFC" || pal.boardBg === "#FCF8EC" ? "rgba(15,23,42,0.08)" : "rgba(255,255,255,0.08)",
                        borderRadius: 14,
                        padding: "14px 24px",
                    }}
                >
                    <div style={{ fontFamily: '"Montserrat", sans-serif', fontSize: 28, fontWeight: 900, color: pal.ink }}>
                        ▶ {m.action_caption}
                    </div>
                    <ImpactStamp
                        label={m.outcome_badge || "KEY MOVE"}
                        frame={beatLocalFrame}
                        triggerFrame={18}
                        fps={fps}
                        color={pal.danger}
                        rotateDeg={-6}
                    />
                </div>
            </div>
        </div>
    );
};
