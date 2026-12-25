/**
 * V7 動く物理小道具（プロップ）SVGライブラリ (MotionProps)
 * - 戦闘機・ロケット・小切手・札束・契約書・木槌・ボルト・橋・大企業ビル・旗・飛行機・潜水艇・電球・メガホン・歯車・ドミノ
 * - すべて超軽量な純粋SVGパス（filter不使用）で1フレーム数ミリ秒描画＆将来無限に追加可能
 */

import React from "react";

export interface MotionPropProps {
    name: string;
    x: number;
    y: number;
    scale?: number;
    rotate?: number;
    inkColor?: string;
    accentColor?: string;
    dangerColor?: string;
    label?: string;
}

export const MotionProp: React.FC<MotionPropProps> = ({
    name,
    x,
    y,
    scale = 1,
    rotate = 0,
    inkColor = "#0F172A",
    accentColor = "#FACC15",
    dangerColor = "#EF4444",
    label,
}) => {
    const k = (name || "money").toLowerCase();

    return (
        <g transform={`translate(${x.toFixed(1)}, ${y.toFixed(1)}) rotate(${rotate.toFixed(1)}) scale(${scale.toFixed(2)})`}>
            {k === "jet" && (
                <g>
                    {/* アフターバーナー噴射炎 */}
                    <polygon points="-78,0 -116,-14 -102,0 -116,14" fill="#F97316" />
                    <polygon points="-76,0 -98,-8 -90,0 -98,8" fill="#FEF08A" />
                    {/* 戦闘機胴体＆主翼 */}
                    <path d="M -72,-10 L 42,-12 L 88,0 L 42,14 L -72,12 Z" fill="#64748B" stroke={inkColor} strokeWidth={5} strokeLinejoin="round" />
                    <polygon points="-14,-12 -42,-58 -8,-12" fill="#475569" stroke={inkColor} strokeWidth={4.5} strokeLinejoin="round" />
                    <polygon points="-14,12 -42,58 -8,12" fill="#475569" stroke={inkColor} strokeWidth={4.5} strokeLinejoin="round" />
                    <polygon points="-58,-10 -76,-34 -44,-10" fill="#334155" stroke={inkColor} strokeWidth={4} />
                    <ellipse cx={28} cy={-3} rx={20} ry={7} fill="#38BDF8" stroke={inkColor} strokeWidth={3.5} />
                </g>
            )}

            {k === "rocket" && (
                <g>
                    <polygon points="-54,0 -98,-18 -82,0 -98,18" fill="#F97316" />
                    <polygon points="-54,0 -78,-9 -68,0 -78,9" fill="#FEF08A" />
                    <path d="M -52,-22 L 26,-22 Q 66,-16 84,0 Q 66,16 26,22 L -52,22 Z" fill="#F8FAFC" stroke={inkColor} strokeWidth={5} />
                    <polygon points="-28,-22 -58,-48 -46,-22" fill={dangerColor} stroke={inkColor} strokeWidth={4} />
                    <polygon points="-28,22 -58,48 -46,22" fill={dangerColor} stroke={inkColor} strokeWidth={4} />
                    <circle cx={12} cy={0} r={12} fill="#38BDF8" stroke={inkColor} strokeWidth={4} />
                </g>
            )}

            {k === "plane" && (
                <g>
                    <path d="M -68,-10 L 45,-12 Q 78,-10 86,2 Q 78,12 45,12 L -68,10 Z" fill="#F8FAFC" stroke={inkColor} strokeWidth={5} />
                    <polygon points="-6,-10 -24,-58 14,-10" fill="#CBD5E1" stroke={inkColor} strokeWidth={4} />
                    <polygon points="-6,10 -24,58 14,10" fill="#CBD5E1" stroke={inkColor} strokeWidth={4} />
                    <polygon points="-52,-10 -70,-34 -38,-10" fill={dangerColor} stroke={inkColor} strokeWidth={4} />
                </g>
            )}

            {k === "check" && (
                <g>
                    <rect x={-78} y={-44} width={156} height={88} rx={10} fill="#D1FAE5" stroke="#065F46" strokeWidth={5.5} />
                    <line x1={-60} y1={-16} x2={22} y2={-16} stroke="#065F46" strokeWidth={4} />
                    <line x1={-60} y1={6} x2={56} y2={6} stroke="#065F46" strokeWidth={4} />
                    <rect x={28} y={-30} width={36} height={24} rx={4} fill="#FFFFFF" stroke="#065F46" strokeWidth={3} />
                    <text x={46} y={-11} textAnchor="middle" fill="#065F46" fontSize={18} fontWeight={900} fontFamily="monospace">
                        $
                    </text>
                    <text x={-58} y={32} fill="#065F46" fontSize={15} fontWeight={900} fontFamily="monospace">
                        CHECK ⑆001
                    </text>
                </g>
            )}

            {k === "money" && (
                <g>
                    <rect x={-64} y={-30} width={128} height={66} rx={10} fill="#15803D" stroke={inkColor} strokeWidth={5} />
                    <rect x={-56} y={-40} width={112} height={62} rx={8} fill="#22C55E" stroke={inkColor} strokeWidth={5} />
                    <rect x={-16} y={-40} width={32} height={62} fill={accentColor} stroke={inkColor} strokeWidth={4} />
                    <text x={0} y={2} textAnchor="middle" fill={inkColor} fontSize={34} fontWeight={900} fontFamily="Anton, sans-serif">
                        $
                    </text>
                </g>
            )}

            {k === "contract" && (
                <g>
                    <rect x={-52} y={-64} width={104} height={128} rx={8} fill="#FEFCE8" stroke={inkColor} strokeWidth={5} />
                    <line x1={-34} y1={-36} x2={34} y2={-36} stroke={inkColor} strokeWidth={5} />
                    <line x1={-34} y1={-16} x2={28} y2={-16} stroke="#64748B" strokeWidth={4} />
                    <line x1={-34} y1={2} x2={34} y2={2} stroke={dangerColor} strokeWidth={6} />
                    <line x1={-34} y1={22} x2={22} y2={22} stroke="#64748B" strokeWidth={4} />
                    <circle cx={26} cy={40} r={14} fill={dangerColor} opacity={0.85} />
                </g>
            )}

            {k === "gavel" && (
                <g>
                    <line x1={-50} y1={42} x2={22} y2={-14} stroke="#92400E" strokeWidth={12} strokeLinecap="round" />
                    <rect x={-8} y={-50} width={64} height={34} rx={8} fill="#B45309" stroke={inkColor} strokeWidth={5} transform="rotate(-38 22 -28)" />
                </g>
            )}

            {k === "bolt" && (
                <g>
                    <rect x={-26} y={-56} width={52} height={24} rx={5} fill="#94A3B8" stroke={inkColor} strokeWidth={5} />
                    <rect x={-14} y={-32} width={28} height={82} rx={4} fill="#CBD5E1" stroke={inkColor} strokeWidth={5} />
                    <line x1={-14} y1={-8} x2={14} y2={0} stroke={inkColor} strokeWidth={3.5} />
                    <line x1={-14} y1={12} x2={14} y2={20} stroke={inkColor} strokeWidth={3.5} />
                    <line x1={-14} y1={32} x2={14} y2={40} stroke={inkColor} strokeWidth={3.5} />
                </g>
            )}

            {k === "bridge" && (
                <g>
                    <rect x={-96} y={6} width={192} height={18} rx={4} fill="#64748B" stroke={inkColor} strokeWidth={5} />
                    <rect x={-64} y={-44} width={16} height={50} fill="#475569" stroke={inkColor} strokeWidth={4} />
                    <rect x={48} y={-44} width={16} height={50} fill="#475569" stroke={inkColor} strokeWidth={4} />
                    <path d="M -92,6 Q -56,-48 0,-4 Q 56,-48 92,6" fill="none" stroke={accentColor} strokeWidth={5} />
                </g>
            )}

            {k === "building" && (
                <g>
                    <rect x={-54} y={-88} width={108} height={154} rx={8} fill="#334155" stroke={inkColor} strokeWidth={5.5} />
                    {[-32, -8, 16].map((wx) =>
                        [-66, -38, -10, 18].map((wy) => (
                            <rect key={`${wx}_${wy}`} x={wx} y={wy} width={16} height={18} rx={2} fill={accentColor} opacity={0.88} />
                        ))
                    )}
                </g>
            )}

            {k === "flag" && (
                <g>
                    <line x1={-28} y1={62} x2={-28} y2={-62} stroke={inkColor} strokeWidth={7} strokeLinecap="round" />
                    <path d="M -26,-58 Q 14,-70 46,-54 L 46,-14 Q 14,-28 -26,-16 Z" fill={dangerColor} stroke={inkColor} strokeWidth={4.5} />
                    <circle cx={-28} cy={-64} r={7} fill={accentColor} stroke={inkColor} strokeWidth={3} />
                </g>
            )}

            {k === "submarine" && (
                <g>
                    <rect x={-14} y={-50} width={28} height={26} rx={6} fill="#F59E0B" stroke={inkColor} strokeWidth={4.5} />
                    <ellipse cx={0} cy={0} rx={76} ry={32} fill="#FACC15" stroke={inkColor} strokeWidth={5.5} />
                    <circle cx={36} cy={0} r={14} fill="#38BDF8" stroke={inkColor} strokeWidth={4} />
                    <circle cx={0} cy={0} r={11} fill="#38BDF8" stroke={inkColor} strokeWidth={4} />
                </g>
            )}

            {k === "lightbulb" && (
                <g>
                    <circle cx={0} cy={-16} r={34} fill="#FEF08A" stroke={inkColor} strokeWidth={5} />
                    <rect x={-16} y={18} width={32} height={22} rx={5} fill="#94A3B8" stroke={inkColor} strokeWidth={4.5} />
                    <line x1={0} y1={-66} x2={0} y2={-82} stroke="#F59E0B" strokeWidth={6} strokeLinecap="round" />
                    <line x1={-46} y1={-48} x2={-58} y2={-60} stroke="#F59E0B" strokeWidth={6} strokeLinecap="round" />
                    <line x1={46} y1={-48} x2={58} y2={-60} stroke="#F59E0B" strokeWidth={6} strokeLinecap="round" />
                    <line x1={-56} y1={-12} x2={-72} y2={-12} stroke="#F59E0B" strokeWidth={6} strokeLinecap="round" />
                    <line x1={56} y1={-12} x2={72} y2={-12} stroke="#F59E0B" strokeWidth={6} strokeLinecap="round" />
                </g>
            )}

            {k === "megaphone" && (
                <g>
                    <polygon points="-38,-12 36,-38 36,34 -38,12" fill={dangerColor} stroke={inkColor} strokeWidth={5} strokeLinejoin="round" />
                    <rect x={-26} y={12} width={16} height={32} rx={4} fill={inkColor} />
                    <path d="M 50,-22 Q 66,0 50,22" fill="none" stroke={accentColor} strokeWidth={6} strokeLinecap="round" />
                    <path d="M 66,-34 Q 88,0 66,34" fill="none" stroke={accentColor} strokeWidth={6} strokeLinecap="round" />
                </g>
            )}

            {k === "gear" && (
                <g>
                    <circle cx={0} cy={0} r={42} fill="#64748B" stroke={inkColor} strokeWidth={5} strokeDasharray="16 10" />
                    <circle cx={0} cy={0} r={18} fill="#FFFFFF" stroke={inkColor} strokeWidth={5} />
                </g>
            )}

            {k === "domino" && (
                <g>
                    <rect x={-28} y={-56} width={56} height={112} rx={8} fill="#F8FAFC" stroke={inkColor} strokeWidth={5} />
                    <line x1={-22} y1={0} x2={22} y2={0} stroke={inkColor} strokeWidth={4} />
                    <circle cx={0} cy={-28} r={7} fill={dangerColor} />
                    <circle cx={-10} cy={22} r={6} fill={inkColor} />
                    <circle cx={10} cy={36} r={6} fill={inkColor} />
                </g>
            )}

            {/* デフォルト汎用フォールバック（未知prop名でも落ちずにスターバッジ表示） */}
            {![
                "jet",
                "rocket",
                "plane",
                "check",
                "money",
                "contract",
                "gavel",
                "bolt",
                "bridge",
                "building",
                "flag",
                "submarine",
                "lightbulb",
                "megaphone",
                "gear",
                "domino",
            ].includes(k) && (
                <g>
                    <rect x={-52} y={-40} width={104} height={80} rx={14} fill={accentColor} stroke={inkColor} strokeWidth={5} />
                    <text x={0} y={10} textAnchor="middle" fill={inkColor} fontSize={28} fontWeight={900}>
                        !
                    </text>
                </g>
            )}

            {label && (() => {
                const isLight = inkColor.toUpperCase() === "#F8FAFC" || inkColor.toUpperCase() === "#F0F9FF" || inkColor.toUpperCase() === "#FFFFFF";
                const lblBg = isLight ? accentColor : inkColor;
                const lblTxt = isLight ? "#090D16" : "#FFFFFF";
                return (
                    <g transform="translate(0, 74)">
                        <rect x={-Math.max(58, label.length * 8 + 18)} y={-18} width={Math.max(116, label.length * 16 + 36)} height={34} rx={8} fill={lblBg} />
                        <text x={0} y={6} textAnchor="middle" fill={lblTxt} fontSize={20} fontWeight={900} fontFamily="JetBrains Mono, sans-serif">
                            {label.toUpperCase()}
                        </text>
                    </g>
                );
            })()}
        </g>
    );
};
