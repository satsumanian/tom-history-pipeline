from typing import Literal
from pydantic import BaseModel

BiomeType = Literal[
    "classical_stone",
    "medieval_europe",
    "desert_adobe",
    "east_asian_timber",
    "industrial_brick",
    "frontier_wood",
]

CameraType = Literal[
    "wide_drop",
    "street_follow",
    "closeup_tom",
    "closeup_npc",
    "overhead_map",
    "split_compare",
    "dramatic_zoom",
]

SpeakerType = Literal["narrator", "tom", "npc"]

ActionType = Literal[
    "walk",
    "idle",
    "shock",
    "check_phone",
    "point",
    "angry",
    "bow_apology",
    "eat",
]

SfxType = Literal[
    "none",
    "warp",
    "footsteps",
    "bump",
    "buzzer",
    "chime",
    "whoosh",
    "tension",
    "cash",
    "crowd_gasp",
]

DiagramType = Literal["none", "overhead_map", "dos_and_donts", "price_compare", "fact_badge"]


class CriticIssue(BaseModel):
    beat_id: int
    issue: str
    fix: str


class DebateFeedback(BaseModel):
    score: int
    must_fix: list[CriticIssue]


class DiagramPayload(BaseModel):
    type: DiagramType
    title: str
    left_label: str
    right_label: str
    value_highlight: str


class Beat(BaseModel):
    beat_id: int
    section: Literal["hook", "shock_1", "shock_2", "shock_3", "outro"]
    speaker: SpeakerType
    line: str
    highlight_words: list[str]
    pause_after_ms: int
    camera: CameraType
    tom_action: ActionType
    npc_role: str
    npc_action: ActionType
    sfx: SfxType
    diagram: DiagramPayload
    fact_source_note: str


class EpisodeScript(BaseModel):
    episode_id: str
    title: str
    era_label: str
    biome: BiomeType
    time_of_day: Literal["morning", "noon", "sunset", "night"]
    weather: Literal["clear", "rain", "dust", "sakura", "fog"]
    beats: list[Beat]
    x_post_caption: str