/**
 * V6 実写写真・映像アーカイブステージ (archive_collage) — 表現10倍化（全10バリアント）
 * 1.  full_bleed_callout   : 0秒開幕の主役！全面フルブリード実写ズーム＋手描き赤矢印＆ラベル
 * 2.  torn_magazine_cutout : Vox流ギザギザ破れフチ写真＋12fpsジッター＋背面巨大スクロール文字
 * 3.  spotlight_dim_zoom   : 全面暗転＋スポットライト窓だけ明るく拡大フォーカス＋注釈線
 * 4.  corkboard_red_string : コルクボード上の複数写真を画鋲＆真っ赤な捜査糸で接続
 * 5.  contact_sheet_strip  : 35mm映画フィルムストリップ高速コマ送り→主役コマ拡大停止
 * 6.  crt_tv_broadcast     : レトロブラウン管TVモニター枠＋走査線＋RECタイムコード
 * 7.  cctv_viewfinder      : 監視カメラ／望遠スコープ画面（四隅ブラケット・クロスヘア・HUD）
 * 8.  parallax_depth_card  : 背面巨大3Dタイポグラフィ＋手前3D傾斜無枠写真パララックス
 * 9.  before_after_slider  : 中央ハンドルバーが左右スワイプして2枚（または過去/現在）を比較
 * 10. polaroid_evidence    : ポラロイド証拠写真（1動画最大1回・傾きランダム化）
 */

import React from "react";
import { Img, interpolate, spring, staticFile } from "remotion";
import { GeoTheme } from "./themes";
import { GeoBeat, MediaAsset, TopicGeoMeta } from "./types";
import {
    DRAW_EASE,
    HandDrawnArrow,
    HandDrawnCircle,
    jitterOffset,
    jitterRot,
    SNAP_EASE,
    StageBackdrop,
    stutterFrame,
    TORN_PAPER_CLIP_A,
    TORN_PAPER_CLIP_B,
} from "./VisualFX";

