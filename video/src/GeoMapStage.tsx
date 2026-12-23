/**
 * V3 3Dドローン傾斜マップ (GEOlayers風 Pitch/Bearing + Speed-Ramp) ＆ 3D回転地球儀ステージ
 * - 地図平面を CSS 3D (perspective + rotateX + rotateZ) で傾け、ピンとラベルを逆回転ビルボードで垂直に立たせる。
 * - 右下/左上にリアルタイム座標テレメトリ HUD を表示。
 */

import React, { useMemo } from "react";
import { geoDistance, geoGraticule10, geoInterpolate, geoMercator, geoOrthographic, geoPath } from "d3-geo";
import { Easing, interpolate } from "remotion";
import { feature } from "topojson-client";
import countriesTopo from "world-atlas/countries-50m.json";
import { GeoTheme } from "./themes";
import { GeoBeat, TopicGeoMeta } from "./types";

interface CountryFeature {
    type: "Feature";
    id?: string | number;
    properties?: { name?: string };
    geometry: unknown;
}

const COUNTRY_ALIASES: Record<string, string[]> = {
    usa: ["united states of america", "united states"],
    us: ["united states of america", "united states"],
    "united states": ["united states of america"],
    uk: ["united kingdom"],
    britain: ["united kingdom"],
    russia: ["russia", "russian federation"],
    sudan: ["sudan"],
    "south sudan": ["s. sudan", "south sudan"],
    "north korea": ["north korea"],
    "south korea": ["south korea"],
};

function matchesCountry(feat: CountryFeature, targets: string[]): boolean {
    if (!targets || targets.length === 0) return false;
    const featId = String(feat.id ?? "").trim().toLowerCase();
    const featName = String(feat.properties?.name ?? "").trim().toLowerCase();

    for (const raw of targets) {
        const q = raw.trim().toLowerCase();
        if (!q) continue;
        if (featId && featId === q) return true;
        if (featName === q) return true;
        const aliases = COUNTRY_ALIASES[q];
        if (aliases && aliases.includes(featName)) return true;
    }
    return false;
}

const SPEED_RAMP = Easing.bezier(0.16, 1, 0.3, 1);

