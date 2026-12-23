/**
 * YouTubeチャンネル用ブランディング画像（アイコン・バナー）生成コンポーネント
 * - YouTube公式推奨解像度（アイコン: 1024x1024px、バナー: 2560x1440px）に完全準拠
 * - モバイル〜TVの全デバイスで切れない中央セーフエリア（1546x423px）内に要素を厳密配置
 */

import React, { useId, useMemo } from "react";
import { geoGraticule10, geoNaturalEarth1, geoPath } from "d3-geo";
import { AbsoluteFill } from "remotion";
import { feature } from "topojson-client";
import countriesTopo from "world-atlas/countries-110m.json";
import { CaptionFontLoader } from "./MotionCaptions";

export interface BannerProps {
    headline?: string;
    subline?: string;
}

/** チャンネル共通のミニマルな地球儀＆ターゲットピンシンボル（縮小表示に耐える幾何学精度の高い造形） */
const MinimalGlobeMark: React.FC<{ size: number }> = ({ size }) => {
    const uid = useId().replace(/:/g, "");
    const strokeGradId = `globeStroke-${uid}`;
    const pinGlowId = `pinGlow-${uid}`;
    const clipId = `globeInner-${uid}`;

    return (
        <svg width={size} height={size} viewBox="0 0 512 512" fill="none">
            <defs>
                <linearGradient id={strokeGradId} x1="90" y1="90" x2="420" y2="420" gradientUnits="userSpaceOnUse">
                    <stop offset="0%" stopColor="#F8FAFC" />
                    <stop offset="100%" stopColor="#38BDF8" />
                </linearGradient>
                <radialGradient id={pinGlowId} cx="50%" cy="50%" r="50%">
                    <stop offset="0%" stopColor="#EF4444" stopOpacity="0.52" />
                    <stop offset="100%" stopColor="#EF4444" stopOpacity="0" />
                </radialGradient>
                {/* 内部の緯線・経線が外周リングからはみ出さないよう厳密クリップ */}
                <clipPath id={clipId}>
                    <circle cx="256" cy="256" r="168" />
                </clipPath>
            </defs>

            {/* 清潔感のある最小限の緯線・経線 */}
            <g clipPath={`url(#${clipId})`}>
                <ellipse cx="256" cy="256" rx="84" ry="172" stroke="#94A3B8" strokeOpacity="0.72" strokeWidth="14" />
                <line x1="256" y1="70" x2="256" y2="442" stroke="#94A3B8" strokeOpacity="0.42" strokeWidth="11" />
                <line x1="70" y1="256" x2="442" y2="256" stroke="#94A3B8" strokeOpacity="0.72" strokeWidth="14" />
                <path d="M 76 164 Q 256 202 436 164" stroke="#38BDF8" strokeOpacity="0.48" strokeWidth="11" fill="none" />
                <path d="M 76 348 Q 256 310 436 348" stroke="#38BDF8" strokeOpacity="0.48" strokeWidth="11" fill="none" />
            </g>

            {/* 地球儀外周リング */}
            <circle cx="256" cy="256" r="172" stroke={`url(#${strokeGradId})`} strokeWidth="22" />

            {/* 秘密の座標を示すシンプルなレッドピンアクセント */}
            <circle cx="334" cy="182" r="56" fill={`url(#${pinGlowId})`} />
            <circle cx="334" cy="182" r="34" stroke="#EF4444" strokeOpacity="0.58" strokeWidth="6" />
            <circle cx="334" cy="182" r="20" fill="#EF4444" stroke="#070D19" strokeWidth="7" />
            <circle cx="334" cy="182" r="7" fill="#F8FAFC" />
        </svg>
    );
};

/** 1. YouTube プロフィールアイコン（1024x1024px・円形クロップ＆極小表示対応・文字なしシンプル版） */
export const YouTubeIcon: React.FC = () => {
    return (
        <AbsoluteFill
            style={{
                background: "radial-gradient(circle at 38% 35%, #122340 0%, #070D19 72%, #040811 100%)",
                alignItems: "center",
                justifyContent: "center",
            }}
        >
            {/* 背景に極薄の経緯度グリッド感を加える同心円リング */}
            <svg width="1024" height="1024" viewBox="0 0 1024 1024" style={{ position: "absolute", inset: 0 }}>
                <circle cx="512" cy="512" r="436" fill="none" stroke="#38BDF8" strokeOpacity="0.08" strokeWidth="2" />
                <circle
                    cx="512"
                    cy="512"
                    r="364"
                    fill="none"
                    stroke="#38BDF8"
                    strokeOpacity="0.12"
                    strokeWidth="2"
                    strokeDasharray="8 14"
                />
            </svg>
            <MinimalGlobeMark size={620} />
        </AbsoluteFill>
    );
};

