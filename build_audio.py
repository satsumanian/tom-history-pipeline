import argparse
import base64
import hashlib
import io
import json
import os
import re
import sys
import time
from pathlib import Path

import numpy as np
import requests
import soundfile as sf
from dotenv import load_dotenv

from notifier import EXIT_QUOTA_PAUSED, get_next_quota_reset, save_state, send_management_report

load_dotenv()

ROOT = Path(__file__).parent
MODELS_DIR = ROOT / "models"
OUTPUT_DIR = ROOT / "output"
AUDIO_DIR = OUTPUT_DIR / "audio"
CACHE_DIR = OUTPUT_DIR / "audio_cache_v2"

MODELS_DIR.mkdir(exist_ok=True)
AUDIO_DIR.mkdir(parents=True, exist_ok=True)
CACHE_DIR.mkdir(parents=True, exist_ok=True)

API_KEY = os.environ.get("GEMINI_API_KEY")
PRIMARY_TTS_MODEL = os.environ.get("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts").strip()
TTS_DELAY_SEC = float(os.environ.get("GEMINI_TTS_DELAY_SEC", "21.0"))
MAX_BEATS_PER_BATCH = 8
FPS = 30

TTS_MODEL_CHAIN = [PRIMARY_TTS_MODEL]
for fallback_m in ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"):
    if fallback_m not in TTS_MODEL_CHAIN:
        TTS_MODEL_CHAIN.append(fallback_m)

GEMINI_TOM_VOICE = "Puck"
GEMINI_TOM_BASE_STYLE = "energetic young American college guy, fast natural conversational delivery"

GEMINI_NPC_POOLS = {
    "gruff_male": ["Algenib", "Charon", "Fenrir"],
    "posh_male": ["Orus", "Rasalgethi", "Sadaltager"],
    "energetic_male": ["Fenrir", "Enceladus", "Iapetus"],
    "elder_male": ["Alnilam", "Schedar", "Umbriel"],
    "strict_female": ["Kore", "Gacrux", "Despina"],
    "warm_female": ["Aoede", "Zephyr", "Leda"],
}

KOKORO_TOM = {"voice": "am_puck", "lang": "en-us", "speed": 1.18}
KOKORO_POOLS = {
    "gruff_male": [{"voice": "am_onyx", "lang": "en-us", "speed": 1.08}, {"voice": "am_adam", "lang": "en-us", "speed": 1.06}],
    "posh_male": [{"voice": "bm_george", "lang": "en-gb", "speed": 1.10}, {"voice": "bm_fable", "lang": "en-gb", "speed": 1.12}],
    "energetic_male": [{"voice": "am_fenrir", "lang": "en-us", "speed": 1.14}, {"voice": "am_michael", "lang": "en-us", "speed": 1.14}],
    "elder_male": [{"voice": "bm_lewis", "lang": "en-gb", "speed": 1.04}, {"voice": "bm_george", "lang": "en-gb", "speed": 1.02}],
    "strict_female": [{"voice": "bf_emma", "lang": "en-gb", "speed": 1.12}, {"voice": "af_sarah", "lang": "en-us", "speed": 1.12}],
    "warm_female": [{"voice": "af_bella", "lang": "en-us", "speed": 1.14}, {"voice": "af_heart", "lang": "en-us", "speed": 1.12}],
}


