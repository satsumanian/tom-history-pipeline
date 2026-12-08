/**
 * 地理・歴史ミステリー Shorts 用 5大ビジュアルテーマ定義
 * チャンネル一覧でのテンプレート感・量産感を排除するため、トピックに応じて配色・質感を自動切替する。
 */

export interface GeoTheme {
    id: string;
    bg: string;
    bgSecondary: string;
    ocean: string;
    land: string;
    landStroke: string;
    graticule: string;
    primaryHighlight: string;
    secondaryHighlight: string;
    dangerFill: string;
    dangerStroke: string;
    accent: string;
    accentText: string;
    textPrimary: string;
    textMuted: string;
    cardBg: string;
    cardBorder: string;
    isLight: boolean;
    gridOpacity: number;
}

export const GEO_THEMES: Record<string, GeoTheme> = {
    tactical_dark: {
        id: "tactical_dark",
        bg: "#070D19",
        bgSecondary: "#0C182D",
        ocean: "#091526",
        land: "#172640",
        landStroke: "#2D4770",
        graticule: "rgba(56, 189, 248, 0.14)",
        primaryHighlight: "#EF4444",
        secondaryHighlight: "#38BDF8",
        dangerFill: "rgba(239, 68, 68, 0.34)",
        dangerStroke: "#F87171",
        accent: "#FACC15",
        accentText: "#0F172A",
        textPrimary: "#F8FAFC",
        textMuted: "#94A3B8",
        cardBg: "rgba(15, 23, 42, 0.92)",
        cardBorder: "rgba(56, 189, 248, 0.45)",
        isLight: false,
        gridOpacity: 0.14,
    },
    vintage_parchment: {
        id: "vintage_parchment",
        bg: "#EFE6D4",
        bgSecondary: "#E3D6BE",
        ocean: "#D6CBB4",
        land: "#E7DEC8",
        landStroke: "#7D684E",
        graticule: "rgba(120, 93, 62, 0.22)",
        primaryHighlight: "#B91C1C",
        secondaryHighlight: "#1D4ED8",
        dangerFill: "rgba(185, 28, 28, 0.26)",
        dangerStroke: "#991B1B",
        accent: "#D97706",
        accentText: "#FFFBEB",
        textPrimary: "#1C1917",
        textMuted: "#57534E",
        cardBg: "rgba(255, 250, 240, 0.95)",
        cardBorder: "#92400E",
        isLight: true,
        gridOpacity: 0.16,
    },
    satellite_earth: {
        id: "satellite_earth",
        bg: "#031322",
        bgSecondary: "#062138",
        ocean: "#041B30",
        land: "#1A3D34",
        landStroke: "#326B5D",
        graticule: "rgba(34, 211, 238, 0.14)",
        primaryHighlight: "#10B981",
        secondaryHighlight: "#22D3EE",
        dangerFill: "rgba(245, 158, 11, 0.32)",
        dangerStroke: "#FBBF24",
        accent: "#22D3EE",
        accentText: "#082F49",
        textPrimary: "#F0FDFA",
        textMuted: "#99F6E4",
        cardBg: "rgba(6, 30, 48, 0.92)",
        cardBorder: "rgba(34, 211, 238, 0.45)",
        isLight: false,
        gridOpacity: 0.12,
    },
    editorial_vox: {
        id: "editorial_vox",
        bg: "#F6F5F0",
        bgSecondary: "#ECEAE2",
        ocean: "#D7E6F2",
        land: "#F4EFE4",
        landStroke: "#475569",
        graticule: "rgba(71, 85, 105, 0.18)",
        primaryHighlight: "#DC2626",
        secondaryHighlight: "#2563EB",
        dangerFill: "rgba(220, 38, 38, 0.26)",
        dangerStroke: "#DC2626",
        accent: "#FACC15",
        accentText: "#0F172A",
        textPrimary: "#0F172A",
        textMuted: "#475569",
        cardBg: "rgba(255, 255, 255, 0.96)",
        cardBorder: "#0F172A",
        isLight: true,
        gridOpacity: 0.2,
    },
    cold_alert: {
        id: "cold_alert",
        bg: "#0E1219",
        bgSecondary: "#171E29",
        ocean: "#0B1018",
        land: "#242E3D",
        landStroke: "#475569",
        graticule: "rgba(245, 158, 11, 0.16)",
        primaryHighlight: "#F59E0B",
        secondaryHighlight: "#EF4444",
        dangerFill: "rgba(239, 68, 68, 0.36)",
        dangerStroke: "#F59E0B",
        accent: "#EF4444",
        accentText: "#FFFFFF",
        textPrimary: "#F8FAFC",
        textMuted: "#CBD5E1",
        cardBg: "rgba(20, 26, 36, 0.94)",
        cardBorder: "rgba(245, 158, 11, 0.55)",
        isLight: false,
        gridOpacity: 0.15,
    },
};

export function getTheme(themeId?: string): GeoTheme {
    if (themeId && GEO_THEMES[themeId]) {
        return GEO_THEMES[themeId];
    }
    return GEO_THEMES.tactical_dark;
}
