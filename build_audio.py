"""Step 2: Gemini 3.8 TTS バッチ音声生成・厳密境界分割・スタジオ声質マスタリング

改良ポイント:
1. 1人語りドキュメンタリーナレーター (Orus) を最大4ビート/バッチで生成（1話わずか2〜3リクエスト）。
2. DP無音分割の境界品質検査＋真の最小エネルギー谷スナップにより、別ビートの音声漏れを防止。
3. FFmpeg (atempo=1.12 + ラジオEQ + コンプレッサー) により 200-215 WPM の小気味よいテンポと
   44100 Hz マスター音声へ変換（FFmpeg不在時は scipy 処理へフォールバック）。
4. 冒頭無音 0ms・終端余韻 60ms により、0.0秒フックとシームレスループを実現。
5. 日次上限 (429) 到達時は終了コード 75 (EXIT_QUOTA_PAUSED) で安全停止。
"""

import argparse
import base64
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import requests
import soundfile as sf
from dotenv import load_dotenv
from scipy import signal

from channels import ChannelConfig, get_channel
from notifier import EXIT_QUOTA_PAUSED, get_next_quota_reset, save_state, send_management_report

load_dotenv()

ROOT = Path(__file__).parent
MODELS_DIR = ROOT / "models"
OUTPUT_DIR = ROOT / "output"
AUDIO_DIR = OUTPUT_DIR / "audio"
CACHE_DIR = OUTPUT_DIR / "audio_cache_v3"

API_KEY = os.environ.get("GEMINI_API_KEY")
PRIMARY_TTS_MODEL = os.environ.get("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts").strip()
TTS_DELAY_SEC = float(os.environ.get("GEMINI_TTS_DELAY_SEC", "21.0"))
NARRATOR_VOICE = os.environ.get("GEMINI_NARRATOR_VOICE", "Orus").strip() or "Orus"
TEMPO_SPEED = float(os.environ.get("NARRATION_TEMPO", "1.14"))
MIN_TIKTOK_DURATION_MS = int(os.environ.get("MIN_VIDEO_DURATION_MS", "61800"))
MAX_BEATS_PER_BATCH = 5
TARGET_SR = 44100
FPS = 30

TTS_MODEL_CHAIN = [PRIMARY_TTS_MODEL]
for fallback_m in ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"):
    if fallback_m not in TTS_MODEL_CHAIN:
        TTS_MODEL_CHAIN.append(fallback_m)

TONE_STYLES = {
    "intriguing_hook": "captivating urgent curiosity, crisp engaging American documentary narrator, fast articulate pacing",
    "analytical_fast": "sharp investigative documentary storytelling, brisk informative cadence, clear emphasis",
    "dramatic_reveal": "weighty dramatic reveal, heightened tension yet crisp natural pacing",
    "wry_twist": "amused disbelief, witty ironic documentary emphasis, tight pacing",
    "loop_wrap": "flowing unresolved transition leading directly forward without dropping pitch at the end",
}