def strip_vocal_tags(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", text)).strip()


def assign_gemini_voices(npc_cast: list[dict]) -> dict[str, dict]:
    used = {GEMINI_TOM_VOICE}
    all_voices = [v for pool in GEMINI_NPC_POOLS.values() for v in pool]
    assigned: dict[str, dict] = {}
    for npc in npc_cast:
        nid = npc["npc_id"]
        arch = npc.get("voice_archetype", "gruff_male")
        pool = GEMINI_NPC_POOLS.get(arch, GEMINI_NPC_POOLS["gruff_male"])
        voice = next((v for v in pool if v not in used), None)
        if not voice:
            voice = next((v for v in all_voices if v not in used), pool[0])
        used.add(voice)
        assigned[nid] = {
            "voice": voice,
            "accent_hint": npc.get("accent_hint", ""),
            "voice_archetype": arch,
        }
    return assigned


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


def normalize_audio(samples: np.ndarray, target_peak: float = 0.85) -> np.ndarray:
    peak = float(np.max(np.abs(samples))) if len(samples) > 0 else 0.0
    if peak > 0:
        samples = samples * (target_peak / peak)
    return samples.astype(np.float32)


def trim_silence(samples: np.ndarray, sample_rate: int, threshold: float = 0.015) -> np.ndarray:
    if len(samples) == 0:
        return samples
    non_silent = np.where(np.abs(samples) > threshold)[0]
    if len(non_silent) == 0:
        return samples
    pad = int(sample_rate * 0.03)
    start = max(0, int(non_silent[0]) - pad)
    end = min(len(samples), int(non_silent[-1]) + pad)
    return samples[start:end]


def call_gemini_tts_rest(model_name: str, voice: str, batch_beats: list[dict], single_block: bool = False) -> tuple[np.ndarray, int]:
    if single_block or len(batch_beats) == 1:
        joined_text = "\n\n".join(b["line"].strip() for b in batch_beats)
        base_style = batch_beats[0]["_full_style"]
        if len(batch_beats) > 1:
            base_style = f"{base_style}, pause clearly for 1 second between each separate paragraph"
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
            st = f"{b['_full_style']}, pause clearly for 1 second after finishing this line"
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
    n = len(batch_beats)
    trimmed = trim_silence(samples, sr)
    if n == 1 or len(trimmed) < int(sr * 0.4):
        return [normalize_audio(trimmed)] * n

    win = max(1, int(sr * 0.02))
    hop = max(1, int(sr * 0.01))
    sq = trimmed.astype(np.float64) ** 2
    rms = np.sqrt(np.maximum(np.convolve(sq, np.ones(win) / win, mode="same")[::hop], 0.0))
    peak_rms = float(np.max(rms)) if len(rms) > 0 else 0.0
    thresh = max(0.012, 0.055 * peak_rms)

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
                    mid_frame = (i + j) // 2
                    cands.append((mid_frame * hop, (j - i) * 10.0))
                i = j
            else:
                i += 1
        return cands

    k = n - 1
    candidates = extract_candidates(min_gap_frames=10)
    if len(candidates) < k:
        candidates = extract_candidates(min_gap_frames=4)

    if len(candidates) < k:
        existing_pos = {c[0] for c in candidates}
        grid = max(k * 3, 12)
        seg = len(rms) // (grid + 1)
        for g in range(1, grid + 1):
            lo = max(1, g * seg - seg // 2)
            hi = min(len(rms) - 1, g * seg + seg // 2)
            if hi > lo:
                idx = lo + int(np.argmin(rms[lo:hi]))
                pos = idx * hop
                if pos not in existing_pos:
                    candidates.append((pos, 20.0))
                    existing_pos.add(pos)
        candidates.sort(key=lambda x: x[0])

    weights = [max(4, len(re.sub(r"[^A-Za-z0-9]", "", strip_vocal_tags(b["line"])))) + 5 for b in batch_beats]
    total_w = float(sum(weights))
    cum_w = 0.0
    targets = []
    for w in weights[:-1]:
        cum_w += w
        targets.append((cum_w / total_w) * len(trimmed))

    m = len(candidates)
    min_seg = int(sr * 0.35)
    inf = 1e18
    dp = np.full((k, m), inf, dtype=np.float64)
    parent = np.full((k, m), -1, dtype=np.int32)

    def cut_cost(ci: int, target_pos: float) -> float:
        pos, dur_ms = candidates[ci]
        pos_err = abs(pos - target_pos) / max(len(trimmed), 1)
        silence_bonus = 0.22 * min(dur_ms, 1200.0) / 1200.0
        return pos_err - silence_bonus

    for j in range(m):
        pos = candidates[j][0]
        pen = 0.0 if pos >= min_seg else 0.5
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
                pen = 0.0 if gap >= min_seg else 0.5
                val = dp[step - 1, p] + base_c + pen
                if val < best_val:
                    best_val = val
                    best_p = p
            dp[step, j] = best_val
            parent[step, j] = best_p

    best_last = -1
    best_total = inf
    for j in range(k - 1, m):
        tail_pen = 0.0 if (len(trimmed) - candidates[j][0]) >= min_seg else 0.5
        if dp[k - 1, j] + tail_pen < best_total:
            best_total = dp[k - 1, j] + tail_pen
            best_last = j

    cut_indices = []
    cur = best_last
    for step in range(k - 1, -1, -1):
        cut_indices.append(candidates[cur][0])
        cur = int(parent[step, cur])
    cut_indices.reverse()

    bounds = [0] + cut_indices + [len(trimmed)]
    clips = []
    for a, b_idx in zip(bounds[:-1], bounds[1:]):
        chunk = trim_silence(trimmed[a:b_idx], sr)
        if len(chunk) == 0:
            chunk = np.zeros(int(sr * 0.2), dtype=np.float32)
        clips.append(normalize_audio(chunk))
    return clips


class KokoroFallback:
    def __init__(self):
        self._kokoro = None

    def create(self, text: str, speaker: str, archetype: str) -> tuple[np.ndarray, int, str]:
        if self._kokoro is None:
            print("  [Kokoro] ローカル音声モデルを読み込み中...", flush=True)
            from kokoro_onnx import Kokoro
            m_path = MODELS_DIR / "kokoro-v1.0.onnx"
            v_path = MODELS_DIR / "voices-v1.0.bin"
            if not m_path.exists() or not v_path.exists():
                raise RuntimeError("Kokoroモデルが見つかりません。")
            self._kokoro = Kokoro(str(m_path), str(v_path))

        clean_text = strip_vocal_tags(text)
        cfg = KOKORO_TOM if speaker == "tom" else KOKORO_POOLS.get(archetype, KOKORO_POOLS["gruff_male"])[0]
        samples, sr = self._kokoro.create(clean_text, voice=cfg["voice"], speed=cfg["speed"], lang=cfg["lang"])
        return normalize_audio(trim_silence(samples.astype(np.float32), int(sr))), int(sr), f"kokoro:{cfg['voice']}"


def estimate_word_timings(display_line: str, start_ms: int, duration_ms: int) -> list[dict]:
    words = display_line.split()
    if not words:
        return []
    weights = []
    for w in words:
        clean_len = max(1, len(re.sub(r"[^A-Za-z0-9]", "", w)))
        punct_bonus = 1.6 if re.search(r"[.!?,—:;]$", w) else 0.0
        weights.append(clean_len + punct_bonus)
    total_weight = sum(weights)
    timings = []
    cursor = float(start_ms)
    for w, wt in zip(words, weights):
        w_dur = duration_ms * (wt / total_weight)
        timings.append({"word": w, "start_ms": round(cursor), "end_ms": round(cursor + w_dur)})
        cursor += w_dur
    return timings


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--allow-kokoro-fallback",
        action="store_true",
        help="日次枠上限に達しても一時停止せずローカルKokoroで強制続行する場合のみ指定",
    )
    args = parser.parse_args()

    script_path = OUTPUT_DIR / "script.json"
    if not script_path.exists():
        raise FileNotFoundError("output/script.json が見つかりません。先に debate_engine.py を実行してください。")
    if not API_KEY:
        raise RuntimeError("GEMINI_API_KEY が .env に設定されていません。")

    script = json.loads(script_path.read_text(encoding="utf-8"))
    episode_id = script["episode_id"]
    kokoro_fb = KokoroFallback()

    npc_cast = script.get("npc_cast", [])
    npc_voices = assign_gemini_voices(npc_cast)

    grouped: dict[str, list[dict]] = {}
    for beat in script["beats"]:
        b = dict(beat)
        speaker = b["speaker"]
        nid = b.get("npc_id", "none")
        beat_style = b.get("voice_style", "expressive, fast-paced").strip()

        if speaker == "npc":
            info = npc_voices.get(nid, {"voice": "Charon", "accent_hint": "", "voice_archetype": "gruff_male"})
            key = f"npc:{nid}"
            b["_voice"] = info["voice"]
            b["_arch"] = info["voice_archetype"]
            b["_full_style"] = f"{beat_style}, {info['accent_hint']}".strip(", ")
        else:
            key = "tom"
            b["_voice"] = GEMINI_TOM_VOICE
            b["_arch"] = "energetic_male"
            b["_full_style"] = f"{beat_style}, {GEMINI_TOM_BASE_STYLE}"

        grouped.setdefault(key, []).append(b)

    batches: list[tuple[str, str, list[dict]]] = []
    for key, blist in grouped.items():
        for i in range(0, len(blist), MAX_BEATS_PER_BATCH):
            chunk = blist[i : i + MAX_BEATS_PER_BATCH]
            part_label = f"{key}#{(i // MAX_BEATS_PER_BATCH) + 1}" if len(blist) > MAX_BEATS_PER_BATCH else key
            batches.append((part_label, chunk[0]["_voice"], chunk))

    print(f"[1/3] Batch TTS Plan: {len(script['beats'])} beats -> {len(batches)} batches", flush=True)
    print(f"      Model chain: {' -> '.join(TTS_MODEL_CHAIN)}", flush=True)

    save_state("audio", "running", {"episode_id": episode_id, "total_batches": len(batches)})

    exhausted_models: set[str] = set()
    beat_audio_map: dict[int, tuple[np.ndarray, int, str, str]] = {}
    stats = {"gemini_batches": 0, "cache_batches": 0, "kokoro_beats": 0}
    last_api_call_time = 0.0
    completed_labels: list[str] = []

    for idx, (label, voice_name, batch_beats) in enumerate(batches, 1):
        sig_payload = json.dumps(
            [{"line": b["line"], "style": b["_full_style"], "voice": voice_name} for b in batch_beats],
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
            engine_tag = f"{voice_name}(cache)"
            stats["cache_batches"] += 1
            print(f"  [Batch {idx}/{len(batches)}] {label:16s} ({len(batch_beats)} lines) -> CACHE HIT", flush=True)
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
                        f"  [Batch {idx}/{len(batches)}] {label:16s} ({len(batch_beats)} lines) -> {model_name} 送信中...",
                        flush=True,
                    )
                    try:
                        last_api_call_time = time.time()
                        batch_samples, sr = call_gemini_tts_rest(model_name, voice_name, batch_beats)
                        sf.write(cache_file, batch_samples, sr, subtype="PCM_16")
                        engine_tag = f"{voice_name}({model_name.replace('gemini-3.8-', '')})"
                        stats["gemini_batches"] += 1
                        print(f"      -> OK! ({len(batch_samples) / sr:.1f}s audio received)", flush=True)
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
            for b, clip in zip(batch_beats, clips):
                beat_audio_map[b["beat_id"]] = (clip, sr, engine_tag, b["_full_style"])
            completed_labels.append(label)
        else:
            # 全モデルの上限到達時はKokoroを混ぜず、途中経過を保存してクリーン一時停止
            if not args.allow_kokoro_fallback:
                reset_info = get_next_quota_reset()
                remaining_labels = [b_lbl for b_lbl, _, _ in batches[idx - 1 :]]
                details = {
                    "episode_id": episode_id,
                    "title": script["title"],
                    "completed_batches": len(completed_labels),
                    "total_batches": len(batches),
                    "remaining_labels": remaining_labels,
                    "exhausted_models": sorted(exhausted_models),
                    **reset_info,
                }
                save_state("audio", "paused_quota", details)
                send_management_report(
                    event="quota_paused",
                    title=f"日次利用枠到達のため一時停止 ({len(completed_labels)}/{len(batches)}完了)",
                    message=(
                        f"Episode `{episode_id}` の音声生成中にGemini TTSの日次枠を使い切ったため安全停止しました。"
                        f"完了済みバッチはキャッシュ保存済みです。"
                        f"次回再開予定: {reset_info['resume_after_jst']}（残り: {', '.join(remaining_labels)}）"
                    ),
                    data=details,
                )
                sys.exit(EXIT_QUOTA_PAUSED)

            print(f"  [Fallback] {label} はローカルKokoroで補完します...", flush=True)
            for b in batch_beats:
                clip, sr, eng = kokoro_fb.create(b["line"], b["speaker"], b["_arch"])
                beat_audio_map[b["beat_id"]] = (clip, sr, eng, b["_full_style"])
                stats["kokoro_beats"] += 1

    # 全バッチ完了後にのみ最終WAVと timeline.json を出力
    for old_wav in AUDIO_DIR.glob("beat_*.wav"):
        old_wav.unlink()

    print("[2/3] Assembling beat clips into timeline.json & preview_full.wav...", flush=True)
    timeline_beats = []
    full_audio_chunks = []
    sample_rate = 24000
    current_ms = 300
    full_audio_chunks.append(np.zeros(int(sample_rate * (current_ms / 1000.0)), dtype=np.float32))

    for beat in script["beats"]:
        bid = beat["beat_id"]
        speaker = beat["speaker"]
        nid = beat.get("npc_id", "none")
        label = f"npc_{nid}" if speaker == "npc" else "tom"

        samples, sr, used_engine, full_style = beat_audio_map[bid]
        sample_rate = sr

        safe_label = re.sub(r"[^A-Za-z0-9_]", "_", label)
        clip_name = f"beat_{bid:02d}_{safe_label}.wav"
        sf.write(AUDIO_DIR / clip_name, samples, sample_rate, subtype="PCM_16")

        speech_ms = round(len(samples) / sample_rate * 1000)
        max_pause = 750 if beat.get("history_note", "").strip() else 300
        pause_ms = min(max_pause, int(beat.get("pause_after_ms", 200)))

        start_ms = current_ms
        end_ms = start_ms + speech_ms
        next_start_ms = end_ms + pause_ms

        display_line = strip_vocal_tags(beat["line"])
        beat_entry = dict(beat)
        beat_entry.update({
            "display_line": display_line,
            "audio_file": f"audio/{clip_name}",
            "voice_used": used_engine,
            "applied_style": full_style,
            "start_ms": start_ms,
            "end_ms": end_ms,
            "speech_duration_ms": speech_ms,
            "slot_duration_ms": speech_ms + pause_ms,
            "start_frame": round(start_ms / 1000 * FPS),
            "end_frame": round(end_ms / 1000 * FPS),
            "slot_end_frame": round(next_start_ms / 1000 * FPS),
            "word_timings": estimate_word_timings(display_line, start_ms, speech_ms),
        })
        timeline_beats.append(beat_entry)

        full_audio_chunks.append(samples)
        full_audio_chunks.append(np.zeros(int(sample_rate * (pause_ms / 1000.0)), dtype=np.float32))
        current_ms = next_start_ms
        print(f"  Beat {bid:02d} [{label:14s} / {used_engine:22s}] -> {speech_ms:4d}ms", flush=True)

    outro_pad_ms = 700
    full_audio_chunks.append(np.zeros(int(sample_rate * (outro_pad_ms / 1000.0)), dtype=np.float32))
    total_ms = current_ms + outro_pad_ms

    full_wav_path = AUDIO_DIR / "preview_full.wav"
    sf.write(full_wav_path, np.concatenate(full_audio_chunks), sample_rate, subtype="PCM_16")

    timeline = {
        "episode_id": episode_id,
        "title": script["title"],
        "era_label": script["era_label"],
        "biome": script["biome"],
        "time_of_day": script["time_of_day"],
        "weather": script["weather"],
        "entry_transition": script.get("entry_transition", ""),
        "next_episode_teaser_line": script.get("next_episode_teaser_line", ""),
        "x_post_caption": script["x_post_caption"],
        "npc_cast": npc_cast,
        "fps": FPS,
        "sample_rate": sample_rate,
        "total_duration_ms": total_ms,
        "total_frames": round(total_ms / 1000 * FPS),
        "beats": timeline_beats,
    }
    (OUTPUT_DIR / "timeline.json").write_text(json.dumps(timeline, indent=2, ensure_ascii=False), encoding="utf-8")

    save_state(
        "audio",
        "completed",
        {
            "episode_id": episode_id,
            "title": script["title"],
            "total_duration_sec": round(total_ms / 1000.0, 1),
            "stats": stats,
        },
    )

    print(f"[3/3] Done! Total length: {total_ms / 1000:.1f}s ({timeline['total_frames']} frames)", flush=True)
    print(f"      Stats        : {stats}", flush=True)
    print(f"      Preview audio: {full_wav_path}", flush=True)


if __name__ == "__main__":
    main()