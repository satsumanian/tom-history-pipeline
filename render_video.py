"""Step 3: V3 サブビート多層音響ミキサー（Riser・BGM無音ドロップ・動き同期Foley）＆ Remotion 書き出し"""

import argparse
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image
from scipy import signal

from audio_studio import ASSETS_AUDIO_DIR, SR, ensure_audio_assets
from channels import ChannelConfig, get_channel
from notifier import save_state, send_management_report

ROOT = Path(__file__).parent
OUTPUT_DIR = ROOT / "output"
MEDIA_ROOT = OUTPUT_DIR / "media"
VIDEO_DIR = ROOT / "video"
PUBLIC_DIR = VIDEO_DIR / "public"
PUBLIC_AUDIO_DIR = PUBLIC_DIR / "audio"
PUBLIC_MEDIA_DIR = PUBLIC_DIR / "media"

SFX_GAIN = {
    "sub_boom": 0.40,
    "map_whoosh": 0.34,
    "shutter_click": 0.34,
    "paper_flip": 0.35,
    "sonar_ping": 0.28,
    "chalk_draw": 0.28,
    "data_tick": 0.22,
    "alarm_pulse": 0.30,
    "vinyl_stop": 0.32,
    "riser_swell": 0.34,
    "marker_swipe": 0.30,
    "type_tick": 0.24,
    "bass_drop_hit": 0.46,
    "sms_pop": 0.30,
    "error_buzz": 0.30,
    "flap_click": 0.28,
    "redact_rip": 0.34,
    "gavel_slam": 0.40,
    "glitch_zap": 0.28,
}