/** 共有の世界地図ミニマル背景レイヤー（バナー2560x1440用・段差ゼロのシームレス設計） */
const MinimalWorldMapBackdrop: React.FC<{ softCenterMask?: boolean }> = ({ softCenterMask = false }) => {
    const uid = useId().replace(/:/g, "");
    const { landPaths, graticulePath, pinPoints, arcPath } = useMemo(() => {
        const topo = countriesTopo as unknown as {
            objects: { countries: Parameters<typeof feature>[1] };
        };
        const geo = feature(
            countriesTopo as unknown as Parameters<typeof feature>[0],
            topo.objects.countries
        ) as unknown as { features: Array<{ geometry: unknown }> };

        const proj = geoNaturalEarth1().fitExtent(
            [
                [140, 180],
                [2420, 1260],
            ],
            geo as never
        );
        const pathGen = geoPath(proj);

        const paths: string[] = [];
        for (const f of geo.features) {
            const d = pathGen(f as never);
            if (d) paths.push(d);
        }

        const grat = pathGen(geoGraticule10() as never) || "";

        // 実在ミステリー地点の控えめな座標ピン（バナーセーフ帯周辺に自然に配置）
        const coords: Array<[number, number]> = [
            [33.74, 21.87], // ビル・タウィール
            [15.65, 78.22], // スヴァールバル
            [-64.75, 32.3], // バミューダ付近
            [139.69, 35.68], // 東アジア基準点
        ];
        const pts = coords
            .map((c) => proj(c))
            .filter((p): p is [number, number] => Array.isArray(p));

        let arc = "";
        if (pts.length >= 3) {
            const [x1, y1] = pts[0];
            const [x2, y2] = pts[2];
            const cx = (x1 + x2) / 2;
            const cy = Math.min(y1, y2) - 105;
            arc = `M ${x2} ${y2} Q ${cx} ${cy} ${x1} ${y1}`;
        }

        return { landPaths: paths, graticulePath: grat, pinPoints: pts, arcPath: arc };
    }, []);

    return (
        <svg width="2560" height="1440" viewBox="0 0 2560 1440" style={{ position: "absolute", inset: 0 }}>
            <defs>
                <radialGradient id={`bannerGlow-${uid}`} cx="50%" cy="50%" r="58%">
                    <stop offset="0%" stopColor="#13294B" stopOpacity="0.90" />
                    <stop offset="65%" stopColor="#091324" stopOpacity="0.96" />
                    <stop offset="100%" stopColor="#050A14" stopOpacity="1" />
                </radialGradient>
                <radialGradient id={`vignette-${uid}`} cx="50%" cy="50%" r="62%">
                    <stop offset="52%" stopColor="#050A14" stopOpacity="0" />
                    <stop offset="100%" stopColor="#030710" stopOpacity="0.86" />
                </radialGradient>
                {/* 文字視認性を高めるため、クッキリした帯ではなく上下になめらかに消えるマスク */}
                <linearGradient id={`softBand-${uid}`} x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#060B16" stopOpacity="0" />
                    <stop offset="32%" stopColor="#060B16" stopOpacity="0.22" />
                    <stop offset="50%" stopColor="#060B16" stopOpacity="0.62" />
                    <stop offset="68%" stopColor="#060B16" stopOpacity="0.22" />
                    <stop offset="100%" stopColor="#060B16" stopOpacity="0" />
                </linearGradient>
            </defs>

            <rect width="2560" height="1440" fill={`url(#bannerGlow-${uid})`} />

            {/* 極薄の緯度経度グリッド */}
            <path d={graticulePath} fill="none" stroke="#38BDF8" strokeOpacity="0.065" strokeWidth="1.5" />

            {/* シンプルで上品な大陸シルエット */}
            {landPaths.map((d, idx) => (
                <path key={idx} d={d} fill="#14233C" stroke="#26406B" strokeWidth="1.2" />
            ))}

            {/* 控えめな航路アークと座標ポイント */}
            {arcPath && (
                <path
                    d={arcPath}
                    fill="none"
                    stroke="#38BDF8"
                    strokeOpacity="0.28"
                    strokeWidth="2.5"
                    strokeDasharray="7 9"
                />
            )}
            {pinPoints.map(([px, py], i) => (
                <g key={i}>
                    <circle cx={px} cy={py} r="15" fill="#EF4444" fillOpacity="0.16" />
                    <circle cx={px} cy={py} r="5.5" fill="#EF4444" />
                </g>
            ))}

            <rect width="2560" height="1440" fill={`url(#vignette-${uid})`} />
            {softCenterMask && <rect x="0" y="340" width="2560" height="760" fill={`url(#softBand-${uid})`} />}
        </svg>
    );
};

