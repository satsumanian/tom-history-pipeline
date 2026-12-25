import React from "react";
import { CalculateMetadataFunction, Composition, Still, staticFile } from "remotion";
import {
    EdgeFailureBanner,
    EdgeFailureIcon,
    VaultLoopholeBanner,
    VaultLoopholeIcon,
    YouTubeBannerClean,
    YouTubeBannerTitle,
    YouTubeIcon,
} from "./BrandAssets";
import { EMPTY_TIMELINE, GeoShort, GeoShortProps } from "./GeoShort";
import { ShortThumbnail } from "./ShortThumbnail";
import { GeoTimelineData } from "./types";

const calculateMetadata: CalculateMetadataFunction<GeoShortProps> = async () => {
    try {
        const res = await fetch(staticFile("timeline.json"));
        if (res.ok) {
            const timeline: GeoTimelineData = await res.json();
            return {
                durationInFrames: Math.max(60, timeline.total_frames || 1200),
                fps: timeline.fps || 30,
                width: 1080,
                height: 1920,
                props: { timeline },
            };
        }
    } catch {
        // 初回Studio起動時にtimeline.json未配置でも落ちないようにフォールバック
    }
    return {
        durationInFrames: 300,
        fps: 30,
        width: 1080,
        height: 1920,
        props: { timeline: EMPTY_TIMELINE },
    };
};

export const RemotionRoot: React.FC = () => {
    return (
        <>
            <Composition
                id="GeoShort"
                component={GeoShort}
                durationInFrames={1200}
                fps={30}
                width={1080}
                height={1920}
                defaultProps={{ timeline: EMPTY_TIMELINE }}
                calculateMetadata={calculateMetadata}
            />
            <Still
                id="ShortThumbnail"
                component={ShortThumbnail}
                width={1080}
                height={1920}
                defaultProps={{ timeline: EMPTY_TIMELINE }}
                calculateMetadata={calculateMetadata}
            />
            {/* Ch.1: GeoMystery ブランディング */}
            <Still id="YouTubeIcon" component={YouTubeIcon} width={1024} height={1024} />
            <Still id="YouTubeBannerClean" component={YouTubeBannerClean} width={2560} height={1440} />
            <Still
                id="YouTubeBannerTitle"
                component={YouTubeBannerTitle}
                width={2560}
                height={1440}
                defaultProps={{
                    headline: "HIDDEN BORDERS",
                    subline: "UNTOLD MYSTERIES ON THE WORLD MAP",
                }}
            />
            {/* Ch.2: Vault & Loophole ブランディング */}
            <Still id="VaultLoopholeIcon" component={VaultLoopholeIcon} width={1024} height={1024} />
            <Still
                id="VaultLoopholeBanner"
                component={VaultLoopholeBanner}
                width={2560}
                height={1440}
                defaultProps={{
                    headline: "VAULT & LOOPHOLE",
                    subline: "CORPORATE DOWNFALLS, MONEY TRAPS & LEGAL BACKFIRES",
                }}
            />
            {/* Ch.3: Edge of Failure ブランディング */}
            <Still id="EdgeFailureIcon" component={EdgeFailureIcon} width={1024} height={1024} />
            <Still
                id="EdgeFailureBanner"
                component={EdgeFailureBanner}
                width={2560}
                height={1440}
                defaultProps={{
                    headline: "EDGE OF FAILURE",
                    subline: "ENGINEERING DISASTERS, SPACE RESCUES & EXTREME SURVIVAL",
                }}
            />
        </>
    );
};
