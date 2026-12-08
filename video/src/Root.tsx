import React from "react";
import { CalculateMetadataFunction, Composition, staticFile } from "remotion";
import { EMPTY_TIMELINE, GeoShort, GeoShortProps } from "./GeoShort";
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
    );
};