export const ArchiveStage: React.FC<{
    beat: GeoBeat;
    mediaManifest: MediaAsset[];
    geoMeta: TopicGeoMeta;
    theme: GeoTheme;
    frame: number;
    beatLocalFrame: number;
    beatDurationFrames: number;
    fps: number;
}> = ({ beat, mediaManifest, geoMeta, theme, frame, beatLocalFrame, beatDurationFrames, fps }) => {
    const primaryAsset =
        mediaManifest.find((m) => m.media_id === beat.archive_media_id) ||
        mediaManifest[0] ||
        null;

    const otherAssets = mediaManifest.filter((m) => m.media_id !== primaryAsset?.media_id);
    const secondaryAsset =
        otherAssets.length > 0 ? otherAssets[beat.beat_id % otherAssets.length] : primaryAsset;
    const tertiaryAsset =
        otherAssets.length > 1 ? otherAssets[(beat.beat_id + 1) % otherAssets.length] : secondaryAsset;

    const variant = (beat.visual_variant || (beat.beat_id === 1 ? "full_bleed_callout" : "torn_magazine_cutout")).toLowerCase();
    const captionFull = (beat.archive_caption || primaryAsset?.suggested_caption || geoMeta.category || "ARCHIVE EVIDENCE").toUpperCase();
    const subtext = (beat.visual_subtext || beat.top_banner || geoMeta.category || "VERIFIED FOOTAGE").toUpperCase();
    const creditText = primaryAsset ? `WIKIMEDIA (${primaryAsset.license})` : "ARCHIVE";
    const isCenterImpact = beat.caption_style === "center_impact";

    const progress = interpolate(beatLocalFrame, [0, Math.max(1, beatDurationFrames)], [0, 1], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
    });
    const enterSpring = spring({ frame: beatLocalFrame, fps, config: { damping: 15, stiffness: 150 } });
    const midTrigger = Math.round(beatDurationFrames * 0.42);
    const secondHalf = Math.max(0, beatLocalFrame - midTrigger);
    const drawP = interpolate(beatLocalFrame, [8, 24], [0, 1], {
        easing: DRAW_EASE,
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
    });
    const sf = stutterFrame(beatLocalFrame, 3);
    const jRot = jitterRot(beatLocalFrame, beat.beat_id, 0.9);
    const jPos = jitterOffset(beatLocalFrame, beat.beat_id, 3.0);

    const renderPhoto = (asset: MediaAsset | null, style?: React.CSSProperties) =>
        asset ? (
            <Img
                src={staticFile(`media/${asset.filename}`)}
                style={{ width: "100%", height: "100%", objectFit: "cover", ...style }}
            />
        ) : (
            <div
                style={{
                    width: "100%",
                    height: "100%",
                    background: theme.bgSecondary,
                    display: "flex",
                    justifyContent: "center",
                    alignItems: "center",
                    color: theme.textMuted,
                    fontSize: 34,
                    fontWeight: 900,
                }}
            >
                {captionFull}
            </div>
        );

    // === 1. フルブリード全面シネマ＋手描き赤矢印 (full_bleed_callout) — 0秒開幕の主役！ ===
    if (variant === "full_bleed_callout") {
        const heroZoom = interpolate(progress, [0, 1], [1.06, 1.24]);
        const heroPanX = interpolate(progress, [0, 1], [-18, 18]);
        const tagPop = spring({ frame: Math.max(0, beatLocalFrame - 6), fps, config: { damping: 13, stiffness: 185 } });
        return (
            <div style={{ position: "absolute", inset: 0, background: "#020617", overflow: "hidden" }}>
                {renderPhoto(primaryAsset, {
                    transform: `scale(${heroZoom}) translateX(${heroPanX}px)`,
                })}
                {/* 上下映画ビネット */}
                <div
                    style={{
                        position: "absolute",
                        inset: 0,
                        background:
                            "linear-gradient(180deg, rgba(2,6,23,0.62) 0%, rgba(2,6,23,0.08) 28%, rgba(2,6,23,0.12) 60%, rgba(2,6,23,0.82) 100%)",
                    }}
                />
                {/* 手描き赤矢印＋手書き風コールアウトラベル（字幕と被らない上半身領域） */}
                {!isCenterImpact && (
                    <div style={{ position: "absolute", top: 340, left: 76, zIndex: 6 }}>
                        <div
                            style={{
                                display: "inline-block",
                                background: theme.primaryHighlight,
                                color: "#FFFFFF",
                                fontFamily: '"Anton", "Montserrat", sans-serif',
                                fontSize: 42,
                                letterSpacing: 1.8,
                                padding: "10px 26px",
                                borderRadius: 10,
                                boxShadow: "0 18px 40px rgba(0,0,0,0.65)",
                                transform: `rotate(-2.2deg) scale(${tagPop})`,
                                opacity: tagPop,
                            }}
                        >
                            {captionFull}
                        </div>
                        <HandDrawnArrow
                            progress={drawP}
                            color="#FACC15"
                            width={185}
                            height={145}
                            style={{ marginTop: 8, marginLeft: 95 }}
                        />
                    </div>
                )}
                {/* 左下控えめ出典クレジット（字幕より上） */}
                <div
                    style={{
                        position: "absolute",
                        top: 268,
                        right: 48,
                        background: "rgba(2,6,23,0.72)",
                        color: "#CBD5E1",
                        fontSize: 15,
                        fontWeight: 700,
                        padding: "5px 12px",
                        borderRadius: 6,
                    }}
                >
                    {creditText}
                </div>
            </div>
        );
    }

    // === 2. Vox流 破れ紙コラージュ＋背面巨大スクロール文字 (torn_magazine_cutout) ===
    if (variant === "torn_magazine_cutout") {
        const bgScroll = -(beatLocalFrame * 5.5) % 900;
        const cutoutPop = spring({ frame: sf, fps, config: { damping: 14, stiffness: 165 } });
        return (
            <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="newsprint" />
                {/* 背面を横切る巨大キネティック文字 */}
                <div
                    style={{
                        position: "absolute",
                        top: 290,
                        left: -200,
                        right: -200,
                        opacity: 0.14,
                        fontFamily: '"Anton", sans-serif',
                        fontSize: 185,
                        lineHeight: 0.96,
                        color: theme.accent,
                        whiteSpace: "nowrap",
                        pointerEvents: "none",
                    }}
                >
                    <div style={{ transform: `translateX(${bgScroll}px)` }}>{`${captionFull} // `.repeat(4)}</div>
                    <div style={{ transform: `translateX(${-bgScroll - 320}px)` }}>{`${subtext} // `.repeat(4)}</div>
                    <div style={{ transform: `translateX(${bgScroll - 120}px)` }}>{`${captionFull} // `.repeat(4)}</div>
                </div>

                {/* 破れ紙ステッカー白フチ＋写真本体（12fpsストップモーション質感） */}
                <div
                    style={{
                        position: "absolute",
                        top: 330,
                        left: 74,
                        right: 74,
                        transform: `translate(${jPos.x}px, ${interpolate(cutoutPop, [0, 1], [80, 0]) + jPos.y}px) rotate(${-2.1 + jRot}deg) scale(${interpolate(cutoutPop, [0, 1], [0.86, 1])})`,
                    }}
                >
                    <div style={{ position: "absolute", inset: 0, transform: "translate(14px, 18px)", background: "rgba(0,0,0,0.52)", clipPath: TORN_PAPER_CLIP_A }} />
                    <div style={{ position: "relative", background: "#F5F0E6", clipPath: TORN_PAPER_CLIP_A, padding: 24 }}>
                        <div style={{ width: "100%", height: 790, clipPath: TORN_PAPER_CLIP_B, overflow: "hidden", position: "relative" }}>
                            {renderPhoto(primaryAsset, {
                                transform: `scale(${interpolate(progress, [0, 1], [1.02, 1.16])})`,
                            })}
                        </div>
                    </div>
                    {/* 下に貼られた切り抜き見出しテープ */}
                    <div
                        style={{
                            position: "absolute",
                            bottom: -24,
                            left: 34,
                            background: "#18181B",
                            color: "#FACC15",
                            fontFamily: '"Courier New", monospace',
                            fontSize: 30,
                            fontWeight: 900,
                            padding: "10px 26px",
                            transform: `rotate(${1.8 - jRot * 0.5}deg)`,
                            boxShadow: "0 14px 32px rgba(0,0,0,0.65)",
                        }}
                    >
                        {captionFull}
                    </div>
                </div>
            </div>
        );
    }

    // === 3. スポットライト暗転ズームフォーカス (spotlight_dim_zoom) ===
    if (variant === "spotlight_dim_zoom") {
        const focusPop = spring({ frame: Math.max(0, beatLocalFrame - 4), fps, config: { damping: 14, stiffness: 150 } });
        return (
            <div style={{ position: "absolute", inset: 0, background: "#020617", overflow: "hidden" }}>
                {/* 背面：暗く落としたフル写真 */}
                {renderPhoto(primaryAsset, {
                    transform: `scale(${interpolate(progress, [0, 1], [1.05, 1.12])})`,
                    opacity: 0.28,
                })}
                {/* スポットライト窓：中央だけ明るく1.3倍クローズアップ */}
                <div
                    style={{
                        position: "absolute",
                        top: 360,
                        left: 84,
                        right: 84,
                        height: 760,
                        borderRadius: 28,
                        overflow: "hidden",
                        border: `5px solid ${theme.accent}`,
                        boxShadow: `0 24px 64px rgba(0,0,0,0.85)`,
                        transform: `scale(${interpolate(focusPop, [0, 1], [0.82, 1])})`,
                        opacity: focusPop,
                    }}
                >
                    {renderPhoto(primaryAsset, {
                        transform: `scale(${interpolate(progress, [0, 1], [1.18, 1.38])})`,
                    })}
                    {/* 照準クロスヘア */}
                    <svg width="100%" height="100%" viewBox="0 0 912 760" style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
                        <line x1={456} y1={40} x2={456} y2={130} stroke={theme.accent} strokeWidth={3} opacity={0.7} />
                        <line x1={456} y1={630} x2={456} y2={720} stroke={theme.accent} strokeWidth={3} opacity={0.7} />
                        <line x1={40} y1={380} x2={130} y2={380} stroke={theme.accent} strokeWidth={3} opacity={0.7} />
                        <line x1={782} y1={380} x2={872} y2={380} stroke={theme.accent} strokeWidth={3} opacity={0.7} />
                        <circle cx={456} cy={380} r={160} fill="none" stroke={theme.accent} strokeWidth={3} strokeDasharray="12 10" opacity={0.8} />
                    </svg>
                    <div
                        style={{
                            position: "absolute",
                            bottom: 22,
                            left: 24,
                            background: "rgba(2,6,23,0.88)",
                            borderLeft: `6px solid ${theme.accent}`,
                            padding: "10px 20px",
                            color: "#FFFFFF",
                            fontFamily: '"JetBrains Mono", monospace',
                            fontSize: 26,
                            fontWeight: 900,
                            letterSpacing: 1.5,
                        }}
                    >
                        FOCUS // {captionFull}
                    </div>
                </div>
            </div>
        );
    }

    // === 4. コルクボード赤糸リンク (corkboard_red_string) ===
    if (variant === "corkboard_red_string") {
        const card1Pop = spring({ frame: sf, fps, config: { damping: 14, stiffness: 160 } });
        const card2Pop = spring({ frame: Math.max(0, sf - 8), fps, config: { damping: 14, stiffness: 160 } });
        const stringDraw = interpolate(beatLocalFrame, [10, 28], [0, 1], { easing: DRAW_EASE, extrapolateLeft: "clamp", extrapolateRight: "clamp" });
        return (
            <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="cork" />

                {/* 写真1（左上） */}
                <div
                    style={{
                        position: "absolute",
                        top: 310,
                        left: 58,
                        width: 560,
                        background: "#F8FAFC",
                        padding: "16px 16px 26px 16px",
                        borderRadius: 8,
                        boxShadow: "0 26px 56px rgba(0,0,0,0.7)",
                        transform: `rotate(${-3.2 + jRot * 0.5}deg) scale(${card1Pop})`,
                        zIndex: 3,
                    }}
                >
                    <div style={{ width: 26, height: 26, borderRadius: 999, background: "#DC2626", margin: "-26px auto 10px auto", boxShadow: "0 4px 10px rgba(0,0,0,0.6)" }} />
                    <div style={{ width: "100%", height: 420, overflow: "hidden" }}>
                        {renderPhoto(primaryAsset, { transform: `scale(${interpolate(progress, [0, 1], [1.0, 1.12])})` })}
                    </div>
                    <div style={{ marginTop: 12, fontFamily: '"Courier New", monospace', fontSize: 23, fontWeight: 900, color: "#0F172A" }}>
                        #1 {captionFull}
                    </div>
                </div>

                {/* 写真2（右下・安全領域内） */}
                <div
                    style={{
                        position: "absolute",
                        top: 715,
                        right: 64,
                        width: 520,
                        background: "#F8FAFC",
                        padding: "16px 16px 24px 16px",
                        borderRadius: 8,
                        boxShadow: "0 26px 56px rgba(0,0,0,0.72)",
                        transform: `rotate(${3.1 - jRot * 0.5}deg) scale(${card2Pop})`,
                        zIndex: 4,
                    }}
                >
                    <div style={{ width: 26, height: 26, borderRadius: 999, background: "#DC2626", margin: "-26px auto 10px auto", boxShadow: "0 4px 10px rgba(0,0,0,0.6)" }} />
                    <div style={{ width: "100%", height: 360, overflow: "hidden" }}>
                        {renderPhoto(secondaryAsset, { transform: `scale(${interpolate(progress, [0, 1], [1.04, 1.15])})` })}
                    </div>
                    <div style={{ marginTop: 10, fontFamily: '"Courier New", monospace', fontSize: 21, fontWeight: 900, color: "#991B1B" }}>
                        LINKED // {subtext}
                    </div>
                </div>

                {/* 2枚の画鋲を繋ぐ真っ赤な捜査糸 */}
                <svg width={1080} height={1920} style={{ position: "absolute", inset: 0, zIndex: 7, pointerEvents: "none" }}>
                    <path
                        d="M 338,312 Q 610,490 756,718"
                        fill="none"
                        stroke="#EF4444"
                        strokeWidth={9}
                        strokeLinecap="round"
                        strokeDasharray={620}
                        strokeDashoffset={(1 - stringDraw) * 620}
                    />
                    {stringDraw > 0.55 && (
                        <g transform="translate(565, 515)">
                            <circle r={42} fill="#DC2626" stroke="#FEF08A" strokeWidth={5} />
                            <text x={0} y={16} textAnchor="middle" fill="#FFFFFF" fontSize={46} fontWeight={900} fontFamily="Anton, sans-serif">
                                ?
                            </text>
                        </g>
                    )}
                </svg>
            </div>
        );
    }

    // === 5. 35mm映画フィルムストリップ連続コマ送り (contact_sheet_strip) ===
    if (variant === "contact_sheet_strip") {
        const stripX = interpolate(beatLocalFrame, [0, 18], [520, -470], { easing: SNAP_EASE, extrapolateLeft: "clamp", extrapolateRight: "clamp" });
        const stripPhotos = [secondaryAsset, primaryAsset, tertiaryAsset];
        return (
            <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="solid_noir" />
                <div
                    style={{
                        position: "absolute",
                        top: 375,
                        left: 0,
                        width: 2200,
                        background: "#0A0A0C",
                        borderTop: "8px solid #27272A",
                        borderBottom: "8px solid #27272A",
                        padding: "34px 0",
                        transform: `translateX(${stripX}px) rotate(-1.5deg)`,
                        boxShadow: "0 36px 85px rgba(0,0,0,0.9)",
                    }}
                >
                    {/* 上パーフォレーション穴 */}
                    <div style={{ display: "flex", gap: 38, paddingLeft: 24, marginBottom: 24 }}>
                        {Array.from({ length: 28 }).map((_, i) => (
                            <div key={`pt-${i}`} style={{ width: 42, height: 28, borderRadius: 6, background: "#27272A" }} />
                        ))}
                    </div>

                    {/* 3連フィルムコマ */}
                    <div style={{ display: "flex", gap: 44, paddingLeft: 60 }}>
                        {stripPhotos.map((asset, idx) => {
                            const isMain = idx === 1;
                            return (
                                <div
                                    key={idx}
                                    style={{
                                        width: 640,
                                        height: 540,
                                        border: isMain ? `6px solid ${theme.accent}` : "3px solid #3F3F46",
                                        borderRadius: 10,
                                        overflow: "hidden",
                                        position: "relative",
                                        boxShadow: isMain ? `0 0 42px ${theme.accent}55` : undefined,
                                        filter: isMain ? undefined : "brightness(0.55) sepia(0.25)",
                                    }}
                                >
                                    {renderPhoto(asset, {
                                        transform: isMain ? `scale(${interpolate(progress, [0, 1], [1.0, 1.14])})` : undefined,
                                    })}
                                    <div
                                        style={{
                                            position: "absolute",
                                            top: 14,
                                            left: 16,
                                            color: "#F59E0B",
                                            fontFamily: '"Courier New", monospace',
                                            fontSize: 22,
                                            fontWeight: 900,
                                            textShadow: "0 2px 6px rgba(0,0,0,0.9)",
                                        }}
                                    >
                                        KODAK 400TX • {34 + idx}A
                                    </div>
                                </div>
                            );
                        })}
                    </div>

                    {/* 下パーフォレーション穴 */}
                    <div style={{ display: "flex", gap: 38, paddingLeft: 24, marginTop: 24 }}>
                        {Array.from({ length: 28 }).map((_, i) => (
                            <div key={`pb-${i}`} style={{ width: 42, height: 28, borderRadius: 6, background: "#27272A" }} />
                        ))}
                    </div>
                </div>
                <div
                    style={{
                        position: "absolute",
                        top: 1120,
                        left: 80,
                        background: theme.accent,
                        color: theme.accentText,
                        fontFamily: '"JetBrains Mono", monospace',
                        fontSize: 26,
                        fontWeight: 900,
                        padding: "10px 24px",
                        borderRadius: 8,
                    }}
                >
                    ARCHIVE REEL // {captionFull}
                </div>
            </div>
        );
    }

    // === 6. レトロブラウン管TVモニター (crt_tv_broadcast) ===
    if (variant === "crt_tv_broadcast") {
        const recBlink = Math.floor(beatLocalFrame / 10) % 2 === 0;
        const secStr = String(Math.floor(frame / fps)).padStart(2, "0");
        return (
            <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
                <StageBackdrop theme={theme} styleMode="solid_noir" />
                {/* TV本体筐体 */}
                <div
                    style={{
                        position: "absolute",
                        top: 315,
                        left: 56,
                        right: 56,
                        background: "linear-gradient(160deg, #334155 0%, #1E293B 55%, #0F172A 100%)",
                        borderRadius: 42,
                        padding: "32px 32px 44px 32px",
                        boxShadow: "0 40px 90px rgba(0,0,0,0.88), inset 0 4px 10px rgba(255,255,255,0.16)",
                        transform: `scale(${interpolate(enterSpring, [0, 1], [0.9, 1])})`,
                        opacity: enterSpring,
                    }}
                >
                    {/* ブラウン管画面 */}
                    <div
                        style={{
                            width: "100%",
                            height: 760,
                            borderRadius: 28,
                            overflow: "hidden",
                            border: "10px solid #020617",
                            position: "relative",
                            background: "#020617",
                        }}
                    >
                        {renderPhoto(primaryAsset, {
                            transform: `scale(${interpolate(progress, [0, 1], [1.04, 1.16])})`,
                        })}
                        {/* 走査線オーバーレイ */}
                        <div
                            style={{
                                position: "absolute",
                                inset: 0,
                                backgroundImage:
                                    "repeating-linear-gradient(0deg, rgba(0,0,0,0.28) 0px, rgba(0,0,0,0.28) 2px, transparent 2px, transparent 6px)",
                                pointerEvents: "none",
                            }}
                        />
                        {/* REC OSD */}
                        <div
                            style={{
                                position: "absolute",
                                top: 24,
                                left: 28,
                                display: "flex",
                                alignItems: "center",
                                gap: 12,
                                fontFamily: '"Courier New", monospace',
                                fontSize: 28,
                                fontWeight: 900,
                                color: "#FFFFFF",
                                textShadow: "0 2px 8px rgba(0,0,0,0.9)",
                            }}
                        >
                            <div style={{ width: 20, height: 20, borderRadius: 999, background: "#EF4444", opacity: recBlink ? 1 : 0.2 }} />
                            <span>PLAY ▶ {subtext}</span>
                        </div>
                        <div
                            style={{
                                position: "absolute",
                                bottom: 24,
                                right: 28,
                                fontFamily: '"Courier New", monospace',
                                fontSize: 26,
                                fontWeight: 900,
                                color: "#FEF08A",
                                background: "rgba(0,0,0,0.65)",
                                padding: "6px 14px",
                                borderRadius: 6,
                            }}
                        >
                            00:00:{secStr} // {captionFull}
                        </div>
                    </div>

                    {/* 下部操作ダイヤル装飾 */}
                    <div style={{ marginTop: 22, display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0 16px" }}>
                        <span style={{ fontFamily: '"JetBrains Mono", monospace', fontSize: 22, fontWeight: 900, color: "#94A3B8", letterSpacing: 2.5 }}>
                            BROADCAST MONITOR // VHS-ARCHIVE
                        </span>
                        <div style={{ display: "flex", gap: 14 }}>
                            <div style={{ width: 28, height: 28, borderRadius: 999, background: "#0F172A", border: "3px solid #64748B" }} />
                            <div style={{ width: 28, height: 28, borderRadius: 999, background: "#0F172A", border: "3px solid #64748B" }} />
                            <div style={{ width: 16, height: 16, borderRadius: 999, background: "#22C55E", marginTop: 6, boxShadow: "0 0 12px #22C55E" }} />
                        </div>
                    </div>
                </div>
            </div>
        );
    }

    // === 7. 監視カメラ／望遠スコープ画面 (cctv_viewfinder) ===
    if (variant === "cctv_viewfinder") {
        const recBlink = Math.floor(beatLocalFrame / 8) % 2 === 0;
        return (
            <div style={{ position: "absolute", inset: 0, background: "#020617", overflow: "hidden" }}>
                {renderPhoto(primaryAsset, {
                    transform: `scale(${interpolate(progress, [0, 1], [1.06, 1.2])})`,
                })}
                {/* 緑の光学ティント＋走査線 */}
                <div
                    style={{
                        position: "absolute",
                        inset: 0,
                        background: "radial-gradient(circle at 50% 45%, rgba(16,185,129,0.06) 0%, rgba(2,6,23,0.68) 100%)",
                    }}
                />
                {/* 四隅カメラブラケット＆クロスヘア */}
                <svg width={1080} height={1920} style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
                    <g stroke="#34D399" strokeWidth={5} fill="none" opacity={0.9}>
                        <path d="M 70,360 L 70,295 L 145,295" />
                        <path d="M 1010,360 L 1010,295 L 935,295" />
                        <path d="M 70,1220 L 70,1285 L 145,1285" />
                        <path d="M 1010,1220 L 1010,1285 L 935,1285" />
                        <line x1={540} y1={720} x2={540} y2={850} strokeWidth={2.5} opacity={0.6} />
                        <line x1={475} y1={785} x2={605} y2={785} strokeWidth={2.5} opacity={0.6} />
                        <circle cx={540} cy={785} r={85} strokeWidth={2.5} strokeDasharray="10 8" opacity={0.75} />
                    </g>
                </svg>
                <div
                    style={{
                        position: "absolute",
                        top: 315,
                        left: 96,
                        display: "flex",
                        alignItems: "center",
                        gap: 12,
                        fontFamily: '"JetBrains Mono", monospace',
                        fontSize: 24,
                        fontWeight: 900,
                        color: "#34D399",
                        textShadow: "0 2px 8px rgba(0,0,0,0.9)",
                    }}
                >
                    <div style={{ width: 16, height: 16, borderRadius: 999, background: "#EF4444", opacity: recBlink ? 1 : 0.2 }} />
                    <span>{subtext}</span>
                </div>
                <div
                    style={{
                        position: "absolute",
                        top: 1218,
                        left: 96,
                        fontFamily: '"JetBrains Mono", monospace',
                        fontSize: 26,
                        fontWeight: 900,
                        color: "#A7F3D0",
                        background: "rgba(2,6,23,0.72)",
                        padding: "6px 16px",
                        borderRadius: 6,
                    }}
                >
                    TARGET: {captionFull} // {(1.4 + progress * 0.8).toFixed(1)}X OPTIC
                </div>
            </div>
        );
    }

    // === 8. 背面巨大3Dタイポ＋手前写真パララックス (parallax_depth_card) ===
    if (variant === "parallax_depth_card") {
        const bgShift = interpolate(progress, [0, 1], [-50, 70]);
        const fgShift = interpolate(progress, [0, 1], [36, -36]);
        return (
            <div style={{ position: "absolute", inset: 0, overflow: "hidden", perspective: "1200px" }}>
                <StageBackdrop theme={theme} styleMode="dots" />
                {/* 背面巨大タイポ（ゆっくり移動） */}
                <div
                    style={{
                        position: "absolute",
                        top: 255,
                        left: -80,
                        right: -80,
                        textAlign: "center",
                        fontFamily: '"Anton", sans-serif',
                        fontSize: 185,
                        lineHeight: 0.96,
                        color: theme.accent,
                        opacity: 0.34,
                        transform: `translateX(${bgShift}px)`,
                        textTransform: "uppercase",
                        pointerEvents: "none",
                    }}
                >
                    <div>{captionFull}</div>
                    <div style={{ color: theme.primaryHighlight }}>{subtext}</div>
                    <div>{captionFull}</div>
                    <div style={{ color: theme.secondaryHighlight }}>{subtext}</div>
                </div>

                {/* 前面 3D傾斜無枠写真カード（逆方向パララックス） */}
                <div
                    style={{
                        position: "absolute",
                        top: 350,
                        left: 112,
                        right: 112,
                        height: 840,
                        borderRadius: 28,
                        overflow: "hidden",
                        border: `4px solid ${theme.accent}`,
                        boxShadow: "0 44px 96px rgba(0,0,0,0.85)",
                        transform: `translateX(${fgShift}px) rotateY(${interpolate(progress, [0, 1], [-8, 8])}deg) scale(${interpolate(enterSpring, [0, 1], [0.88, 1])})`,
                        opacity: enterSpring,
                    }}
                >
                    {renderPhoto(primaryAsset, {
                        transform: `scale(${interpolate(progress, [0, 1], [1.05, 1.18])})`,
                    })}
                    <div
                        style={{
                            position: "absolute",
                            bottom: 0,
                            left: 0,
                            right: 0,
                            padding: "46px 34px 28px 34px",
                            background: "linear-gradient(180deg, transparent 0%, rgba(2,6,23,0.92) 100%)",
                            color: "#FFFFFF",
                            fontFamily: '"Anton", sans-serif',
                            fontSize: 48,
                            letterSpacing: 1.8,
                        }}
                    >
                        {captionFull}
                    </div>
                </div>
            </div>
        );
    }

    // === 9. Before / After 左右スワイプ比較 (before_after_slider) ===
    if (variant === "before_after_slider") {
        const splitPct = interpolate(beatLocalFrame, [4, 24, beatDurationFrames], [18, 76, 48], {
            easing: DRAW_EASE,
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
        });
        const hasTwo = secondaryAsset && secondaryAsset.media_id !== primaryAsset?.media_id;
        return (
            <div style={{ position: "absolute", inset: 0, background: "#020617", overflow: "hidden" }}>
                {/* ベース（右側：AFTER / 現実） */}
                <div style={{ position: "absolute", inset: 0 }}>
                    {renderPhoto(hasTwo ? secondaryAsset : primaryAsset, {
                        transform: `scale(${interpolate(progress, [0, 1], [1.03, 1.14])})`,
                        filter: "contrast(1.12) saturate(1.18)",
                    })}
                </div>
                {/* クリップ側（左側：BEFORE / 過去モノクロ） */}
                <div
                    style={{
                        position: "absolute",
                        inset: 0,
                        clipPath: `inset(0 ${100 - splitPct}% 0 0)`,
                    }}
                >
                    {renderPhoto(primaryAsset, {
                        transform: `scale(${interpolate(progress, [0, 1], [1.03, 1.14])})`,
                        filter: "grayscale(0.95) contrast(1.22) sepia(0.25)",
                    })}
                </div>
                {/* スワイプ境界バー＆丸ハンドル */}
                <div
                    style={{
                        position: "absolute",
                        top: 0,
                        bottom: 0,
                        left: `${splitPct}%`,
                        width: 6,
                        marginLeft: -3,
                        background: "#FFFFFF",
                        boxShadow: "0 0 24px rgba(0,0,0,0.9)",
                        zIndex: 8,
                    }}
                >
                    <div
                        style={{
                            position: "absolute",
                            top: 760,
                            left: -34,
                            width: 74,
                            height: 74,
                            borderRadius: 999,
                            background: theme.accent,
                            color: theme.accentText,
                            border: "5px solid #FFFFFF",
                            display: "flex",
                            justifyContent: "center",
                            alignItems: "center",
                            fontSize: 30,
                            fontWeight: 900,
                            boxShadow: "0 12px 30px rgba(0,0,0,0.7)",
                        }}
                    >
                        ⇄
                    </div>
                </div>
                {/* ラベル */}
                <div style={{ position: "absolute", top: 315, left: 52, background: "rgba(2,6,23,0.82)", color: "#E2E8F0", padding: "8px 18px", borderRadius: 8, fontSize: 22, fontWeight: 900, zIndex: 9 }}>
                    BEFORE
                </div>
                <div style={{ position: "absolute", top: 315, right: 52, background: theme.primaryHighlight, color: "#FFFFFF", padding: "8px 18px", borderRadius: 8, fontSize: 22, fontWeight: 900, zIndex: 9 }}>
                    {captionFull}
                </div>
            </div>
        );
    }

    // === 10. ポラロイド証拠写真・改良版 (polaroid_evidence — 1動画最大1回) ===
    const secondPop = spring({ frame: secondHalf, fps, config: { damping: 14, stiffness: 175 } });
    const circleDraw = interpolate(secondHalf, [0, 14], [0, 1], { easing: DRAW_EASE, extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    const tiltDir = beat.beat_id % 2 === 0 ? 1 : -1;
    return (
        <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
            <StageBackdrop theme={theme} styleMode="grid" />
            <div
                style={{
                    position: "absolute",
                    top: 265,
                    left: 68,
                    right: 68,
                    transform: `translateY(${interpolate(enterSpring, [0, 1], [65, 0])}px) rotate(${tiltDir * 1.6 + jRot * 0.4}deg) scale(${interpolate(enterSpring, [0, 1], [0.9, 1])})`,
                    opacity: enterSpring,
                }}
            >
                <div
                    style={{
                        position: "absolute",
                        top: -22,
                        left: "50%",
                        width: 200,
                        height: 42,
                        transform: "translateX(-50%) rotate(1.5deg)",
                        background: "rgba(250, 204, 21, 0.82)",
                        boxShadow: "0 4px 10px rgba(0,0,0,0.28)",
                        zIndex: 4,
                    }}
                />
                <div
                    style={{
                        background: "#F8FAFC",
                        padding: "20px 20px 26px 20px",
                        borderRadius: 12,
                        boxShadow: "0 32px 74px rgba(0, 0, 0, 0.68)",
                    }}
                >
                    <div style={{ width: "100%", height: 760, overflow: "hidden", borderRadius: 6, background: "#0F172A", position: "relative" }}>
                        {renderPhoto(primaryAsset, {
                            transform: `scale(${interpolate(progress, [0, 1], [1.0, 1.14])}) translateX(${interpolate(progress, [0, 1], [-12, 12])}px)`,
                        })}
                        {!isCenterImpact && secondHalf > 0 && (
                            <HandDrawnCircle
                                progress={circleDraw}
                                color="#EF4444"
                                width={420}
                                height={260}
                                style={{ position: "absolute", top: 240, left: 240 }}
                            />
                        )}
                    </div>
                    <div style={{ marginTop: 18, display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0 8px" }}>
                        <div style={{ color: "#0F172A", fontSize: 30, fontWeight: 900, fontFamily: '"Courier New", monospace' }}>
                            {captionFull}
                        </div>
                        <div style={{ background: theme.primaryHighlight, color: "#FFFFFF", fontSize: 17, fontWeight: 900, padding: "6px 14px", borderRadius: 999 }}>
                            {creditText}
                        </div>
                    </div>
                </div>
            </div>
            {!isCenterImpact && secondaryAsset && secondaryAsset.media_id !== primaryAsset?.media_id && secondHalf > 0 && (
                <div
                    style={{
                        position: "absolute",
                        top: 1095,
                        right: 68,
                        width: 320,
                        background: "#FFFFFF",
                        padding: 10,
                        borderRadius: 10,
                        boxShadow: "0 24px 52px rgba(0,0,0,0.7)",
                        transform: `rotate(${-tiltDir * 2.8}deg) scale(${secondPop})`,
                        opacity: secondPop,
                    }}
                >
                    <div style={{ width: "100%", height: 190, overflow: "hidden", borderRadius: 6 }}>
                        {renderPhoto(secondaryAsset)}
                    </div>
                </div>
            )}
        </div>
    );
};