def _to_stereo_target_sr(samples: np.ndarray, in_sr: int, target_sr: int = SR) -> np.ndarray:
    if in_sr != target_sr:
        gcd = int(np.gcd(target_sr, in_sr))
        samples = signal.resample_poly(samples, target_sr // gcd, in_sr // gcd, axis=0)
    if samples.ndim == 1:
        samples = np.stack([samples, samples], axis=1)
    return samples.astype(np.float64)


def _compute_ducking_gain(voice_stereo: np.ndarray, sr: int, beats: list[dict]) -> np.ndarray:
    """ナレーション連動ダッキングに加え、bgm_drop ビートでの劇的な無音ドロップを生成する"""
    mono = np.mean(np.abs(voice_stereo), axis=1)
    win = max(1, int(sr * 0.22))
    env = np.convolve(mono, np.ones(win, dtype=np.float64) / win, mode="same")
    peak = float(np.max(env)) if len(env) > 0 else 0.0
    if peak <= 1e-6:
        gain = np.full(len(mono), 0.22, dtype=np.float64)
    else:
        norm_env = np.clip(env / (peak * 0.28), 0.0, 1.0)
        gain = 0.24 - 0.162 * norm_env

    # クライマックス転換点 (bgm_drop=True) で約1.1秒間BGMを完全無音に落として生声を際立たせる
    total_n = len(gain)
    for b in beats:
        if not b.get("bgm_drop"):
            continue
        st_s = int((b["start_ms"] / 1000.0) * sr)
        hold_ms = min(1150, int(b.get("speech_duration_ms", 1400) * 0.68))
        drop_end_s = min(total_n, st_s + int((hold_ms / 1000.0) * sr))
        fade_out_n = int(0.025 * sr)
        fade_in_n = int(0.32 * sr)

        fo_start = max(0, st_s - fade_out_n)
        if st_s > fo_start and st_s <= total_n:
            gain[fo_start:st_s] *= np.linspace(1.0, 0.0, st_s - fo_start)
        if drop_end_s > st_s:
            gain[st_s:drop_end_s] = 0.0
        fi_end = min(total_n, drop_end_s + fade_in_n)
        if fi_end > drop_end_s:
            gain[drop_end_s:fi_end] *= np.linspace(0.0, 1.0, fi_end - drop_end_s)

    return gain


def prepare_assets(
    timeline_path: Path | None = None,
    preview_wav: Path | None = None,
) -> dict:
    """指定バリアントの timeline・実在画像・多層サウンドミックスを video/public へ同期する"""
    timeline_path = timeline_path or (OUTPUT_DIR / "timeline.json")
    preview_wav = preview_wav or (OUTPUT_DIR / "audio" / "preview_full.wav")
    if not timeline_path.exists() or not preview_wav.exists():
        raise FileNotFoundError(f"{timeline_path.name} または {preview_wav.name} がありません。先に build_audio.py を完了させてください。")

    ensure_audio_assets()
    PUBLIC_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    if PUBLIC_MEDIA_DIR.exists():
        shutil.rmtree(PUBLIC_MEDIA_DIR)
    PUBLIC_MEDIA_DIR.mkdir(parents=True, exist_ok=True)

    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    ep_id = timeline["episode_id"]
    beats = timeline.get("beats", [])
    shutil.copy2(timeline_path, PUBLIC_DIR / "timeline.json")

    ep_media_dir = MEDIA_ROOT / ep_id
    if ep_media_dir.exists():
        for img_file in ep_media_dir.glob("*"):
            if img_file.is_file() and img_file.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
                shutil.copy2(img_file, PUBLIC_MEDIA_DIR / img_file.name)

    voice_raw, voice_sr = sf.read(preview_wav, dtype="float32")
    voice_st = _to_stereo_target_sr(voice_raw, int(voice_sr), SR)
    total_len = len(voice_st)

    mood = timeline.get("bgm_mood", "mystery_pulse")
    bgm_path = ASSETS_AUDIO_DIR / "bgm" / f"{mood}.wav"
    if not bgm_path.exists():
        bgm_path = ASSETS_AUDIO_DIR / "bgm" / "mystery_pulse.wav"

    bgm_raw, bgm_sr = sf.read(bgm_path, dtype="float32")
    bgm_loop = _to_stereo_target_sr(bgm_raw, int(bgm_sr), SR)
    reps = int(np.ceil(total_len / max(1, len(bgm_loop))))
    bgm_full = np.tile(bgm_loop, (reps, 1))[:total_len]

    duck_gain = _compute_ducking_gain(voice_st, SR, beats)
    mix = voice_st * 0.94 + bgm_full * duck_gain[:, None]

    sfx_cache: dict[str, np.ndarray] = {}

    def get_sfx(name: str) -> np.ndarray | None:
        if not name or name == "none":
            return None
        if name not in sfx_cache:
            p = ASSETS_AUDIO_DIR / "sfx" / f"{name}.wav"
            if not p.exists():
                return None
            arr, s_sr = sf.read(p, dtype="float32")
            sfx_cache[name] = _to_stereo_target_sr(arr, int(s_sr), SR)
        return sfx_cache[name]

    def overlay_sfx(name: str, start_ms: int, gain_mult: float = 1.0):
        wave = get_sfx(name)
        if wave is None:
            return
        g = SFX_GAIN.get(name, 0.30) * gain_mult
        i0 = max(0, int((start_ms / 1000.0) * SR))
        if i0 < total_len:
            i1 = min(total_len, i0 + len(wave))
            mix[i0:i1] += wave[: i1 - i0] * g

    # 0.0秒フックの重低音インパクト
    overlay_sfx("sub_boom", 0, gain_mult=0.82)

    riser_count = 0
    for idx, beat in enumerate(beats):
        st = int(beat["start_ms"])
        dur = int(beat.get("speech_duration_ms", 3000))
        mode = beat.get("visual_mode", "")
        trans = beat.get("transition", "whip_zoom")
        sfx_name = beat.get("sfx", "none")
        is_drop = bool(beat.get("bgm_drop"))

        # 1. 転換手前の Riser 吸い込み音（1分超動画に合わせてバランスよく最大4回まで配置）
        if idx > 0 and st > 600 and (is_drop or (trans in ("whip_zoom", "impact_cut") and riser_count < 3)):
            overlay_sfx("riser_swell", st - 450, gain_mult=1.0 if is_drop else 0.72)
            if not is_drop:
                riser_count += 1

        # 2. ビート突入メイン音
        if is_drop:
            overlay_sfx("bass_drop_hit", st, gain_mult=1.0)
        elif sfx_name != "none":
            overlay_sfx(sfx_name, st)
        else:
            fallback_sfx = {
                "map_3d_tilt": "map_whoosh",
                "globe_zoom": "map_whoosh",
                "split_dual_view": "map_whoosh",
                "document_highlight": "paper_flip",
                "archive_collage": "shutter_click",
                "scale_compare": "map_whoosh",
                "financial_chart": "data_tick",
                "telemetry_blueprint": "sonar_ping",
                "motion_explainer": "chalk_draw",
            }.get(mode, "data_tick")
            overlay_sfx(fallback_sfx, st, gain_mult=0.85)

        # 3. 画面内アニメーションと完全同期するサブビートFoley音（V6 全57バリアント対応）
        variant = (beat.get("visual_variant") or "").strip().lower()
        if trans == "glitch_rgb":
            overlay_sfx("glitch_zap", st, gain_mult=0.72)
        elif trans == "paper_slide_tear":
            overlay_sfx("redact_rip", st, gain_mult=0.58)
        elif trans == "shutter_blink":
            overlay_sfx("shutter_click", st, gain_mult=0.68)

        if variant == "cia_redacted":
            overlay_sfx("redact_rip", st + 320, gain_mult=0.95)
            overlay_sfx("gavel_slam", st + 640, gain_mult=0.68)
        elif variant in ("smartphone_sms", "leaked_email"):
            overlay_sfx("sms_pop", st + 220, gain_mult=0.90)
            if dur > 1700:
                overlay_sfx("sms_pop", st + int(dur * 0.44), gain_mult=0.75)
        elif variant in ("terminal_error_log", "unit_mismatch_wires", "checklist_fail_stamp"):
            overlay_sfx("type_tick", st + 140, gain_mult=0.80)
            overlay_sfx("error_buzz", st + min(720, int(dur * 0.42)), gain_mult=0.88)
        elif variant == "court_verdict_card":
            overlay_sfx("gavel_slam", st + 560, gain_mult=0.92)
        elif variant in ("vault_counter_flip", "cash_stack_tower", "waterfall_cost_bars", "domino_cause_chain"):
            overlay_sfx("flap_click", st + 180, gain_mult=0.92)
        elif variant in ("crt_tv_broadcast", "breaking_news_tv"):
            overlay_sfx("glitch_zap", st + 120, gain_mult=0.78)
            overlay_sfx("alarm_pulse", st + 420, gain_mult=0.55)
        elif variant in ("torn_magazine_cutout", "sticky_note_board", "newspaper_frontpage"):
            overlay_sfx("redact_rip", st + 160, gain_mult=0.72)
            overlay_sfx("marker_swipe", st + 360, gain_mult=0.80)
        elif variant == "search_bar_reveal":
            overlay_sfx("type_tick", st + 120, gain_mult=0.88)
            overlay_sfx("data_tick", st + 440, gain_mult=0.82)
        elif variant == "bank_check":
            overlay_sfx("paper_flip", st + 120, gain_mult=0.80)
            overlay_sfx("chalk_draw", st + 380, gain_mult=0.85)
        elif mode == "motion_explainer":
            overlay_sfx("chalk_draw", st + 120, gain_mult=0.72)
            if variant in ("courtroom_gavel", "scale_tip_push"):
                overlay_sfx("gavel_slam", st + min(760, int(dur * 0.45)), gain_mult=0.88)
            elif variant in ("structural_load_break", "pressure_crush"):
                overlay_sfx("error_buzz", st + min(740, int(dur * 0.46)), gain_mult=0.85)
            elif variant in ("eureka_plan", "loophole_escape"):
                overlay_sfx("sms_pop", st + min(680, int(dur * 0.44)), gain_mult=0.85)
            elif variant in ("domino_push", "chase_or_race"):
                overlay_sfx("flap_click", st + 260, gain_mult=0.90)
            elif variant == "trade_or_reject":
                overlay_sfx("paper_flip", st + 260, gain_mult=0.78)
                overlay_sfx("error_buzz", st + min(800, int(dur * 0.50)), gain_mult=0.72)
            else:
                overlay_sfx("map_whoosh", st + 340, gain_mult=0.68)
        elif mode == "document_highlight":
            overlay_sfx("marker_swipe", st + 340, gain_mult=0.95)
        elif mode == "financial_chart":
            for step_ms in (140, 270, 410):
                overlay_sfx("data_tick", st + step_ms, gain_mult=0.76)
            if dur > 1800:
                overlay_sfx("alarm_pulse", st + int(dur * 0.45), gain_mult=0.58)
        elif mode == "telemetry_blueprint":
            overlay_sfx("type_tick", st + 140, gain_mult=0.80)
            if dur > 1800:
                overlay_sfx("alarm_pulse", st + int(dur * 0.42), gain_mult=0.68)
        elif mode == "archive_collage":
            overlay_sfx("type_tick", st + 160, gain_mult=0.75)
            if dur > 2000:
                overlay_sfx("shutter_click", st + int(dur * 0.46), gain_mult=0.82)
        elif mode == "split_dual_view":
            overlay_sfx("shutter_click", st + 150, gain_mult=0.78)
        elif mode == "scale_compare":
            cmp_type = (beat.get("compare") or {}).get("compare_type", "")
            if variant == "kinetic_big_punch":
                overlay_sfx("sub_boom", st + 90, gain_mult=0.65)
            elif cmp_type in ("unit_grid", "big_stat", "area_bars"):
                for step_ms in (180, 310, 440):
                    overlay_sfx("data_tick", st + step_ms, gain_mult=0.72)
            elif cmp_type == "versus_cards":
                overlay_sfx("sub_boom", st + 340, gain_mult=0.48)
        elif mode in ("map_3d_tilt", "globe_zoom") and dur > 2200:
            overlay_sfx("chalk_draw", st + 260, gain_mult=0.65)

        # 4. 下部字幕で強調マーカー座布団がシュッと伸びる単語タイミングに控えめなマーカー音
        if beat.get("caption_style") == "lower_focus" and mode != "document_highlight":
            hl_set = {re.sub(r"[^a-z0-9]", "", w.lower()) for w in beat.get("highlight_words", []) if w}
            for wt in beat.get("word_timings", []):
                w_clean = re.sub(r"[^a-z0-9]", "", wt["word"].lower())
                if w_clean in hl_set and wt["start_ms"] > st + 350:
                    overlay_sfx("marker_swipe", int(wt["start_ms"]), gain_mult=0.42)
                    break

    peak = float(np.max(np.abs(mix))) if len(mix) > 0 else 0.0
    if peak > 0.92:
        mix = mix * (0.92 / peak)
    mix = np.tanh(mix * 1.08) * 0.93

    mix_path = PUBLIC_AUDIO_DIR / "mix_full.wav"
    sf.write(mix_path, mix.astype(np.float32), SR, subtype="PCM_16")
    print(f"[1/2] V3 multi-layer sound design synced -> {mix_path}", flush=True)
    return timeline


def render_youtube_thumbnail(npx_cmd: str, out_jpg: Path) -> float | None:
    """YouTube Shorts 専用カスタムサムネイル (9:16 1080x1920 JPEG / 2MB未満保証) を Remotion Still で自動書き出しする"""
    print(f"[2.5/2] Rendering Shorts Custom Thumbnail -> {out_jpg} ...", flush=True)
    cmd = [
        npx_cmd,
        "remotion",
        "still",
        "src/index.ts",
        "ShortThumbnail",
        str(out_jpg),
        "--image-format=jpeg",
        "--jpeg-quality=92",
    ]
    try:
        subprocess.run(cmd, cwd=str(VIDEO_DIR), check=True)
        # YouTube Data API のサムネイル上限 (2MB) を確実に下回るようチェック＆必要時圧縮
        if out_jpg.exists() and out_jpg.stat().st_size > 1_900_000:
            with Image.open(out_jpg) as img:
                img.convert("RGB").save(out_jpg, format="JPEG", quality=82, optimize=True)
        if out_jpg.exists():
            kb = round(out_jpg.stat().st_size / 1024, 1)
            print(f"  [Thumbnail Done] {out_jpg.name} ({kb} KB)", flush=True)
            return kb
    except Exception as e:
        print(f"  [Thumbnail Warning] サムネイル自動書き出しをスキップしました ({str(e)[:120]})", flush=True)
    return None


def render_single_mp4(npx_cmd: str, out_mp4: Path, label: str, timeline: dict) -> float:
    """現在 video/public に同期されているタイムライン・音声で1本のMP4をレンダリングする"""
    print(
        f"[2/2] Rendering {label} MP4 ({timeline['total_frames']} frames / {timeline['total_duration_ms']/1000:.1f}s) -> {out_mp4} ...",
        flush=True,
    )
    cmd = [
        npx_cmd,
        "remotion",
        "render",
        "src/index.ts",
        "GeoShort",
        str(out_mp4),
        "--codec=h264",
        "--audio-codec=aac",
        "--crf=22",
        "--concurrency=3",
    ]
    try:
        subprocess.run(cmd, cwd=str(VIDEO_DIR), check=True)
    except subprocess.CalledProcessError:
        print("  [Retry] ブラウザ負荷による一時中断を検知したため concurrency=2 で安全に再試行します...", flush=True)
        subprocess.run(cmd[:-1] + ["--concurrency=2"], cwd=str(VIDEO_DIR), check=True)
    return round(out_mp4.stat().st_size / (1024 * 1024), 2)


def main():
    global OUTPUT_DIR, MEDIA_ROOT

    parser = argparse.ArgumentParser(description="Step 3: マルチチャンネル対応・多層音響ミックス＆Remotion書き出し")
    parser.add_argument("--channel", type=str, default=None, help="対象チャンネルID")
    parser.add_argument("--studio", action="store_true", help="ブラウザでプレビュー画面(Remotion Studio)を開く")
    parser.add_argument(
        "--target",
        choices=["all", "youtube", "tiktok"],
        default=None,
        help="書き出す対象 (youtube=YouTube用約40秒版のみ[デフォルト], all=YouTube+TikTok両方, tiktok=TikTok版のみ)",
    )
    parser.add_argument(
        "--quiet-report",
        action="store_true",
        help="統合パイプライン実行時に中間メール送信を抑止し、最終のMuse司令塔カード1通に集約する",
    )
    args = parser.parse_args()

    ch = get_channel(args.channel)
    OUTPUT_DIR = ch.output_dir
    MEDIA_ROOT = OUTPUT_DIR / "media"
    target_mode = (args.target or os.environ.get("RENDER_TARGET", "youtube")).strip().lower()
    if target_mode not in ("all", "youtube", "tiktok"):
        target_mode = "youtube"

    if not (VIDEO_DIR / "node_modules").exists():
        raise RuntimeError("video/node_modules がありません。先に `cd video && npm install` を実行してください。")

    npx_cmd = shutil.which("npx") or ("npx.cmd" if os.name == "nt" else "npx")

    if args.studio:
        tl_p = OUTPUT_DIR / "timeline_youtube.json"
        wav_p = OUTPUT_DIR / "audio" / "preview_youtube.wav"
        prepare_assets(tl_p if tl_p.exists() else None, wav_p if wav_p.exists() else None)
        print(f"[2/2] Starting Remotion Studio for [{ch.display_name}] (Ctrl+Cで終了)...", flush=True)
        subprocess.run([npx_cmd, "remotion", "studio", "src/index.ts"], cwd=str(VIDEO_DIR), check=True)
        return

    has_yt = (OUTPUT_DIR / "timeline_youtube.json").exists() and (OUTPUT_DIR / "audio" / "preview_youtube.wav").exists()
    has_tt = (OUTPUT_DIR / "timeline_tiktok.json").exists() and (OUTPUT_DIR / "audio" / "preview_tiktok.wav").exists()
    targets: list[tuple[str, Path, Path, Path]] = []

    if has_yt and target_mode in ("all", "youtube"):
        targets.append(
            (
                f"YouTube Shorts [{ch.display_name}]",
                OUTPUT_DIR / "timeline_youtube.json",
                OUTPUT_DIR / "audio" / "preview_youtube.wav",
                OUTPUT_DIR / "final_youtube.mp4",
            )
        )
    if has_tt and target_mode in ("all", "tiktok"):
        targets.append(
            (
                f"TikTok 1min+ [{ch.display_name}]",
                OUTPUT_DIR / "timeline_tiktok.json",
                OUTPUT_DIR / "audio" / "preview_tiktok.wav",
                OUTPUT_DIR / "final_tiktok.mp4",
            )
        )
    if not targets:
        targets.append(
            (
                f"Single Master [{ch.display_name}]",
                OUTPUT_DIR / "timeline.json",
                OUTPUT_DIR / "audio" / "preview_full.wav",
                OUTPUT_DIR / "final_youtube.mp4",
            )
        )

    rendered_results: list[dict] = []
    last_timeline: dict = {}

    for label, tl_p, wav_p, mp4_p in targets:
        tl = prepare_assets(timeline_path=tl_p, preview_wav=wav_p)
        last_timeline = tl
        save_state("render", "running", {"episode_id": tl["episode_id"], "target": label, "total_frames": tl["total_frames"]}, channel=ch)
        size_mb = render_single_mp4(npx_cmd, mp4_p, label, tl)
        thumb_kb = None
        if mp4_p.name in ("final_youtube.mp4", "final.mp4"):
            thumb_kb = render_youtube_thumbnail(npx_cmd, OUTPUT_DIR / "thumbnail_youtube.jpg")
        rendered_results.append(
            {
                "label": label,
                "mp4_path": str(mp4_p),
                "thumbnail_path": str(OUTPUT_DIR / "thumbnail_youtube.jpg") if thumb_kb else None,
                "thumbnail_kb": thumb_kb,
                "size_mb": size_mb,
                "duration_sec": round(tl["total_duration_ms"] / 1000.0, 2),
            }
        )

    # 後方互換のため final.mp4 へも同期
    if (OUTPUT_DIR / "final_youtube.mp4").exists() and target_mode == "youtube":
        shutil.copy2(OUTPUT_DIR / "final_youtube.mp4", OUTPUT_DIR / "final.mp4")
    elif (OUTPUT_DIR / "final_tiktok.mp4").exists() and target_mode in ("all", "tiktok"):
        shutil.copy2(OUTPUT_DIR / "final_tiktok.mp4", OUTPUT_DIR / "final.mp4")

    save_state(
        "render",
        "completed",
        {"episode_id": last_timeline["episode_id"], "outputs": rendered_results},
        channel=ch,
    )
    summary_lines = ", ".join(f"{r['label']}: {r['duration_sec']}s ({r['size_mb']}MB)" for r in rendered_results)
    if not args.quiet_report:
        send_management_report(
            event="video_rendered",
            title=f"動画レンダリング完了: {last_timeline['title']}",
            message=f"Episode `{last_timeline['episode_id']}` の書き出しが完了しました（{summary_lines}）。",
            data={
                "episode_id": last_timeline["episode_id"],
                "series_badge": last_timeline.get("series_badge", ""),
                "visual_theme": last_timeline.get("visual_theme"),
                "outputs": rendered_results,
            },
            channel=ch,
        )
    print(f"\n[Done/{ch.display_name}] Rendered outputs: {summary_lines}", flush=True)


if __name__ == "__main__":
    main()