/** 2. YouTube チャンネルバナー A：文字なし・アイコン重複なしの究極クリーン地図版（2560x1440px） */
export const YouTubeBannerClean: React.FC = () => {
    return (
        <AbsoluteFill style={{ backgroundColor: "#050A14", alignItems: "center", justifyContent: "center" }}>
            <MinimalWorldMapBackdrop softCenterMask={false} />
            {/* チャンネルプロフィールアイコンと被らないよう、セーフエリア中央に細い水平デザインラインと赤緯ポイントのみ配置 */}
            <div
                style={{
                    position: "relative",
                    width: 1180,
                    height: 80,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    gap: 24,
                }}
            >
                <div style={{ flex: 1, height: 1.5, background: "linear-gradient(90deg, transparent, rgba(56,189,248,0.42))" }} />
                <div
                    style={{
                        width: 12,
                        height: 12,
                        borderRadius: "50%",
                        backgroundColor: "#EF4444",
                        boxShadow: "0 0 18px rgba(239, 68, 68, 0.85)",
                    }}
                />
                <div style={{ flex: 1, height: 1.5, background: "linear-gradient(270deg, transparent, rgba(56,189,248,0.42))" }} />
            </div>
        </AbsoluteFill>
    );
};

/** 3. YouTube チャンネルバナー B：シンプルタイポグラフィ版（2560x1440px） */
export const YouTubeBannerTitle: React.FC<BannerProps> = ({
    headline = "HIDDEN BORDERS",
    subline = "UNTOLD MYSTERIES ON THE WORLD MAP",
}) => {
    return (
        <AbsoluteFill style={{ backgroundColor: "#050A14", alignItems: "center", justifyContent: "center" }}>
            <CaptionFontLoader />
            <MinimalWorldMapBackdrop softCenterMask={true} />

            {/* モバイル〜TV全対応の安全な中央枠（最大幅 1260px x 300px） */}
            <div
                style={{
                    position: "relative",
                    width: 1260,
                    height: 300,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    gap: 44,
                }}
            >
                <div
                    style={{
                        width: 164,
                        height: 164,
                        borderRadius: "50%",
                        background: "rgba(7, 13, 25, 0.90)",
                        border: "2px solid rgba(56, 189, 248, 0.35)",
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "center",
                        boxShadow: "0 16px 40px rgba(0, 0, 0, 0.55)",
                        flexShrink: 0,
                    }}
                >
                    <MinimalGlobeMark size={126} />
                </div>

                <div style={{ display: "flex", flexDirection: "column", justifyContent: "center" }}>
                    <div
                        style={{
                            fontFamily: '"Montserrat", "Segoe UI", Arial, sans-serif',
                            fontWeight: 900,
                            fontSize: 72,
                            letterSpacing: "0.08em",
                            lineHeight: 1.05,
                            color: "#F8FAFC",
                            textShadow: "0 6px 24px rgba(0,0,0,0.65)",
                        }}
                    >
                        {headline}
                    </div>
                    <div
                        style={{
                            display: "flex",
                            alignItems: "center",
                            gap: 16,
                            marginTop: 14,
                        }}
                    >
                        <div style={{ width: 34, height: 3, backgroundColor: "#EF4444", borderRadius: 2 }} />
                        <div
                            style={{
                                fontFamily: '"Montserrat", "Segoe UI", Arial, sans-serif',
                                fontWeight: 700,
                                fontSize: 21,
                                letterSpacing: "0.24em",
                                color: "#CBD5E1",
                            }}
                        >
                            {subline}
                        </div>
                    </div>
                </div>
            </div>
        </AbsoluteFill>
    );
};

/** Ch.2 (Vault & Loophole) シンボルマーク：金庫リング＋急落チャート矢印 */
const VaultMark: React.FC<{ size: number }> = ({ size }) => (
    <svg width={size} height={size} viewBox="0 0 512 512" fill="none">
        <circle cx="256" cy="256" r="184" stroke="#10B981" strokeWidth="20" strokeOpacity="0.88" />
        <circle cx="256" cy="256" r="144" stroke="#34D399" strokeWidth="6" strokeDasharray="16 14" strokeOpacity="0.55" />
        <polyline
            points="128,312 196,246 252,272 318,176 382,326"
            stroke="#EF4444"
            strokeWidth="22"
            strokeLinecap="round"
            strokeLinejoin="round"
        />
        <circle cx="318" cy="176" r="18" fill="#FACC15" stroke="#070B09" strokeWidth="6" />
        <circle cx="382" cy="326" r="20" fill="#EF4444" stroke="#FFFFFF" strokeWidth="6" />
    </svg>
);