export const GeoMapStage: React.FC<{
    beat: GeoBeat;
    prevBeat: GeoBeat | null;
    geoMeta: TopicGeoMeta;
    theme: GeoTheme;
    frame: number;
    beatLocalFrame: number;
    beatDurationFrames: number;
    fps: number;
    compactMode?: boolean;
}> = ({ beat, prevBeat, geoMeta, theme, frame, beatLocalFrame, beatDurationFrames, compactMode = false }) => {
    const countries = useMemo(() => {
        const topo = countriesTopo as unknown as { objects: { countries: unknown } };
        const fc = feature(topo as never, topo.objects.countries as never) as unknown as {
            features: CountryFeature[];
        };
        return fc.features;
    }, []);

    const graticule = useMemo(() => geoGraticule10(), []);

    const isGlobe = !compactMode && beat.visual_mode === "globe_zoom";
    const progress = interpolate(beatLocalFrame, [0, Math.max(1, beatDurationFrames)], [0, 1], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
    });

    // 爆発的初速→ピタッと制動する Speed-Ramp イージング（最初の24フレーム＝0.8秒で急降下）
    const ramp = interpolate(beatLocalFrame, [0, 24], [0, 1], {
        easing: SPEED_RAMP,
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
    });

    const act = beat.map_action;
    const targetLat = Number.isFinite(act.target_lat) && act.target_lat !== 0 ? act.target_lat : geoMeta.center_lat || 20;
    const targetLon = Number.isFinite(act.target_lon) && act.target_lon !== 0 ? act.target_lon : geoMeta.center_lon || 0;
    const targetZoom = Math.max(1.2, act.zoom_scale || geoMeta.default_zoom || 4.8);

    const prevWasMap =
        prevBeat &&
        (prevBeat.visual_mode === "globe_zoom" ||
            prevBeat.visual_mode === "map_3d_tilt" ||
            prevBeat.visual_mode === "border_map");

    const startLat = prevWasMap && prevBeat.map_action.target_lat !== 0 ? prevBeat.map_action.target_lat : targetLat + (isGlobe ? 22 : 3.2);
    const startLon = prevWasMap && prevBeat.map_action.target_lon !== 0 ? prevBeat.map_action.target_lon : targetLon - (isGlobe ? 62 : 4.5);
    const startZoom = prevWasMap ? Math.max(1.2, prevBeat.map_action.zoom_scale || 2.2) : isGlobe ? 1.1 : Math.max(1.4, targetZoom * 0.62);

    const curLat = interpolate(ramp, [0, 1], [startLat, targetLat]);
    const curLon = interpolate(ramp, [0, 1], [startLon, targetLon]);
    const baseZoom = interpolate(ramp, [0, 1], [startZoom, targetZoom]);
    const creepZoom = baseZoom * interpolate(progress, [0, 1], [0.96, 1.14]);

    // 3Dカメラ傾斜角（Pitch）と方位回転（Bearing）
    const targetPitch = isGlobe ? 0 : Math.max(28, Math.min(46, act.camera_pitch ?? 38));
    const targetBearing = isGlobe ? 0 : Math.max(-16, Math.min(16, act.camera_bearing ?? -7));
    const curPitch = isGlobe ? 0 : interpolate(ramp, [0, 1], [10, targetPitch]) + progress * 3.5;
    const curBearing = isGlobe ? 0 : interpolate(ramp, [0, 1], [targetBearing * -0.5, targetBearing]) + progress * (targetBearing >= 0 ? 2.5 : -2.5);

    const stageHeight = compactMode ? 1010 : 1920;
    const focalX = 540;
    const focalY = compactMode ? 430 : 835;

    const projection = useMemo(() => {
        if (isGlobe) {
            const globeRadius = Math.min(920, 385 + creepZoom * 56);
            return geoOrthographic()
                .translate([focalX, focalY])
                .scale(globeRadius)
                .rotate([-curLon, -curLat, 0])
                .clipAngle(90);
        }
        const mercScale = (compactMode ? 330 : 410) * creepZoom;
        return geoMercator()
            .center([curLon, curLat])
            .translate([focalX, focalY])
            .scale(mercScale);
    }, [isGlobe, compactMode, curLat, curLon, creepZoom, focalY]);

    const pathGen = useMemo(() => geoPath(projection), [projection]);

    const hasExplicitLists = act.highlight_countries.length > 0 || act.secondary_countries.length > 0;
    const primaryList = hasExplicitLists ? act.highlight_countries : geoMeta.primary_countries || [];
    const secondaryList = (act.secondary_countries || []).filter(
        (c) => !primaryList.some((p) => p.toLowerCase() === c.toLowerCase())
    );
    const hasCustomShapes = (geoMeta.custom_shapes || []).length > 0;

    const isVisibleOnGlobe = (lon: number, lat: number): boolean => {
        if (!isGlobe) return true;
        return geoDistance([lon, lat], [curLon, curLat]) < Math.PI / 2 - 0.03;
    };

    const projectPoint = (lon: number, lat: number): [number, number] | null => {
        if (!isVisibleOnGlobe(lon, lat)) return null;
        return projection([lon, lat]) || null;
    };

    const pinPt = projectPoint(targetLon, targetLat);
    const pulseRadius = 22 + ((frame * 2.6) % 52);
    const pulseAlpha = Math.max(0, 1 - ((frame * 2.6) % 52) / 52);
    const lineDraw = interpolate(beatLocalFrame, [3, 25], [0, 1], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
    });

    const globeScale = Math.min(920, 385 + creepZoom * 56);
    const customLines = geoMeta.custom_lines || [];
    const hideLabelsForCenterImpact = beat.caption_style === "center_impact";

    const latDir = curLat >= 0 ? "N" : "S";
    const lonDir = curLon >= 0 ? "E" : "W";
    const mapVariant = (beat.visual_variant || (isGlobe ? "globe_orbital_dive" : "map_3d_drone")).toLowerCase();
    const isRadar = !compactMode && !isGlobe && mapVariant === "map_radar_sweep";
    const isRoute = !compactMode && !isGlobe && mapVariant === "map_route_tracker";
    const isSpotlight = !compactMode && !isGlobe && mapVariant === "map_border_spotlight";
    const radarAngle = (frame * 5.2) % 360;
    const hudText = isRadar
        ? `RADAR LOCK // ${Math.abs(curLat).toFixed(2)}°${latDir} ${Math.abs(curLon).toFixed(2)}°${lonDir}`
        : isRoute
          ? `ROUTE VECTOR // ${creepZoom.toFixed(1)}X TRACK`
          : `LAT ${Math.abs(curLat).toFixed(2)}°${latDir}  LON ${Math.abs(curLon).toFixed(2)}°${lonDir}  //  ${creepZoom.toFixed(1)}X`;

    return (
        <div
            style={{
                position: "relative",
                width: 1080,
                height: stageHeight,
                backgroundColor: isGlobe ? theme.bg : theme.ocean,
                overflow: "hidden",
            }}
        >
            {/* 3Dパース空間を専用ラッパーに閉じ込め、2Dの凡例・HUDがZバッファで隠れないように分離 */}
            <div
                style={{
                    position: "absolute",
                    inset: 0,
                    perspective: isGlobe ? undefined : "1150px",
                    overflow: "hidden",
                }}
            >
                {/* 3D傾斜マップ平面（ピンは preserve-3d 逆回転ビルボードで垂直に立ち上げる） */}
                <div
                    style={{
                        position: "absolute",
                        inset: 0,
                        transformOrigin: `${focalX}px ${focalY}px`,
                        transformStyle: "preserve-3d",
                        transform: isGlobe
                            ? undefined
                            : `scale(1.26) rotateX(${curPitch.toFixed(2)}deg) rotateZ(${curBearing.toFixed(2)}deg)`,
                    }}
                >
                <svg
                    width={1080}
                    height={stageHeight}
                    viewBox={`0 0 1080 ${stageHeight}`}
                    style={{ position: "absolute", inset: 0, overflow: "visible" }}
                >
                    <defs>
                        <radialGradient id="globeSphereGradV3" cx="38%" cy="35%" r="65%">
                            <stop offset="0%" stopColor={theme.bgSecondary} />
                            <stop offset="65%" stopColor={theme.ocean} />
                            <stop offset="100%" stopColor="#020617" />
                        </radialGradient>
                        <radialGradient id="globeAtmoGradV3" cx="50%" cy="50%" r="50%">
                            <stop offset="76%" stopColor={theme.secondaryHighlight} stopOpacity="0" />
                            <stop offset="95%" stopColor={theme.secondaryHighlight} stopOpacity="0.28" />
                            <stop offset="100%" stopColor={theme.secondaryHighlight} stopOpacity="0" />
                        </radialGradient>
                        <pattern id="dangerHatchPatternV3" width="16" height="16" patternTransform="rotate(45 0 0)" patternUnits="userSpaceOnUse">
                            <line x1="0" y1="0" x2="0" y2="16" stroke={theme.dangerStroke} strokeWidth="5.5" strokeOpacity="0.68" />
                        </pattern>
                    </defs>

                    <rect x={-320} y={-420} width={1720} height={stageHeight + 840} fill={isGlobe ? theme.bg : theme.ocean} />

                    {/* 設計図グリッド */}
                    <g opacity={theme.gridOpacity}>
                        {Array.from({ length: 28 }).map((_, i) => (
                            <line key={`vg-${i}`} x1={-260 + i * 64} y1={-360} x2={-260 + i * 64} y2={stageHeight + 360} stroke={theme.landStroke} strokeWidth={1.5} />
                        ))}
                        {Array.from({ length: 42 }).map((_, i) => (
                            <line key={`hg-${i}`} x1={-260} y1={-360 + i * 64} x2={1360} y2={-360 + i * 64} stroke={theme.landStroke} strokeWidth={1.5} />
                        ))}
                    </g>

                    {/* 3D地球儀の宇宙軌道リング＆球体 */}
                    {isGlobe && (
                        <g>
                            <ellipse
                                cx={focalX}
                                cy={focalY}
                                rx={globeScale * 1.16}
                                ry={globeScale * 0.36}
                                fill="none"
                                stroke={theme.secondaryHighlight}
                                strokeOpacity={0.22}
                                strokeWidth={2}
                                strokeDasharray="12 10"
                                transform={`rotate(${-18 + frame * 0.15} ${focalX} ${focalY})`}
                            />
                            <circle cx={focalX} cy={focalY} r={globeScale * 1.08} fill="url(#globeAtmoGradV3)" />
                            <circle
                                cx={focalX}
                                cy={focalY}
                                r={globeScale}
                                fill="url(#globeSphereGradV3)"
                                stroke={theme.secondaryHighlight}
                                strokeOpacity={0.42}
                                strokeWidth={3}
                            />
                        </g>
                    )}

                    <path d={pathGen(graticule) || ""} fill="none" stroke={theme.graticule} strokeWidth={1.5} />

                    {/* 全241カ国ポリゴン */}
                    <g>
                        {countries.map((feat, idx) => {
                            const d = pathGen(feat as never);
                            if (!d) return null;
                            const isPrimary = matchesCountry(feat, primaryList);
                            const isSecondary = !isPrimary && matchesCountry(feat, secondaryList);

                            let fill = theme.land;
                            let stroke = theme.landStroke;
                            let strokeW = 1.6;
                            let fillOpacity = 1;

                            if (isPrimary) {
                                fill = theme.primaryHighlight;
                                stroke = isSpotlight ? "#FEF08A" : theme.accent;
                                strokeW = isSpotlight ? 5.2 : 3.2;
                                fillOpacity = isSpotlight ? 0.68 : hasCustomShapes ? 0.24 : 0.44;
                            } else if (isSecondary) {
                                fill = theme.secondaryHighlight;
                                stroke = theme.secondaryHighlight;
                                strokeW = 2.8;
                                fillOpacity = isSpotlight ? 0.14 : hasCustomShapes ? 0.18 : 0.30;
                            } else if (isSpotlight) {
                                fillOpacity = 0.22;
                            }

                            return (
                                <path
                                    key={String(feat.id ?? idx)}
                                    d={d}
                                    fill={fill}
                                    fillOpacity={fillOpacity}
                                    stroke={stroke}
                                    strokeWidth={strokeW}
                                    strokeLinejoin="round"
                                />
                            );
                        })}
                    </g>

                    {/* 対象国名（地図面に刻印されたタイポグラフィ） */}
                    {!isGlobe &&
                        countries.map((feat, idx) => {
                            const isPrimary = matchesCountry(feat, primaryList);
                            const isSecondary = !isPrimary && matchesCountry(feat, secondaryList);
                            if (!isPrimary && !isSecondary) return null;
                            const centroid = pathGen.centroid(feat as never);
                            if (!centroid || !Number.isFinite(centroid[0]) || !Number.isFinite(centroid[1])) return null;
                            const name = String(feat.properties?.name ?? "").toUpperCase();
                            if (!name || centroid[1] < 80 || centroid[1] > stageHeight - 120) return null;
                            return (
                                <text
                                    key={`lbl-${String(feat.id ?? idx)}`}
                                    x={centroid[0]}
                                    y={centroid[1]}
                                    textAnchor="middle"
                                    fill={theme.textPrimary}
                                    fillOpacity={0.65}
                                    fontSize={24}
                                    fontWeight="900"
                                    letterSpacing={4}
                                    fontFamily="Montserrat, DejaVu Sans, sans-serif"
                                >
                                    {name}
                                </text>
                            );
                        })}

                    {/* カスタム地域ポリゴン（style指定を優先し、highlight領域が赤斜線で潰れないように制御） */}
                    {(geoMeta.custom_shapes || []).map((shape, sIdx) => {
                        const pts = shape.coords
                            .map(([lon, lat]) => projectPoint(lon, lat))
                            .filter((p): p is [number, number] => p !== null);
                        if (pts.length < 3) return null;
                        const polyStr = pts.map((p) => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ");
                        const isDanger = shape.style === "danger" || (shape.style !== "highlight" && act.danger_zone_hatch);
                        const strokeCol = isDanger ? theme.dangerStroke : theme.secondaryHighlight;
                        return (
                            <polygon
                                key={`shape-${sIdx}`}
                                points={polyStr}
                                fill={isDanger ? "url(#dangerHatchPatternV3)" : theme.secondaryHighlight}
                                fillOpacity={isDanger ? 0.94 : 0.36}
                                stroke={strokeCol}
                                strokeWidth={4.5}
                                strokeLinejoin="round"
                            />
                        );
                    })}

                    {/* カスタム境界線 */}
                    {customLines.map((lineObj, lIdx) => {
                        const pts = lineObj.coords
                            .map(([lon, lat]) => projectPoint(lon, lat))
                            .filter((p): p is [number, number] => p !== null);
                        if (pts.length < 2) return null;
                        const dPath = pts.map((p, i) => `${i === 0 ? "M" : "L"}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ");
                        return (
                            <path
                                key={`cline-${lIdx}`}
                                d={dPath}
                                fill="none"
                                stroke={lineObj.color || theme.accent}
                                strokeWidth={5}
                                strokeDasharray={lineObj.dashed ? "14 9" : "2400"}
                                strokeDashoffset={lineObj.dashed ? -frame * 1.6 : (1 - lineDraw) * 2400}
                                strokeLinecap="round"
                            />
                        );
                    })}

                    {/* 大圏アーク線 */}
                    {act.show_arc && (act.arc_from_lat !== 0 || act.arc_to_lat !== 0) && (() => {
                        const interp = geoInterpolate([act.arc_from_lon, act.arc_from_lat], [act.arc_to_lon, act.arc_to_lat]);
                        const arcPts: [number, number][] = [];
                        const steps = Math.max(2, Math.round(28 * lineDraw));
                        for (let i = 0; i <= steps; i++) {
                            const pt = projectPoint(...interp(i / 28));
                            if (pt) arcPts.push(pt);
                        }
                        if (arcPts.length < 2) return null;
                        const dArc = arcPts.map((p, i) => `${i === 0 ? "M" : "L"}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ");
                        return <path d={dArc} fill="none" stroke={theme.accent} strokeWidth={5.5} strokeDasharray="10 6" strokeLinecap="round" />;
                    })()}

                    {/* 地面に広がるレーダー波紋 */}
                    {pinPt && (
                        <g transform={`translate(${pinPt[0]}, ${pinPt[1]})`}>
                            <circle cx={0} cy={0} r={pulseRadius} fill="none" stroke={isRadar ? "#34D399" : theme.accent} strokeWidth={4} opacity={pulseAlpha} />
                            <circle cx={0} cy={0} r={11} fill={isRadar ? "#34D399" : theme.accent} stroke="#070D19" strokeWidth={3} />
                        </g>
                    )}

                    {/* ルート追跡バリアント用：移動ベクトル線＋機影ターゲット */}
                    {isRoute && pinPt && (
                        <g>
                            <path
                                d={`M ${pinPt[0] - 260},${pinPt[1] - 190} Q ${pinPt[0] - 80},${pinPt[1] - 230} ${pinPt[0]},${pinPt[1]}`}
                                fill="none"
                                stroke={theme.accent}
                                strokeWidth={6}
                                strokeDasharray="14 10"
                                strokeDashoffset={-frame * 2.5}
                            />
                            <circle cx={pinPt[0] - 260} cy={pinPt[1] - 190} r={10} fill={theme.secondaryHighlight} stroke="#FFFFFF" strokeWidth={3} />
                        </g>
                    )}
                </svg>

                {/* 3D地面から垂直に立ち上がるビルボード・ピンカード（歪みゼロで立体浮遊！） */}
                {pinPt && act.pin_label && !hideLabelsForCenterImpact && (
                    <div
                        style={{
                            position: "absolute",
                            left: pinPt[0],
                            top: pinPt[1],
                            transformOrigin: "50% 100%",
                            transform: isGlobe
                                ? "translate(-50%, -100%)"
                                : `translate(-50%, -100%) rotateZ(${(-curBearing).toFixed(2)}deg) rotateX(${(-curPitch).toFixed(2)}deg) scale(0.84)`,
                            display: "flex",
                            flexDirection: "column",
                            alignItems: "center",
                            pointerEvents: "none",
                        }}
                    >
                        <div
                            style={{
                                background: theme.cardBg,
                                border: `3px solid ${theme.accent}`,
                                borderRadius: 12,
                                padding: "8px 22px",
                                color: theme.textPrimary,
                                fontSize: 22,
                                fontWeight: 900,
                                letterSpacing: 1.2,
                                whiteSpace: "nowrap",
                                boxShadow: "0 18px 36px rgba(0,0,0,0.65)",
                            }}
                        >
                            {act.pin_label.toUpperCase()}
                        </div>
                        <div style={{ width: 4, height: 42, background: theme.accent }} />
                    </div>
                )}
                </div>
            </div>

            {/* 左上の境界線凡例カード（通常フル画面マップ時のみ表示） */}
            {!isGlobe && !compactMode && !hideLabelsForCenterImpact && customLines.length > 0 && (
                <div
                    style={{
                        position: "absolute",
                        top: 272,
                        left: 44,
                        zIndex: 5,
                        background: theme.cardBg,
                        border: `2px solid ${theme.cardBorder}`,
                        borderRadius: 14,
                        padding: "12px 18px",
                        display: "flex",
                        flexDirection: "column",
                        gap: 8,
                        boxShadow: "0 14px 30px rgba(0,0,0,0.45)",
                        pointerEvents: "none",
                    }}
                >
                    {customLines.map((cl, idx) => (
                        <div key={idx} style={{ display: "flex", alignItems: "center", gap: 12 }}>
                            <svg width={36} height={10}>
                                <line
                                    x1={0}
                                    y1={5}
                                    x2={36}
                                    y2={5}
                                    stroke={cl.color || theme.accent}
                                    strokeWidth={4.5}
                                    strokeDasharray={cl.dashed ? "8 5" : undefined}
                                />
                            </svg>
                            <span style={{ color: theme.textPrimary, fontSize: 16, fontWeight: 900, letterSpacing: 0.8 }}>
                                {cl.label}
                            </span>
                        </div>
                    ))}
                </div>
            )}

            {/* 控えめなリアルタイム座標 HUD テレメトリ */}
            {isRadar && (
                <svg width={1080} height={stageHeight} style={{ position: "absolute", inset: 0, zIndex: 4, pointerEvents: "none" }}>
                    <g transform={`translate(${focalX}, ${focalY})`}>
                        {[150, 290, 430].map((r) => (
                            <circle key={r} r={r} fill="none" stroke="#34D399" strokeOpacity={0.34} strokeWidth={2.5} strokeDasharray="8 8" />
                        ))}
                        <g transform={`rotate(${radarAngle})`}>
                            <path d="M 0,0 L 0,-430 A 430,430 0 0,1 260,-342 Z" fill="rgba(52, 211, 153, 0.22)" />
                            <line x1={0} y1={0} x2={0} y2={-430} stroke="#34D399" strokeWidth={4} />
                        </g>
                    </g>
                </svg>
            )}
            {isSpotlight && (
                <div
                    style={{
                        position: "absolute",
                        inset: 0,
                        zIndex: 3,
                        pointerEvents: "none",
                        background: "radial-gradient(circle at 50% 44%, transparent 22%, rgba(2,6,23,0.78) 72%)",
                    }}
                />
            )}
            {!compactMode && !hideLabelsForCenterImpact && (
                <div
                    style={{
                        position: "absolute",
                        top: 275,
                        right: 48,
                        zIndex: 5,
                        background: "rgba(7, 13, 25, 0.68)",
                        border: `1px solid ${theme.cardBorder}`,
                        borderRadius: 8,
                        padding: "6px 14px",
                        color: theme.secondaryHighlight,
                        fontFamily: '"Consolas", "Courier New", monospace',
                        fontSize: 16,
                        fontWeight: 700,
                        letterSpacing: 1.2,
                        opacity: 0.85,
                        pointerEvents: "none",
                    }}
                >
                    {hudText}
                </div>
            )}
        </div>
    );
};