def strip_vocal_tags(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", text)).strip()


def find_ffmpeg() -> str | None:
    """PATH または WinGet / node_modules から ffmpeg 実行ファイルを探索する"""
    direct = shutil.which("ffmpeg")
    if direct:
        return direct
    winget_root = Path.home() / "AppData" / "Local" / "Microsoft" / "WinGet" / "Packages"
    if winget_root.exists():
        for exe in winget_root.rglob("ffmpeg.exe"):
            return str(exe)
    remotion_root = ROOT / "video" / "node_modules"
    if remotion_root.exists():
        for exe in remotion_root.rglob("ffmpeg.exe"):
            return str(exe)
    return None


def find_audio_b64(obj) -> str | None:
    if isinstance(obj, dict):
        if obj.get("type") == "audio" and isinstance(obj.get("data"), str):
            return obj["data"]
        if isinstance(obj.get("output_audio"), dict) and isinstance(obj["output_audio"].get("data"), str):
            return obj["output_audio"]["data"]
        for v in obj.values():
            found = find_audio_b64(v)
            if found:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = find_audio_b64(item)
            if found:
                return found
    return None


def decode_audio_bytes(raw_bytes: bytes) -> tuple[np.ndarray, int]:
    if raw_bytes.startswith(b"RIFF"):
        samples, sr = sf.read(io.BytesIO(raw_bytes), dtype="float32")
        if samples.ndim > 1:
            samples = samples.mean(axis=1)
        return samples.astype(np.float32), int(sr)
    samples = np.frombuffer(raw_bytes, dtype=np.int16).astype(np.float32) / 32768.0
    return samples, 24000


def normalize_audio(samples: np.ndarray, target_peak: float = 0.86) -> np.ndarray:
    peak = float(np.max(np.abs(samples))) if len(samples) > 0 else 0.0
    if peak > 0:
        samples = samples * (target_peak / peak)
    return samples.astype(np.float32)


def apply_micro_fades(samples: np.ndarray, sr: int, fade_in_ms: float = 6.0, fade_out_ms: float = 12.0) -> np.ndarray:
    out = samples.copy()
    fi = min(len(out) // 3, int(sr * fade_in_ms / 1000.0))
    fo = min(len(out) // 3, int(sr * fade_out_ms / 1000.0))
    if fi > 1:
        out[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    if fo > 1:
        out[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    return out


def trim_silence(
    samples: np.ndarray,
    sample_rate: int,
    threshold_ratio: float = 0.022,
    head_pad_ms: float = 14.0,
    tail_pad_ms: float = 28.0,
) -> np.ndarray:
    if len(samples) == 0:
        return samples
    peak = float(np.max(np.abs(samples)))
    thresh = max(0.008, peak * threshold_ratio)
    non_silent = np.where(np.abs(samples) > thresh)[0]
    if len(non_silent) == 0:
        return samples
    head_pad = int(sample_rate * (head_pad_ms / 1000.0))
    tail_pad = int(sample_rate * (tail_pad_ms / 1000.0))
    start = max(0, int(non_silent[0]) - head_pad)
    end = min(len(samples), int(non_silent[-1]) + tail_pad)
    return samples[start:end]


def call_gemini_tts_rest(model_name: str, voice: str, batch_beats: list[dict], single_block: bool = False) -> tuple[np.ndarray, int]:
    """Gemini 3.8 TTS REST API を直接呼び出し、バッチ音声を取得する"""
    if single_block or len(batch_beats) == 1:
        joined_text = "\n\n".join(b["line"].strip() for b in batch_beats)
        base_style = batch_beats[0]["_full_style"]
        if len(batch_beats) > 1:
            base_style = f"{base_style}, pause clearly for 1.2 seconds between each separate paragraph"
        content_parts = [
            {
                "type": "text",
                "text": joined_text,
                "annotations": [{"type": "speech_metadata", "style": base_style}],
            }
        ]
    else:
        content_parts = []
        for idx, b in enumerate(batch_beats):
            txt = b["line"].strip()
            if idx < len(batch_beats) - 1:
                txt += "\n\n"
            st = f"{b['_full_style']}, pause clearly for 1.2 seconds after finishing this sentence"
            content_parts.append(
                {
                    "type": "text",
                    "text": txt,
                    "annotations": [{"type": "speech_metadata", "style": st}],
                }
            )

    payload = {
        "model": model_name,
        "input": [{"type": "user_input", "content": content_parts}],
        "response_format": {"type": "audio"},
        "generation_config": {"speech_config": [{"voice": voice}]},
    }

    res = requests.post(
        "https://generativelanguage.googleapis.com/v1beta/interactions",
        headers={"x-goog-api-key": API_KEY, "Content-Type": "application/json"},
        json=payload,
        timeout=60,
    )

    if res.status_code == 400 and not single_block and len(batch_beats) > 1:
        return call_gemini_tts_rest(model_name, voice, batch_beats, single_block=True)

    if res.status_code != 200:
        raise RuntimeError(f"HTTP {res.status_code}: {res.text[:260]}")

    body = res.json()
    b64_data = find_audio_b64(body)
    if not b64_data:
        raise RuntimeError(f"Audio data not found in response keys: {list(body.keys())}")
    return decode_audio_bytes(base64.b64decode(b64_data))


def split_batch_audio(samples: np.ndarray, sr: int, batch_beats: list[dict]) -> list[np.ndarray]:
    """10msフレームRMS無音検出＋文字数重み付きDP＋境界最小エネルギー再スナップで厳密分割する"""
    n = len(batch_beats)
    trimmed = trim_silence(samples, sr, head_pad_ms=20.0, tail_pad_ms=30.0)
    if n == 1 or len(trimmed) < int(sr * 0.4):
        return [apply_micro_fades(normalize_audio(trimmed), sr)] * n

    win = max(1, int(sr * 0.02))
    hop = max(1, int(sr * 0.008))
    sq = trimmed.astype(np.float64) ** 2
    rms = np.sqrt(np.maximum(np.convolve(sq, np.ones(win) / win, mode="same")[::hop], 0.0))
    peak_rms = float(np.max(rms)) if len(rms) > 0 else 0.0
    thresh = max(0.010, 0.048 * peak_rms)

    def extract_candidates(min_gap_frames: int) -> list[tuple[int, float]]:
        silent = rms < thresh
        cands = []
        i = 0
        m = len(silent)
        while i < m:
            if silent[i]:
                j = i
                while j < m and silent[j]:
                    j += 1
                if i > 0 and j < m and (j - i) >= min_gap_frames:
                    # 区間内で最もエネルギーが小さい中心寄りフレームを選ぶ
                    local_slice = rms[i:j]
                    best_local = i + int(np.argmin(local_slice))
                    cands.append((best_local * hop, (j - i) * (hop * 1000.0 / sr)))
                i = j
            else:
                i += 1
        return cands

    k = n - 1
    candidates = extract_candidates(min_gap_frames=16)
    if len(candidates) < k:
        candidates = extract_candidates(min_gap_frames=8)
    if len(candidates) < k:
        candidates = extract_candidates(min_gap_frames=4)

    if len(candidates) < k:
        existing_pos = {c[0] for c in candidates}
        grid = max(k * 4, 14)
        seg = len(rms) // (grid + 1)
        for g in range(1, grid + 1):
            lo = max(1, g * seg - seg // 2)
            hi = min(len(rms) - 1, g * seg + seg // 2)
            if hi > lo:
                idx = lo + int(np.argmin(rms[lo:hi]))
                pos = idx * hop
                if pos not in existing_pos:
                    candidates.append((pos, 15.0))
                    existing_pos.add(pos)
        candidates.sort(key=lambda x: x[0])

    # 音節/文字数重み＋句読点ポーズ重みで目標分割位置を推定
    weights = []
    for b in batch_beats:
        txt = strip_vocal_tags(b["line"])
        char_w = max(5, len(re.sub(r"[^A-Za-z0-9]", "", txt)))
        punct_w = 3.0 * len(re.findall(r"[.,!?;:—]", txt))
        weights.append(char_w + punct_w + 5.0)

    total_w = float(sum(weights))
    cum_w = 0.0
    targets = []
    for w in weights[:-1]:
        cum_w += w
        targets.append((cum_w / total_w) * len(trimmed))

    m = len(candidates)
    min_seg = int(sr * 0.45)
    inf = 1e18
    dp = np.full((k, m), inf, dtype=np.float64)
    parent = np.full((k, m), -1, dtype=np.int32)

    def cut_cost(ci: int, target_pos: float) -> float:
        pos, dur_ms = candidates[ci]
        pos_err = abs(pos - target_pos) / max(len(trimmed), 1)
        silence_bonus = 0.28 * min(dur_ms, 1200.0) / 1200.0
        return pos_err - silence_bonus

    for j in range(m):
        pos = candidates[j][0]
        pen = 0.0 if pos >= min_seg else 0.65
        dp[0, j] = cut_cost(j, targets[0]) + pen

    for step in range(1, k):
        for j in range(step, m):
            base_c = cut_cost(j, targets[step])
            pos_j = candidates[j][0]
            best_val = inf
            best_p = -1
            for p in range(step - 1, j):
                gap = pos_j - candidates[p][0]
                if gap <= 0:
                    continue
                pen = 0.0 if gap >= min_seg else 0.65
                val = dp[step - 1, p] + base_c + pen
                if val < best_val:
                    best_val = val
                    best_p = p
            dp[step, j] = best_val
            parent[step, j] = best_p

    best_last = -1
    best_total = inf
    for j in range(k - 1, m):
        tail_pen = 0.0 if (len(trimmed) - candidates[j][0]) >= min_seg else 0.65
        if dp[k - 1, j] + tail_pen < best_total:
            best_total = dp[k - 1, j] + tail_pen
            best_last = j

    cut_indices = []
    cur = best_last
    for step in range(k - 1, -1, -1):
        cut_indices.append(candidates[cur][0])
        cur = int(parent[step, cur])
    cut_indices.reverse()

    # 境界微調整：切り目の前後120ms以内にさらに低いRMS谷があればスナップ
    refined_cuts = []
    snap_radius = int(sr * 0.12)
    win_e = max(1, int(sr * 0.015))
    for c_pos in cut_indices:
        lo = max(1, c_pos - snap_radius)
        hi = min(len(trimmed) - 1, c_pos + snap_radius)
        if hi - lo > win_e:
            local_sq = trimmed[lo:hi].astype(np.float64) ** 2
            local_env = np.convolve(local_sq, np.ones(win_e) / win_e, mode="valid")
            if len(local_env) > 0:
                best_offset = int(np.argmin(local_env)) + win_e // 2
                c_pos = lo + best_offset
        refined_cuts.append(c_pos)

    bounds = [0] + refined_cuts + [len(trimmed)]
    clips = []
    for a, b_idx in zip(bounds[:-1], bounds[1:]):
        chunk = trim_silence(trimmed[a:b_idx], sr, threshold_ratio=0.024, head_pad_ms=14.0, tail_pad_ms=26.0)
        if len(chunk) == 0:
            chunk = np.zeros(int(sr * 0.2), dtype=np.float32)
        clips.append(apply_micro_fades(normalize_audio(chunk), sr))
    return clips


def compress_internal_pauses(
    samples: np.ndarray,
    sr: int,
    min_silence_ms: float = 210.0,
    keep_silence_ms: float = 95.0,
) -> np.ndarray:
    """セリフ内部の210ms以上の長い無音区間を95msへ自然に短縮し、プロ編集のジャンプカット的テンポを作る"""
    if len(samples) < int(sr * 0.4):
        return samples
    win = max(1, int(sr * 0.015))
    hop = max(1, int(sr * 0.005))
    sq = samples.astype(np.float64) ** 2
    rms = np.sqrt(np.maximum(np.convolve(sq, np.ones(win) / win, mode="same")[::hop], 0.0))
    peak = float(np.max(rms)) if len(rms) > 0 else 0.0
    if peak <= 0:
        return samples
    thresh = max(0.008, peak * 0.038)
    silent = rms < thresh

    min_frames = int(min_silence_ms / (hop * 1000.0 / sr))
    keep_samples = int(sr * (keep_silence_ms / 1000.0))
    xfade = min(keep_samples // 3, int(sr * 0.012))

    chunks = []
    last_sample = 0
    i = 0
    m = len(silent)
    while i < m:
        if silent[i]:
            j = i
            while j < m and silent[j]:
                j += 1
            if i > 0 and j < m and (j - i) >= min_frames:
                s_idx = i * hop
                e_idx = j * hop
                if e_idx - s_idx > keep_samples + xfade * 2:
                    left_end = s_idx + keep_samples // 2
                    right_start = e_idx - keep_samples // 2
                    if left_end > last_sample:
                        seg = samples[last_sample:left_end].copy()
                        if xfade > 1 and len(seg) > xfade:
                            seg[-xfade:] *= np.linspace(1.0, 0.25, xfade, dtype=np.float32)
                        chunks.append(seg)
                    next_head = samples[right_start : min(len(samples), right_start + xfade)].copy()
                    if xfade > 1 and len(next_head) > 1:
                        next_head *= np.linspace(0.25, 1.0, len(next_head), dtype=np.float32)
                    chunks.append(next_head)
                    last_sample = min(len(samples), right_start + xfade)
            i = j
        else:
            i += 1

    if last_sample < len(samples):
        chunks.append(samples[last_sample:])
    return np.concatenate(chunks).astype(np.float32) if chunks else samples


def master_voice_clip(
    samples: np.ndarray,
    in_sr: int,
    ffmpeg_bin: str | None,
    tempo_speed: float = TEMPO_SPEED,
) -> tuple[np.ndarray, int]:
    """テンポ調整・長無音圧縮・ラジオEQ・44100 Hzリサンプリングを適用してキレあるナレーションにする"""
    if ffmpeg_bin:
        try:
            with tempfile.TemporaryDirectory() as tmpd:
                in_wav = Path(tmpd) / "in.wav"
                out_wav = Path(tmpd) / "out.wav"
                sf.write(in_wav, samples, in_sr, subtype="PCM_16")
                af_chain = (
                    f"atempo={tempo_speed:.3f},"
                    "highpass=f=75,"
                    "equalizer=f=185:t=q:w=1.2:g=1.6,"
                    "equalizer=f=3200:t=q:w=1.4:g=1.5,"
                    "acompressor=threshold=-16dB:ratio=2.4:attack=8:release=110"
                )
                subprocess.run(
                    [ffmpeg_bin, "-y", "-i", str(in_wav), "-af", af_chain, "-ar", str(TARGET_SR), "-ac", "1", str(out_wav)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=True,
                )
                proc, out_sr = sf.read(out_wav, dtype="float32")
                if proc.ndim > 1:
                    proc = proc.mean(axis=1)
                proc = compress_internal_pauses(proc, int(out_sr))
                proc = trim_silence(proc, int(out_sr), threshold_ratio=0.025, head_pad_ms=10.0, tail_pad_ms=18.0)
                return apply_micro_fades(normalize_audio(proc), int(out_sr)), int(out_sr)
        except Exception as e:
            print(f"  [VoiceMaster Warning] FFmpeg processing skipped: {e}", flush=True)

    # フォールバック：scipyによる高品質リサンプリング
    gcd = int(np.gcd(TARGET_SR, in_sr))
    up = TARGET_SR // gcd
    down = in_sr // gcd
    resamp = signal.resample_poly(samples, up, down).astype(np.float32)
    resamp = compress_internal_pauses(resamp, TARGET_SR)
    return apply_micro_fades(normalize_audio(resamp), TARGET_SR), TARGET_SR


class KokoroFallback:
    def __init__(self):
        self._kokoro = None

    def create(self, text: str) -> tuple[np.ndarray, int, str]:
        if self._kokoro is None:
            from kokoro_onnx import Kokoro
            m_path = MODELS_DIR / "kokoro-v1.0.onnx"
            v_path = MODELS_DIR / "voices-v1.0.bin"
            if not m_path.exists() or not v_path.exists():
                raise RuntimeError("Kokoroモデルが見つかりません。")
            self._kokoro = Kokoro(str(m_path), str(v_path))

        clean_text = strip_vocal_tags(text)
        samples, sr = self._kokoro.create(clean_text, voice="am_michael", speed=1.18, lang="en-us")
        return apply_micro_fades(normalize_audio(trim_silence(samples.astype(np.float32), int(sr))), int(sr)), int(sr), "kokoro:am_michael"


def estimate_word_timings(display_line: str, start_ms: int, duration_ms: int) -> list[dict]:
    """句読点間の小休止を加味して単語タイミングを算出する"""
    words = display_line.split()
    if not words:
        return []
    weights = []
    for w in words:
        clean_len = max(1, len(re.sub(r"[^A-Za-z0-9]", "", w)))
        punct_bonus = 1.8 if re.search(r"[.!?,—:;]$", w) else 0.0
        weights.append(clean_len + punct_bonus)
    total_weight = sum(weights)
    timings = []
    cursor = float(start_ms)
    for w, wt in zip(words, weights):
        w_dur = duration_ms * (wt / total_weight)
        timings.append({"word": w, "start_ms": round(cursor), "end_ms": round(cursor + w_dur)})
        cursor += w_dur
    return timings


def assemble_variant_timeline(
    script: dict,
    selected_beats: list[dict],
    beat_audio_map: dict[int, tuple[np.ndarray, int, str, str]],
    variant_name: str,
    min_target_ms: int = 0,
    outro_pad_ms: int = 60,
) -> tuple[dict, np.ndarray, int]:
    """指定されたビート群を 1.14x 高速ジャンプカットのまま結合し、タイムライン辞書と音声配列を返す"""
    n_sel = len(selected_beats)
    pauses: list[int] = []
    speech_durs: list[int] = []
    sample_rate = TARGET_SR

    for idx, beat in enumerate(selected_beats):
        samples, sr, _, _ = beat_audio_map[beat["beat_id"]]
        sample_rate = sr
        sp_ms = round(len(samples) / sample_rate * 1000)
        speech_durs.append(sp_ms)
        is_last = idx == n_sel - 1
        if is_last:
            pauses.append(0)
        elif beat.get("bgm_drop") or beat.get("section") == "twist":
            pauses.append(max(40, min(85, int(beat.get("pause_after_ms", 55)))))
        else:
            pauses.append(max(0, min(25, int(beat.get("pause_after_ms", 15)))))

    est_total = sum(speech_durs) + sum(pauses) + outro_pad_ms
    # 予備カット挿入後もあと0.8秒以内の極小微差だけ残る場合に限り、声の速度は一切変えず章転換点に微細な呼吸間を足す
    if min_target_ms > 0 and est_total < min_target_ms and n_sel > 2:
        deficit = min_target_ms - est_total
        if deficit <= 1200:
            adjustable = n_sel - 1
            idx_p = 0
            while sum(speech_durs) + sum(pauses) + outro_pad_ms < min_target_ms:
                pauses[idx_p % adjustable] += 1
                idx_p += 1

    timeline_beats = []
    full_audio_chunks = []
    current_ms = 0

    for idx, beat in enumerate(selected_beats):
        bid = beat["beat_id"]
        samples, sr, used_engine, full_style = beat_audio_map[bid]
        speech_ms = speech_durs[idx]
        pause_ms = pauses[idx]

        start_ms = current_ms
        end_ms = start_ms + speech_ms
        next_start_ms = end_ms + pause_ms

        display_line = strip_vocal_tags(beat["line"])
        beat_entry = dict(beat)
        beat_entry.update(
            {
                "variant": variant_name,
                "seq_index": idx + 1,
                "display_line": display_line,
                "audio_file": f"audio/beat_{bid:02d}_narrator.wav",
                "voice_used": used_engine,
                "applied_style": full_style,
                "pause_after_ms": pause_ms,
                "start_ms": start_ms,
                "end_ms": end_ms,
                "speech_duration_ms": speech_ms,
                "slot_duration_ms": speech_ms + pause_ms,
                "start_frame": round(start_ms / 1000 * FPS),
                "end_frame": round(end_ms / 1000 * FPS),
                "slot_end_frame": round(next_start_ms / 1000 * FPS),
                "word_timings": estimate_word_timings(display_line, start_ms, speech_ms),
            }
        )
        timeline_beats.append(beat_entry)
        full_audio_chunks.append(samples)
        if pause_ms > 0:
            full_audio_chunks.append(np.zeros(int(sample_rate * (pause_ms / 1000.0)), dtype=np.float32))
        current_ms = next_start_ms

    full_audio_chunks.append(np.zeros(int(sample_rate * (outro_pad_ms / 1000.0)), dtype=np.float32))
    total_ms = current_ms + outro_pad_ms
    full_wave = np.concatenate(full_audio_chunks) if full_audio_chunks else np.zeros(sample_rate, dtype=np.float32)

    timeline = {
        "channel_id": script.get("channel_id", "geo_mystery"),
        "channel_display_name": script.get("channel_display_name", "GeoMystery"),
        "series_badge": script.get("series_badge", ""),
        "font_profile": script.get("font_profile", "geo"),
        "split_badge_label": script.get("split_badge_label", "GEO-SYNC SPLIT"),
        "episode_id": script["episode_id"],
        "variant": variant_name,
        "title": script["title"],
        "hook_badge": script["hook_badge"],
        "region_label": script["region_label"],
        "visual_theme": script["visual_theme"],
        "bgm_mood": script["bgm_mood"],
        "comment_prompt_badge": script.get("comment_prompt_badge", ""),
        "engagement_comment": script.get("engagement_comment", ""),
        "loop_bridge_check": script.get("loop_bridge_check", ""),
        "youtube_description": script.get("youtube_description", ""),
        "x_post_caption": script.get("x_post_caption", ""),
        "topic_geo_meta": script.get("topic_geo_meta", {}),
        "media_manifest": script.get("media_manifest", []),
        "fps": FPS,
        "sample_rate": sample_rate,
        "total_duration_ms": total_ms,
        "total_frames": max(60, round(total_ms / 1000 * FPS)),
        "beats": timeline_beats,
    }
    return timeline, full_wave, sample_rate


def select_tiktok_beats(
    all_beats: list[dict],
    beat_audio_map: dict[int, tuple[np.ndarray, int, str, str]],
    min_duration_ms: int = MIN_TIKTOK_DURATION_MS,
) -> tuple[list[dict], int]:
    """TikTok版ビートを選定する。62.5秒未満なら予備の tiktok_reserve カットを1個ずつ段階的に自動投入し、1.14x高速テンポのまま1分超を保証する"""
    reserve_ids = [b["beat_id"] for b in all_beats if b.get("tier") == "tiktok_reserve"]
    target_ms = max(min_duration_ms, 62500)

    def measure_subset(active_reserve_set: set[int]) -> tuple[list[dict], int]:
        subset = [
            b for b in all_beats
            if b.get("tier", "shared") in ("shared", "tiktok_bonus") or b["beat_id"] in active_reserve_set
        ]
        tot = 60
        for idx, b in enumerate(subset):
            samples, sr, _, _ = beat_audio_map[b["beat_id"]]
            sp_ms = round(len(samples) / sr * 1000)
            pa_ms = 0 if idx == len(subset) - 1 else (55 if b.get("bgm_drop") else 15)
            tot += sp_ms + pa_ms
        return subset, tot

    # 0個 -> 1個 -> 2個 と必要な分だけ予備カットを段階投入
    for k in range(len(reserve_ids) + 1):
        sub, dur = measure_subset(set(reserve_ids[:k]))
        if dur >= target_ms or k == len(reserve_ids):
            return sub, k
    return list(all_beats), len(reserve_ids)


def main():
    global API_KEY, OUTPUT_DIR, AUDIO_DIR, CACHE_DIR, NARRATOR_VOICE, TEMPO_SPEED

    parser = argparse.ArgumentParser(description="Step 2: マルチチャンネル対応 Gemini TTS 音声合成")
    parser.add_argument("--channel", type=str, default=None, help="対象チャンネルID")
    parser.add_argument(
        "--target",
        choices=["youtube", "all"],
        default=None,
        help="youtube=YouTube用sharedビートのみ合成(TTS枠25%節約) / all=TikTok拡張版含め全ビート合成",
    )
    parser.add_argument(
        "--allow-kokoro-fallback",
        action="store_true",
        help="日次枠上限に達しても一時停止せずローカルKokoroで強制続行する場合のみ指定",
    )
    args = parser.parse_args()

    ch = get_channel(args.channel)
    OUTPUT_DIR = ch.output_dir
    AUDIO_DIR = OUTPUT_DIR / "audio"
    CACHE_DIR = OUTPUT_DIR / "audio_cache_v3"
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    API_KEY = ch.get_shared_env("GEMINI_API_KEY").strip('"').strip("'")
    # チャンネル固有ボイス・話速を適用（明示的なチャンネル別環境変数があれば優先）
    NARRATOR_VOICE = ch.get_isolated_env("GEMINI_NARRATOR_VOICE") or ch.default_voice
    tempo_env = ch.get_isolated_env("NARRATION_TEMPO")
    TEMPO_SPEED = float(tempo_env) if tempo_env else ch.default_tempo
    tone_styles = ch.tone_styles

    # YouTube集中運用時は shared ビートのみ音声合成して無料TTS枠を大幅節約（all指定でTikTok拡張版も同時生成）
    render_target = (args.target or os.environ.get("RENDER_TARGET", "youtube")).strip().lower()
    if render_target not in ("youtube", "all"):
        render_target = "youtube"

    script_path = OUTPUT_DIR / "script.json"
    if not script_path.exists():
        raise FileNotFoundError(f"{script_path} が見つかりません。先に debate_engine.py --channel {ch.channel_id} を実行してください。")
    if not API_KEY:
        raise RuntimeError(f"GEMINI_API_KEY が未設定です (channel={ch.channel_id})")

    script = json.loads(script_path.read_text(encoding="utf-8"))
    episode_id = script["episode_id"]
    kokoro_fb = KokoroFallback()
    ffmpeg_bin = find_ffmpeg()

    source_beats = script["beats"]
    if render_target == "youtube":
        active_beats = [b for b in source_beats if b.get("tier", "shared") == "shared"]
        if len(active_beats) < 3:
            active_beats = list(source_beats)
    else:
        active_beats = list(source_beats)

    prepared_beats: list[dict] = []
    for beat in active_beats:
        b = dict(beat)
        tone = b.get("narration_tone", "analytical_fast")
        b["_full_style"] = tone_styles.get(tone, tone_styles["analytical_fast"])
        prepared_beats.append(b)

    batches: list[tuple[str, list[dict]]] = []
    for i in range(0, len(prepared_beats), MAX_BEATS_PER_BATCH):
        chunk = prepared_beats[i : i + MAX_BEATS_PER_BATCH]
        batches.append((f"part#{(i // MAX_BEATS_PER_BATCH) + 1}", chunk))

    print(
        f"[1/3] [{ch.display_name}] Narrator Batch TTS Plan ({render_target} mode): {len(prepared_beats)} beats -> {len(batches)} batches "
        f"(Voice: {NARRATOR_VOICE}, Tempo: {TEMPO_SPEED}x)",
        flush=True,
    )
    print(f"      Model chain: {' -> '.join(TTS_MODEL_CHAIN)}", flush=True)

    save_state("audio", "running", {"episode_id": episode_id, "total_batches": len(batches), "target": render_target}, channel=ch)

    exhausted_models: set[str] = set()
    beat_audio_map: dict[int, tuple[np.ndarray, int, str, str]] = {}
    beat_raw_map: dict[int, tuple[np.ndarray, int, str, str]] = {}
    stats = {"gemini_batches": 0, "cache_batches": 0, "kokoro_beats": 0}
    last_api_call_time = 0.0
    completed_labels: list[str] = []

    for idx, (label, batch_beats) in enumerate(batches, 1):
        sig_payload = json.dumps(
            [{"line": b["line"], "style": b["_full_style"], "voice": NARRATOR_VOICE} for b in batch_beats],
            ensure_ascii=False,
        )
        cache_key = hashlib.sha256(sig_payload.encode("utf-8")).hexdigest()[:20]
        cache_file = CACHE_DIR / f"batch_{cache_key}.wav"

        batch_samples = None
        sr = 24000
        engine_tag = ""

        if cache_file.exists():
            batch_samples, sr = sf.read(cache_file, dtype="float32")
            batch_samples = batch_samples.astype(np.float32)
            engine_tag = f"{NARRATOR_VOICE}(cache)"
            stats["cache_batches"] += 1
            print(f"  [Batch {idx}/{len(batches)}] {label} ({len(batch_beats)} lines) -> CACHE HIT", flush=True)
        else:
            for model_name in TTS_MODEL_CHAIN:
                if model_name in exhausted_models:
                    continue

                if last_api_call_time > 0:
                    elapsed = time.time() - last_api_call_time
                    wait_sec = TTS_DELAY_SEC - elapsed
                    if wait_sec > 0.5:
                        print(f"  [Wait] 無料枠RPM回避のため {wait_sec:.0f}秒待機中...", flush=True)
                        time.sleep(wait_sec)

                for attempt in range(2):
                    print(
                        f"  [Batch {idx}/{len(batches)}] {label} ({len(batch_beats)} lines) -> {model_name} 送信中...",
                        flush=True,
                    )
                    try:
                        last_api_call_time = time.time()
                        batch_samples, sr = call_gemini_tts_rest(model_name, NARRATOR_VOICE, batch_beats)
                        sf.write(cache_file, batch_samples, sr, subtype="PCM_16")
                        engine_tag = f"{NARRATOR_VOICE}({model_name.replace('gemini-3.8-', '')})"
                        stats["gemini_batches"] += 1
                        print(f"      -> OK! ({len(batch_samples) / sr:.1f}s raw audio received)", flush=True)
                        break
                    except Exception as e:
                        err = str(e)
                        if "HTTP 429" in err or "RESOURCE_EXHAUSTED" in err:
                            if any(tok in err for tok in ("per day", "PerDay", "limit: 0")):
                                print(f"      -> [{model_name}] 本日の利用枠上限に到達", flush=True)
                                exhausted_models.add(model_name)
                                break
                            elif attempt == 0:
                                print("      -> 1分上限(RPM)のため62秒待機してリトライします...", flush=True)
                                time.sleep(62)
                                continue
                            else:
                                print(f"      -> [{model_name}] リトライ後も429のため本日枠終了と判定", flush=True)
                                exhausted_models.add(model_name)
                                break
                        else:
                            print(f"      -> APIエラー ({err[:140]})", flush=True)
                            break

                if batch_samples is not None:
                    break

        if batch_samples is not None:
            clips = split_batch_audio(batch_samples, sr, batch_beats)
            for b, raw_clip in zip(batch_beats, clips):
                mastered, m_sr = master_voice_clip(raw_clip, sr, ffmpeg_bin, tempo_speed=TEMPO_SPEED)
                beat_audio_map[b["beat_id"]] = (mastered, m_sr, engine_tag, b["_full_style"])
                beat_raw_map[b["beat_id"]] = (raw_clip, sr, engine_tag, b["_full_style"])
            completed_labels.append(label)
        else:
            if not args.allow_kokoro_fallback:
                reset_info = get_next_quota_reset()
                remaining_labels = [b_lbl for b_lbl, _ in batches[idx - 1 :]]
                details = {
                    "episode_id": episode_id,
                    "title": script["title"],
                    "completed_batches": len(completed_labels),
                    "total_batches": len(batches),
                    "remaining_labels": remaining_labels,
                    "exhausted_models": sorted(exhausted_models),
                    **reset_info,
                }
                save_state("audio", "paused_quota", details, channel=ch)
                send_management_report(
                    event="quota_paused",
                    title=f"日次利用枠到達のため一時停止 ({len(completed_labels)}/{len(batches)}完了)",
                    message=(
                        f"Episode `{episode_id}` の音声生成中にGemini TTSの日次枠を使い切ったため安全停止しました。"
                        f"完了済みバッチはキャッシュ保存済みです。"
                        f"次回再開予定: {reset_info['resume_after_jst']}（残り: {', '.join(remaining_labels)}）"
                    ),
                    data=details,
                    channel=ch,
                )
                sys.exit(EXIT_QUOTA_PAUSED)

            print(f"  [Fallback] {label} はローカルKokoroで補完します...", flush=True)
            for b in batch_beats:
                raw_clip, sr, eng = kokoro_fb.create(b["line"])
                mastered, m_sr = master_voice_clip(raw_clip, sr, ffmpeg_bin, tempo_speed=TEMPO_SPEED)
                beat_audio_map[b["beat_id"]] = (mastered, m_sr, eng, b["_full_style"])
                beat_raw_map[b["beat_id"]] = (raw_clip, sr, eng, b["_full_style"])
                stats["kokoro_beats"] += 1

    # 旧WAVを掃除して、各ビートの 1.14x マスタークリップを保存
    for old_wav in AUDIO_DIR.glob("beat_*.wav"):
        old_wav.unlink()

    sample_rate = TARGET_SR
    for beat in active_beats:
        bid = beat["beat_id"]
        samples, sr, _, _ = beat_audio_map[bid]
        sample_rate = sr
        clip_name = f"beat_{bid:02d}_narrator.wav"
        sf.write(AUDIO_DIR / clip_name, samples, sample_rate, subtype="PCM_16")
        sp_ms = round(len(samples) / sample_rate * 1000)
        wps = len(strip_vocal_tags(beat["line"]).split()) / max(0.1, sp_ms / 1000.0)
        tier_lbl = beat.get("tier", "shared")
        print(
            f"  Beat {bid:02d} [{tier_lbl:14s} | {beat['visual_mode']:19s}] -> {sp_ms:4d}ms ({wps:.1f} wps)",
            flush=True,
        )

    print(f"[2/3] Assembling timeline ({render_target} mode) at {TEMPO_SPEED}x speed...", flush=True)
    yt_beats = [b for b in active_beats if b.get("tier", "shared") == "shared"]
    if len(yt_beats) < 3:
        yt_beats = list(active_beats)

    tl_youtube, wav_youtube, sr_yt = assemble_variant_timeline(
        script=script,
        selected_beats=yt_beats,
        beat_audio_map=beat_audio_map,
        variant_name="youtube",
        min_target_ms=0,
    )
    sf.write(AUDIO_DIR / "preview_youtube.wav", wav_youtube, sr_yt, subtype="PCM_16")
    (OUTPUT_DIR / "timeline_youtube.json").write_text(
        json.dumps(tl_youtube, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    yt_sec = tl_youtube["total_duration_ms"] / 1000.0
    yt_words = sum(len(b["display_line"].split()) for b in tl_youtube["beats"])
    yt_wpm = yt_words / max(0.1, yt_sec / 60.0)

    tt_sec = None
    used_reserve = 0
    if render_target == "all":
        tt_beats, used_reserve = select_tiktok_beats(active_beats, beat_audio_map, MIN_TIKTOK_DURATION_MS)
        if used_reserve > 0:
            print(
                f"  [TikTok Reserve] テンポを落とさず1分超を確実にするため予備ボーナスカット({used_reserve}個)を自動編入しました。",
                flush=True,
            )
        tl_tiktok, wav_tiktok, sr_tt = assemble_variant_timeline(
            script=script,
            selected_beats=tt_beats,
            beat_audio_map=beat_audio_map,
            variant_name="tiktok",
            min_target_ms=MIN_TIKTOK_DURATION_MS,
        )
        sf.write(AUDIO_DIR / "preview_tiktok.wav", wav_tiktok, sr_tt, subtype="PCM_16")
        sf.write(AUDIO_DIR / "preview_full.wav", wav_tiktok, sr_tt, subtype="PCM_16")
        (OUTPUT_DIR / "timeline_tiktok.json").write_text(
            json.dumps(tl_tiktok, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        (OUTPUT_DIR / "timeline.json").write_text(
            json.dumps(tl_tiktok, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        tt_sec = tl_tiktok["total_duration_ms"] / 1000.0
    else:
        # YouTube専用モード時はデフォルト timeline.json / preview_full.wav に YouTube マスターを同期
        sf.write(AUDIO_DIR / "preview_full.wav", wav_youtube, sr_yt, subtype="PCM_16")
        (OUTPUT_DIR / "timeline.json").write_text(
            json.dumps(tl_youtube, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        # 旧TikTok用ファイルが残っていれば混同防止のため除去
        for stale in (OUTPUT_DIR / "timeline_tiktok.json", AUDIO_DIR / "preview_tiktok.wav"):
            if stale.exists():
                stale.unlink()

    save_state(
        "audio",
        "completed",
        {
            "episode_id": episode_id,
            "title": script["title"],
            "target": render_target,
            "voice": NARRATOR_VOICE,
            "tempo": TEMPO_SPEED,
            "youtube_duration_sec": round(yt_sec, 2),
            "tiktok_duration_sec": round(tt_sec, 2) if tt_sec is not None else None,
            "used_tiktok_reserve": used_reserve,
            "stats": stats,
        },
        channel=ch,
    )

    print(
        f"[3/3] Done! [{ch.display_name}] ({TEMPO_SPEED}x Voice={NARRATOR_VOICE})\n"
        f"      -> YouTube Cut : {yt_sec:.2f}s ({tl_youtube['total_frames']} frames, {len(yt_beats)} beats, {yt_wpm:.1f} WPM)\n"
        + (f"      -> TikTok Cut  : {tt_sec:.2f}s (reserve=+{used_reserve})\n" if tt_sec is not None else "      -> TikTok Cut  : skipped (youtube-only mode)\n")
        + f"      -> Stats       : {stats}",
        flush=True,
    )


if __name__ == "__main__":
    main()