export const VaultLoopholeIcon: React.FC = () => (
    <AbsoluteFill
        style={{
            background: "radial-gradient(circle at 38% 34%, #102A1E 0%, #070B09 74%, #030605 100%)",
            alignItems: "center",
            justifyContent: "center",
        }}
    >
        <VaultMark size={640} />
    </AbsoluteFill>
);

export const VaultLoopholeBanner: React.FC<BannerProps> = ({
    headline = "VAULT & LOOPHOLE",
    subline = "CORPORATE DOWNFALLS, MONEY TRAPS & LEGAL BACKFIRES",
}) => (
    <AbsoluteFill
        style={{
            background: "radial-gradient(circle at 50% 45%, #122B20 0%, #070B09 78%)",
            alignItems: "center",
            justifyContent: "center",
        }}
    >
        <CaptionFontLoader />
        <div style={{ display: "flex", alignItems: "center", gap: 46 }}>
            <VaultMark size={184} />
            <div>
                <div
                    style={{
                        fontFamily: '"Oswald", "Montserrat", sans-serif',
                        fontWeight: 700,
                        fontSize: 88,
                        letterSpacing: "0.08em",
                        color: "#F8FAFC",
                        lineHeight: 1.02,
                    }}
                >
                    {headline}
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: 16, marginTop: 14 }}>
                    <div style={{ width: 40, height: 4, background: "#10B981" }} />
                    <div
                        style={{
                            fontFamily: '"JetBrains Mono", monospace',
                            fontSize: 22,
                            fontWeight: 700,
                            letterSpacing: "0.18em",
                            color: "#34D399",
                        }}
                    >
                        {subline}
                    </div>
                </div>
            </div>
        </div>
    </AbsoluteFill>
);

/** Ch.3 (Edge of Failure) シンボルマーク：青焼きクロスヘア＋限界警告デルタ */
const FailureMark: React.FC<{ size: number }> = ({ size }) => (
    <svg width={size} height={size} viewBox="0 0 512 512" fill="none">
        <circle cx="256" cy="256" r="184" stroke="#38BDF8" strokeWidth="14" strokeOpacity="0.7" />
        <line x1="256" y1="48" x2="256" y2="464" stroke="#38BDF8" strokeWidth="4" strokeOpacity="0.32" />
        <line x1="48" y1="256" x2="464" y2="256" stroke="#38BDF8" strokeWidth="4" strokeOpacity="0.32" />
        <polygon
            points="256,112 396,356 116,356"
            stroke="#F97316"
            strokeWidth="22"
            strokeLinejoin="round"
            fill="rgba(249, 115, 22, 0.16)"
        />
        <line x1="256" y1="192" x2="256" y2="274" stroke="#F8FAFC" strokeWidth="22" strokeLinecap="round" />
        <circle cx="256" cy="316" r="14" fill="#FACC15" />
    </svg>
);

export const EdgeFailureIcon: React.FC = () => (
    <AbsoluteFill
        style={{
            background: "radial-gradient(circle at 40% 35%, #0D3566 0%, #071A33 72%, #040E1D 100%)",
            alignItems: "center",
            justifyContent: "center",
        }}
    >
        <FailureMark size={640} />
    </AbsoluteFill>
);

export const EdgeFailureBanner: React.FC<BannerProps> = ({
    headline = "EDGE OF FAILURE",
    subline = "ENGINEERING DISASTERS, SPACE RESCUES & EXTREME SURVIVAL",
}) => (
    <AbsoluteFill
        style={{
            background: "radial-gradient(circle at 50% 45%, #0D3566 0%, #071A33 78%)",
            alignItems: "center",
            justifyContent: "center",
        }}
    >
        <CaptionFontLoader />
        <div style={{ display: "flex", alignItems: "center", gap: 46 }}>
            <FailureMark size={184} />
            <div>
                <div
                    style={{
                        fontFamily: '"Bebas Neue", "Montserrat", sans-serif',
                        fontWeight: 700,
                        fontSize: 108,
                        letterSpacing: "0.1em",
                        color: "#F0F9FF",
                        lineHeight: 0.96,
                    }}
                >
                    {headline}
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: 16, marginTop: 12 }}>
                    <div style={{ width: 40, height: 4, background: "#F97316" }} />
                    <div
                        style={{
                            fontFamily: '"JetBrains Mono", monospace',
                            fontSize: 22,
                            fontWeight: 700,
                            letterSpacing: "0.16em",
                            color: "#BAE6FD",
                        }}
                    >
                        {subline}
                    </div>
                </div>
            </div>
        </div>
    </AbsoluteFill>
);

