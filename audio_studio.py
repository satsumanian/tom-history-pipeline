"""スタジオ品質のステレオBGM（全11種・チャンネル別完全分離）およびFoley・シネマティック効果音（13種）を
物理モデリング・多層フィルタ・コンボリューションリバーブで事前生成してキャッシュする音響エンジン。

すべての出力は 44100 Hz / ステレオ / float32 形式で生成され、
最終工程（render_video.py）でナレーションとのサイドチェイン・ダッキング合成およびラウドネス正規化を行う。
"""

from pathlib import Path
import numpy as np
import soundfile as sf
from scipy import signal

ROOT = Path(__file__).parent
ASSETS_AUDIO_DIR = ROOT / "assets" / "audio"
BGM_DIR = ASSETS_AUDIO_DIR / "bgm"
SFX_DIR = ASSETS_AUDIO_DIR / "sfx"

SR = 44100


def _butter_lowpass(audio: np.ndarray, cutoff_hz: float, order: int = 3) -> np.ndarray:
    nyq = SR * 0.5
    wn = min(0.98, max(0.005, cutoff_hz / nyq))
    b, a = signal.butter(order, wn, btype="low")
    return signal.lfilter(b, a, audio, axis=0)


def _butter_bandpass(audio: np.ndarray, low_hz: float, high_hz: float, order: int = 2) -> np.ndarray:
    nyq = SR * 0.5
    lo = min(0.95, max(0.002, low_hz / nyq))
    hi = min(0.98, max(lo + 0.01, high_hz / nyq))
    b, a = signal.butter(order, [lo, hi], btype="band")
    return signal.lfilter(b, a, audio, axis=0)


def _make_room_ir(duration_sec: float = 1.4, decay: float = 4.2, seed: int = 101) -> np.ndarray:
    """自然なステレオルーム・インパルス応答（IR）を生成する"""
    rng = np.random.default_rng(seed)
    n = int(SR * duration_sec)
    t = np.linspace(0.0, duration_sec, n, dtype=np.float64)
    env = np.exp(-decay * t)
    ir_l = rng.normal(0.0, 1.0, n) * env
    ir_r = rng.normal(0.0, 1.0, n) * env
    # 初期反射音（20ms, 38ms, 55ms）を加え、高域を自然に減衰させる
    for delay_ms, amp in ((18, 0.55), (34, 0.40), (52, 0.28)):
        idx = int(SR * delay_ms / 1000.0)
        if idx < n:
            ir_l[idx] += amp
            ir_r[min(n - 1, idx + 45)] += amp * 0.9
    ir = np.stack([ir_l, ir_r], axis=1)
    ir = _butter_lowpass(ir, 4200.0, order=2)
    norm = np.sqrt(np.sum(ir[:, 0] ** 2)) + 1e-9
    return (ir / norm).astype(np.float64)


ROOM_IR = _make_room_ir(duration_sec=1.35, decay=4.0)


def _apply_reverb(stereo: np.ndarray, wet: float = 0.28) -> np.ndarray:
    """ステレオ音声にルームリバーブを付加する（末尾の余韻長も維持）"""
    if stereo.ndim == 1:
        stereo = np.stack([stereo, stereo], axis=1)
    n = len(stereo)
    ir_len = len(ROOM_IR)
    wet_l = signal.fftconvolve(stereo[:, 0], ROOM_IR[:, 0], mode="full")[: n + ir_len - 1]
    wet_r = signal.fftconvolve(stereo[:, 1], ROOM_IR[:, 1], mode="full")[: n + ir_len - 1]
    dry_pad = np.zeros((n + ir_len - 1, 2), dtype=np.float64)
    dry_pad[:n] = stereo
    return dry_pad * (1.0 - wet) + np.stack([wet_l, wet_r], axis=1) * wet


def _pan_stereo(mono: np.ndarray, pan: float = 0.0) -> np.ndarray:
    """パン位置 (-1.0 左 〜 +1.0 右) に定位させたステレオ配列を返す"""
    angle = (np.clip(pan, -1.0, 1.0) + 1.0) * (np.pi / 4.0)
    return np.stack([mono * np.cos(angle), mono * np.sin(angle)], axis=1)


def _felt_piano_note(freq: float, dur_sec: float, amp: float = 0.45) -> np.ndarray:
    """ドキュメンタリー向けの柔らかいフェルトピアノ／マリンバ系減衰音"""
    n = int(SR * dur_sec)
    t = np.linspace(0.0, dur_sec, n, dtype=np.float64)
    # 柔らかなアタック（3msフェードイン）＋倍音減衰
    attack = np.minimum(1.0, t / 0.004)
    body = (
        1.00 * np.sin(2 * np.pi * freq * t) * np.exp(-3.2 * t)
        + 0.34 * np.sin(2 * np.pi * (freq * 2.0) * t) * np.exp(-6.5 * t)
        + 0.10 * np.sin(2 * np.pi * (freq * 3.0) * t) * np.exp(-11.0 * t)
    )
    # わずかなハンマー木質音（20ms）
    rng = np.random.default_rng(int(freq * 10))
    hammer = _butter_bandpass(rng.normal(0.0, 1.0, n), 450.0, 1400.0) * np.exp(-90.0 * t) * 0.12
    note = (body + hammer) * attack * amp
    return _butter_lowpass(note, 3400.0, order=2)


def _muted_pulse_bass(freq: float, dur_sec: float, amp: float = 0.5) -> np.ndarray:
    """タイトで奥行きのあるウォームサブベース"""
    n = int(SR * dur_sec)
    t = np.linspace(0.0, dur_sec, n, dtype=np.float64)
    attack = np.minimum(1.0, t / 0.012)
    release = np.exp(-4.8 * t)
    raw = np.tanh(1.35 * (np.sin(2 * np.pi * freq * t) + 0.35 * np.sin(2 * np.pi * (freq * 2.0) * t)))
    return _butter_lowpass(raw * attack * release * amp, 320.0, order=2)


def _soft_kick(dur_sec: float = 0.18, amp: float = 0.42) -> np.ndarray:
    """耳障りでないシネマティックな低域ミュートキック"""
    n = int(SR * dur_sec)
    t = np.linspace(0.0, dur_sec, n, dtype=np.float64)
    freq = 44.0 + 78.0 * np.exp(-38.0 * t)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    body = np.sin(phase) * np.exp(-16.0 * t)
    return _butter_lowpass(body * amp, 220.0, order=2)


def _soft_tick(amp: float = 0.10, seed: int = 1) -> np.ndarray:
    """極小のリズム・タイムキーピング用パーカッションティック"""
    n = int(SR * 0.045)
    t = np.linspace(0.0, 0.045, n, dtype=np.float64)
    rng = np.random.default_rng(seed)
    noise = _butter_bandpass(rng.normal(0.0, 1.0, n), 2400.0, 5600.0)
    return noise * np.exp(-115.0 * t) * amp


def _midi_to_hz(midi: int) -> float:
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def _synth_pluck_note(freq: float, dur_sec: float, amp: float = 0.40) -> np.ndarray:
    """Ch.2(ビジネス・法務)向けのシャープなニュースルーム系プラックシンセ"""
    n = int(SR * dur_sec)
    t = np.linspace(0.0, dur_sec, n, dtype=np.float64)
    attack = np.minimum(1.0, t / 0.0025)
    saw_approx = (
        1.00 * np.sin(2 * np.pi * freq * t)
        + 0.45 * np.sin(2 * np.pi * (freq * 2.0) * t) * np.exp(-5.0 * t)
        + 0.25 * np.sin(2 * np.pi * (freq * 3.0) * t) * np.exp(-9.5 * t)
        + 0.14 * np.sin(2 * np.pi * (freq * 4.0) * t) * np.exp(-14.0 * t)
    )
    env = attack * np.exp(-5.8 * t)
    return _butter_lowpass(saw_approx * env * amp, 3800.0, order=2)


def _telemetry_bell_note(freq: float, dur_sec: float, amp: float = 0.34) -> np.ndarray:
    """Ch.3(科学・設計事故)向けの澄んだレーダー／管制テレメトリ系ガラスシンセ"""
    n = int(SR * dur_sec)
    t = np.linspace(0.0, dur_sec, n, dtype=np.float64)
    attack = np.minimum(1.0, t / 0.003)
    body = (
        1.00 * np.sin(2 * np.pi * freq * t) * np.exp(-4.0 * t)
        + 0.28 * np.sin(2 * np.pi * (freq * 2.756) * t) * np.exp(-11.0 * t)
        + 0.14 * np.sin(2 * np.pi * (freq * 4.0) * t) * np.exp(-15.0 * t)
    )
    return _butter_lowpass(body * attack * amp, 5200.0, order=2)


def _rim_clock_click(amp: float = 0.14, seed: int = 11) -> np.ndarray:
    """法廷・時計の秒針を思わせるタイトな木質リムクリック"""
    n = int(SR * 0.032)
    t = np.linspace(0.0, 0.032, n, dtype=np.float64)
    rng = np.random.default_rng(seed)
    click = _butter_bandpass(rng.normal(0.0, 1.0, n), 1400.0, 3200.0) * np.exp(-190.0 * t)
    ping = np.sin(2 * np.pi * 1680.0 * t) * np.exp(-160.0 * t) * 0.45
    return (click + ping) * amp


def _generate_bgm_track(mood: str) -> np.ndarray:
    """指定ムードの16秒（シームレスループ対応）ステレオBGMを生成する"""
    bpm_map = {
        # Ch.1: GeoMystery
        "mystery_pulse": 116.0,
        "tense_geopolitics": 108.0,
        "cinematic_discovery": 100.0,
        "quirky_investigative": 124.0,
        "arctic_ambient": 92.0,
        # Ch.2: Vault & Loophole
        "boardroom_tension": 112.0,
        "corporate_pulse": 122.0,
        "courtroom_dossier": 98.0,
        # Ch.3: Edge of Failure
        "telemetry_pulse": 126.0,
        "structural_warning": 118.0,
        "deep_frontier": 94.0,
    }
    bpm = bpm_map.get(mood, 114.0)
    beat_sec = 60.0 / bpm
    bar_sec = beat_sec * 4.0
    loop_bars = 8
    loop_sec = bar_sec * loop_bars
    loop_samples = int(round(loop_sec * SR))

    # シームレスループ化するため2周分ミックスし、残響が自然に馴染んだ後半1周を切り出す
    total_samples = loop_samples * 2
    mix = np.zeros((total_samples, 2), dtype=np.float64)

    # ムード別コード進行（MIDIノート番号 — チャンネルごとに調性と響きを完全分離）
    progressions = {
        # Ch.1
        "mystery_pulse": [
            (38, [50, 57, 60, 65]),  # Dm7
            (34, [46, 53, 57, 62]),  # Bbmaj7
            (31, [43, 50, 55, 58]),  # Gm7
            (33, [45, 52, 55, 61]),  # A7
        ],
        "tense_geopolitics": [
            (36, [48, 55, 58, 63]),  # Cm7
            (32, [44, 51, 55, 60]),  # Abmaj7
            (29, [41, 48, 53, 56]),  # Fm7
            (31, [43, 50, 55, 59]),  # G7
        ],
        "cinematic_discovery": [
            (33, [45, 52, 57, 64]),  # Asus2
            (29, [41, 48, 53, 60]),  # Fmaj7
            (36, [48, 55, 60, 64]),  # C
            (31, [43, 50, 55, 59]),  # G
        ],
        "quirky_investigative": [
            (40, [52, 59, 62, 67]),  # Em7
            (36, [48, 55, 59, 64]),  # Cmaj7
            (33, [45, 52, 55, 60]),  # Am7
            (35, [47, 54, 59, 63]),  # B7
        ],
        "arctic_ambient": [
            (37, [49, 56, 61, 68]),  # C#m9
            (33, [45, 52, 57, 64]),  # Asus2
            (35, [47, 54, 59, 66]),  # Bsus2
            (32, [44, 51, 56, 63]),  # G#m7
        ],
        # Ch.2: Vault & Loophole（緊張感ある経済・法務コード進行）
        "boardroom_tension": [
            (35, [47, 54, 57, 62]),  # Bm7
            (31, [43, 50, 54, 59]),  # Gmaj7
            (33, [45, 52, 55, 60]),  # Am7
            (30, [42, 49, 52, 58]),  # F#7
        ],
        "corporate_pulse": [
            (41, [53, 60, 63, 68]),  # Fm7
            (37, [49, 56, 60, 65]),  # Dbmaj7
            (39, [51, 58, 61, 67]),  # Eb7sus
            (36, [48, 55, 58, 64]),  # C7
        ],
        "courtroom_dossier": [
            (34, [46, 53, 56, 61]),  # Bbm7
            (30, [42, 49, 53, 58]),  # Gbmaj7
            (32, [44, 51, 54, 59]),  # Abm7
            (29, [41, 48, 51, 57]),  # F7
        ],
        # Ch.3: Edge of Failure（科学的・未来的・サバイバル調性）
        "telemetry_pulse": [
            (38, [50, 57, 62, 69]),  # Dsus2
            (36, [48, 55, 60, 67]),  # Csus2
            (34, [46, 53, 58, 65]),  # Bbsus2
            (33, [45, 52, 57, 64]),  # Asus4
        ],
        "structural_warning": [
            (31, [43, 50, 53, 58]),  # Gm7
            (30, [42, 49, 54, 57]),  # F#dim7 tension
            (29, [41, 48, 51, 56]),  # Fm7
            (34, [46, 53, 58, 61]),  # Bbm
        ],
        "deep_frontier": [
            (36, [48, 55, 62, 67]),  # Cadd9
            (32, [44, 51, 58, 63]),  # Abadd9
            (34, [46, 53, 60, 65]),  # Bbadd9
            (31, [43, 50, 57, 62]),  # Gsus2
        ],
    }
    prog = progressions.get(mood, progressions["mystery_pulse"])
    is_finance_mood = mood in ("boardroom_tension", "corporate_pulse", "courtroom_dossier")
    is_science_mood = mood in ("telemetry_pulse", "structural_warning", "deep_frontier")

    def add_at(pos_sample: int, clip: np.ndarray, pan: float = 0.0):
        st = _pan_stereo(clip, pan) if clip.ndim == 1 else clip
        end = min(total_samples, pos_sample + len(st))
        if pos_sample < total_samples and end > pos_sample:
            mix[pos_sample:end] += st[: end - pos_sample]

    kick = _soft_kick(amp=0.38 if mood not in ("arctic_ambient", "deep_frontier") else 0.24)

    for rep in range(2):
        rep_offset = rep * loop_samples
        for bar_idx in range(loop_bars):
            bass_midi, chord_midis = prog[bar_idx % len(prog)]
            bar_start = rep_offset + int(round(bar_idx * bar_sec * SR))

            # ウォームパッド（全音符で空間を満たす）
            pad_n = int(bar_sec * 1.12 * SR)
            t_pad = np.linspace(0.0, pad_n / SR, pad_n, dtype=np.float64)
            pad_env = np.minimum(1.0, t_pad / 0.35) * np.minimum(1.0, (pad_n / SR - t_pad) / 0.35)
            pad_wave = np.zeros(pad_n, dtype=np.float64)
            for cm in chord_midis[:3]:
                hz = _midi_to_hz(cm)
                pad_wave += np.sin(2 * np.pi * hz * t_pad) + 0.35 * np.sin(2 * np.pi * (hz * 1.003) * t_pad)
            pad_cutoff = 1180.0 if is_science_mood else (840.0 if is_finance_mood else 950.0)
            pad_wave = _butter_lowpass(pad_wave * pad_env * 0.075, pad_cutoff, order=2)
            add_at(bar_start, pad_wave, pan=-0.12 if bar_idx % 2 == 0 else 0.12)

            # 小節頭のサブベース＆シンコペーション
            bass_hz = _midi_to_hz(bass_midi)
            add_at(bar_start, _muted_pulse_bass(bass_hz, beat_sec * 1.8, amp=0.48 if is_finance_mood else 0.44), pan=0.0)
            if mood in ("mystery_pulse", "tense_geopolitics", "quirky_investigative", "boardroom_tension", "corporate_pulse", "structural_warning"):
                add_at(bar_start + int(round(beat_sec * 2.5 * SR)), _muted_pulse_bass(bass_hz, beat_sec * 1.1, amp=0.34), pan=0.0)

            # チャンネル別の楽器レイヤーで音響指紋を完全分離
            sub_steps = 8
            for step in range(sub_steps):
                step_pos = bar_start + int(round((step * 0.5 * beat_sec) * SR))
                note_midi = chord_midis[(step + bar_idx) % len(chord_midis)]
                if mood in ("arctic_ambient", "deep_frontier") and step % 2 == 1:
                    continue
                vel = 0.24 if step % 2 == 0 else 0.15
                pan_pos = -0.34 if step % 2 == 0 else 0.34

                if is_finance_mood:
                    add_at(step_pos, _synth_pluck_note(_midi_to_hz(note_midi), beat_sec * 0.72, amp=vel * 0.95), pan=pan_pos)
                elif is_science_mood:
                    add_at(step_pos, _telemetry_bell_note(_midi_to_hz(note_midi + 12), beat_sec * 0.85, amp=vel * 0.82), pan=pan_pos)
                else:
                    add_at(step_pos, _felt_piano_note(_midi_to_hz(note_midi), beat_sec * 0.9, amp=vel), pan=pan_pos)

                # リズム＆パーカッション（チャンネル別キャラクター）
                if step in (0, 4) and mood not in ("arctic_ambient", "deep_frontier"):
                    add_at(step_pos, kick, pan=0.0)
                if is_finance_mood and step in (2, 6):
                    add_at(step_pos, _rim_clock_click(amp=0.13, seed=step + bar_idx * 17), pan=0.26 if step == 2 else -0.26)
                elif is_science_mood and step % 2 == 1:
                    add_at(step_pos, _soft_tick(amp=0.095, seed=step + bar_idx * 23), pan=-0.28 if step % 4 == 1 else 0.28)
                elif step % 2 == 1 and mood in ("mystery_pulse", "tense_geopolitics", "quirky_investigative"):
                    add_at(step_pos, _soft_tick(amp=0.07, seed=step + bar_idx * 10), pan=0.22 if step % 4 == 1 else -0.22)

    # 空間リバーブを適用して2周目（残響が滑らかに接続している区間）を切り出す
    wet_mix = _apply_reverb(mix, wet=0.26)
    loop_audio = wet_mix[loop_samples : loop_samples * 2].copy()

    # 念のため境界10msだけ極短クロスフェード
    xf = int(SR * 0.015)
    fade = np.linspace(0.0, 1.0, xf, dtype=np.float64)[:, None]
    loop_audio[:xf] = loop_audio[:xf] * fade + loop_audio[-xf:] * (1.0 - fade)

    peak = float(np.max(np.abs(loop_audio))) + 1e-9
    loop_audio = loop_audio * (0.72 / peak)
    return loop_audio.astype(np.float32)


def _generate_sfx(sfx_name: str) -> np.ndarray:
    """スタジオ品質のステレオFoley/シネマティック効果音を生成する"""
    if sfx_name == "sub_boom":
        n = int(SR * 1.05)
        t = np.linspace(0.0, 1.05, n, dtype=np.float64)
        freq = 32.0 + 82.0 * np.exp(-22.0 * t)
        phase = 2 * np.pi * np.cumsum(freq) / SR
        sub = np.tanh(1.4 * np.sin(phase)) * np.exp(-3.4 * t)
        rng = np.random.default_rng(1)
        punch = _butter_lowpass(rng.normal(0.0, 1.0, n), 220.0) * np.exp(-75.0 * t) * 0.55
        mono = np.minimum(1.0, t / 0.005) * (sub * 0.85 + punch)
        out = _apply_reverb(_pan_stereo(mono, 0.0), wet=0.30)[: int(SR * 1.45)]

    elif sfx_name == "map_whoosh":
        dur = 0.42
        n = int(SR * dur)
        t = np.linspace(0.0, dur, n, dtype=np.float64)
        rng = np.random.default_rng(7)
        noise = rng.normal(0.0, 1.0, n)
        # 時間でスイープする3層の空気風切り音
        low_air = _butter_bandpass(noise, 140.0, 460.0) * np.sin(np.pi * t / dur) ** 1.4
        mid_air = _butter_bandpass(noise, 450.0, 1450.0) * np.sin(np.pi * (t / dur) ** 0.85) ** 2.0
        sub_puff = np.sin(2 * np.pi * np.linspace(105.0, 52.0, n) * t) * np.sin(np.pi * t / dur) * 0.25
        # 左から右へ軽いパンニング移動
        pan_curve = np.linspace(-0.45, 0.45, n)
        mono = (low_air * 0.65 + mid_air * 0.42 + sub_puff) * 0.65
        st = np.stack([mono * np.cos((pan_curve + 1) * np.pi / 4), mono * np.sin((pan_curve + 1) * np.pi / 4)], axis=1)
        out = _apply_reverb(st, wet=0.25)[: int(SR * 0.68)]

    elif sfx_name == "shutter_click":
        dur = 0.14
        n = int(SR * dur)
        t = np.linspace(0.0, dur, n, dtype=np.float64)
        rng = np.random.default_rng(22)
        noise = rng.normal(0.0, 1.0, n)
        snap1 = _butter_bandpass(noise, 1100.0, 4200.0) * np.exp(-320.0 * t)
        t2 = np.maximum(0.0, t - 0.022)
        snap2 = _butter_bandpass(noise, 1500.0, 4800.0) * np.exp(-340.0 * t2) * (t >= 0.022)
        thump = _butter_lowpass(noise, 420.0) * np.exp(-220.0 * t) * 0.65
        mono = (snap1 * 0.95 + snap2 * 0.72 + thump) * 0.75
        out = _apply_reverb(_pan_stereo(mono, 0.08), wet=0.07)[: int(SR * 0.22)]

    elif sfx_name == "paper_flip":
        dur = 0.32
        n = int(SR * dur)
        t = np.linspace(0.0, dur, n, dtype=np.float64)
        rng = np.random.default_rng(31)
        noise = rng.normal(0.0, 1.0, n)
        swish1 = _butter_bandpass(noise, 1200.0, 4200.0) * np.exp(-32.0 * np.abs(t - 0.07))
        swish2 = _butter_bandpass(noise, 1800.0, 5400.0) * np.exp(-38.0 * np.abs(t - 0.17))
        thump = _butter_lowpass(noise, 320.0) * np.exp(-45.0 * np.abs(t - 0.15)) * 0.45
        mono = (swish1 * 0.6 + swish2 * 0.55 + thump) * 0.65
        out = _apply_reverb(_pan_stereo(mono, -0.15), wet=0.18)[: int(SR * 0.45)]

    elif sfx_name == "sonar_ping":
        dur = 0.75
        n = int(SR * dur)
        t = np.linspace(0.0, dur, n, dtype=np.float64)
        attack = np.minimum(1.0, t / 0.005)
        ping = (np.sin(2 * np.pi * 1046.5 * t) + 0.18 * np.sin(2 * np.pi * 2093.0 * t)) * np.exp(-7.5 * t) * attack
        # さりげないショートディレイ
        d1 = int(SR * 0.18)
        mono = ping.copy()
        if d1 < n:
            mono[d1:] += ping[: n - d1] * 0.35
        out = _apply_reverb(_pan_stereo(mono * 0.42, 0.1), wet=0.45)[: int(SR * 1.1)]

    elif sfx_name == "chalk_draw":
        dur = 0.28
        n = int(SR * dur)
        t = np.linspace(0.0, dur, n, dtype=np.float64)
        rng = np.random.default_rng(44)
        grain = _butter_bandpass(rng.normal(0.0, 1.0, n), 1600.0, 4400.0)
        mod = 0.65 + 0.35 * np.sin(2 * np.pi * 42.0 * t)
        env = np.sin(np.pi * t / dur)
        mono = grain * mod * env * 0.45
        out = _apply_reverb(_pan_stereo(mono, 0.0), wet=0.20)[: int(SR * 0.40)]

    elif sfx_name == "data_tick":
        dur = 0.06
        n = int(SR * dur)
        t = np.linspace(0.0, dur, n, dtype=np.float64)
        tone = np.sin(2 * np.pi * 920.0 * t) * np.exp(-130.0 * t)
        rng = np.random.default_rng(55)
        click = _butter_bandpass(rng.normal(0.0, 1.0, n), 2200.0, 4800.0) * np.exp(-240.0 * t) * 0.35
        mono = (tone * 0.6 + click) * 0.45
        out = _apply_reverb(_pan_stereo(mono, 0.18), wet=0.14)[: int(SR * 0.15)]

    elif sfx_name == "alarm_pulse":
        dur = 0.48
        n = int(SR * dur)
        t = np.linspace(0.0, dur, n, dtype=np.float64)
        pulse_env = np.exp(-18.0 * np.abs(t - 0.08)) + 0.85 * np.exp(-18.0 * np.abs(t - 0.26))
        brass = _butter_lowpass(np.tanh(1.8 * (np.sin(2 * np.pi * 220.0 * t) + 0.5 * np.sin(2 * np.pi * 330.0 * t))), 900.0)
        mono = brass * pulse_env * 0.40
        out = _apply_reverb(_pan_stereo(mono, 0.0), wet=0.30)[: int(SR * 0.72)]

    elif sfx_name == "vinyl_stop":
        dur = 0.40
        n = int(SR * dur)
        t = np.linspace(0.0, dur, n, dtype=np.float64)
        freq = np.linspace(480.0, 48.0, n)
        phase = 2 * np.pi * np.cumsum(freq) / SR
        tone = _butter_lowpass(np.sin(phase) + 0.3 * np.sin(2 * phase), 1200.0) * (1.0 - t / dur) * 0.48
        out = _apply_reverb(_pan_stereo(tone, 0.0), wet=0.20)[: int(SR * 0.55)]

    elif sfx_name == "riser_swell":
        # 場面転換の450ms手前から盛り上がり、頂点でスパッと切れるシネマティック吸い込み音
        dur = 0.46
        n = int(SR * dur)
        t = np.linspace(0.0, dur, n, dtype=np.float64)
        env = (t / dur) ** 2.4
        # 瞬間カット時のクリック防止に末尾5msだけフェード
        tail_f = int(SR * 0.005)
        env[-tail_f:] *= np.linspace(1.0, 0.0, tail_f)
        rng = np.random.default_rng(77)
        noise = rng.normal(0.0, 1.0, n)
        sweep_lo = _butter_bandpass(noise, 180.0, 900.0) * env * 0.65
        sweep_hi = _butter_bandpass(noise, 900.0, 3800.0) * ((t / dur) ** 3.5) * 0.55
        freq = 95.0 + 360.0 * ((t / dur) ** 2.2)
        phase = 2 * np.pi * np.cumsum(freq) / SR
        tonal = np.sin(phase) * env * 0.32
        mono = sweep_lo + sweep_hi + tonal
        out = _apply_reverb(_pan_stereo(mono, 0.0), wet=0.18)[: int(SR * 0.52)]

    elif sfx_name == "marker_swipe":
        # 紙の上を蛍光ペンで「キュッ・サッ！」と引くリアルなフェルト摩擦音
        dur = 0.26
        n = int(SR * dur)
        t = np.linspace(0.0, dur, n, dtype=np.float64)
        rng = np.random.default_rng(88)
        felt = _butter_bandpass(rng.normal(0.0, 1.0, n), 1900.0, 5800.0)
        squeak = np.sin(2 * np.pi * np.linspace(2450.0, 2100.0, n) * t) * np.exp(-55.0 * t) * 0.08
        env = np.minimum(1.0, t / 0.015) * np.exp(-6.5 * t) * np.sin(np.pi * t / dur)
        mono = (felt * 0.85 + squeak) * env * 0.6
        pan_c = np.linspace(-0.28, 0.28, n)
        st = np.stack([mono * np.cos((pan_c + 1) * np.pi / 4), mono * np.sin((pan_c + 1) * np.pi / 4)], axis=1)
        out = _apply_reverb(st, wet=0.10)[: int(SR * 0.34)]

    elif sfx_name == "type_tick":
        # タイプライター印字・テレメトリ用の高速3連マイクロクリック
        dur = 0.18
        n = int(SR * dur)
        out_mono = np.zeros(n, dtype=np.float64)
        rng = np.random.default_rng(99)
        hit_n = int(SR * 0.025)
        t_h = np.linspace(0.0, 0.025, hit_n, dtype=np.float64)
        for idx_hit, offset_s in enumerate((0.0, 0.052, 0.108)):
            i0 = int(offset_s * SR)
            body = _butter_bandpass(rng.normal(0.0, 1.0, hit_n), 1800.0 + idx_hit * 250, 5200.0) * np.exp(-260.0 * t_h)
            out_mono[i0 : i0 + hit_n] += body * 0.45
        out = _apply_reverb(_pan_stereo(out_mono, -0.1), wet=0.08)[: int(SR * 0.22)]

    elif sfx_name == "bass_drop_hit":
        # BGM無音ドロップ突入時のタイトで重厚なシネマティック・インパクト
        dur = 0.85
        n = int(SR * dur)
        t = np.linspace(0.0, dur, n, dtype=np.float64)
        freq = 30.0 + 115.0 * np.exp(-28.0 * t)
        phase = 2 * np.pi * np.cumsum(freq) / SR
        sub = np.tanh(1.75 * np.sin(phase)) * np.exp(-4.2 * t)
        rng = np.random.default_rng(12)
        crack = _butter_bandpass(rng.normal(0.0, 1.0, n), 180.0, 1200.0) * np.exp(-95.0 * t) * 0.48
        mono = np.minimum(1.0, t / 0.003) * (sub * 0.9 + crack)
        out = _apply_reverb(_pan_stereo(mono, 0.0), wet=0.26)[: int(SR * 1.15)]

    elif sfx_name == "sms_pop":
        # スマホSMS／社内メール受信のクリーンな2音チャイム
        dur = 0.28
        n = int(SR * dur)
        t = np.linspace(0.0, dur, n, dtype=np.float64)
        n1 = np.sin(2 * np.pi * 880.0 * t) * np.exp(-26.0 * t) * np.minimum(1.0, t / 0.004)
        t2 = np.maximum(0.0, t - 0.068)
        n2 = np.sin(2 * np.pi * 1318.5 * t2) * np.exp(-20.0 * t2) * (t >= 0.068) * np.minimum(1.0, t2 / 0.004)
        mono = (n1 * 0.65 + n2 * 0.82) * 0.6
        out = _apply_reverb(_pan_stereo(mono, 0.14), wet=0.18)[: int(SR * 0.42)]

    elif sfx_name == "error_buzz":
        # ターミナルエラー・チェックリスト失敗用の鋭いデジタル2連ブザー
        dur = 0.34
        n = int(SR * dur)
        t = np.linspace(0.0, dur, n, dtype=np.float64)
        p1 = np.exp(-24.0 * np.abs(t - 0.05))
        p2 = np.exp(-22.0 * np.abs(t - 0.17))
        sq = np.tanh(3.2 * (np.sin(2 * np.pi * 165.0 * t) + 0.55 * np.sin(2 * np.pi * 247.0 * t)))
        mono = _butter_lowpass(sq, 1400.0) * (p1 + 0.9 * p2) * 0.52
        out = _apply_reverb(_pan_stereo(mono, 0.0), wet=0.15)[: int(SR * 0.46)]

    elif sfx_name == "flap_click":
        # パタパタ数字掲示板・札束積み上げ用の高速5連メカニカルクリック
        dur = 0.30
        n = int(SR * dur)
        out_mono = np.zeros(n, dtype=np.float64)
        rng = np.random.default_rng(141)
        hit_n = int(SR * 0.022)
        t_h = np.linspace(0.0, 0.022, hit_n, dtype=np.float64)
        for idx_hit, offset_s in enumerate((0.0, 0.048, 0.096, 0.146, 0.205)):
            i0 = int(offset_s * SR)
            snap = _butter_bandpass(rng.normal(0.0, 1.0, hit_n), 900.0 + idx_hit * 180, 4200.0) * np.exp(-240.0 * t_h)
            wood = np.sin(2 * np.pi * (620.0 + idx_hit * 55) * t_h) * np.exp(-190.0 * t_h) * 0.35
            out_mono[i0 : i0 + hit_n] += (snap + wood) * (0.45 + idx_hit * 0.06)
        out = _apply_reverb(_pan_stereo(out_mono, -0.08), wet=0.10)[: int(SR * 0.36)]

    elif sfx_name == "redact_rip":
        # 破れ紙・黒塗りバー解除のシャープな紙裂きスワイプ音
        dur = 0.26
        n = int(SR * dur)
        t = np.linspace(0.0, dur, n, dtype=np.float64)
        rng = np.random.default_rng(152)
        noise = rng.normal(0.0, 1.0, n)
        rip_hi = _butter_bandpass(noise, 2200.0, 7600.0) * (0.65 + 0.35 * np.sin(2 * np.pi * 65.0 * t))
        rip_mid = _butter_bandpass(noise, 700.0, 2200.0) * 0.55
        env = np.minimum(1.0, t / 0.012) * np.exp(-9.0 * t)
        pan_c = np.linspace(-0.35, 0.35, n)
        mono = (rip_hi + rip_mid) * env * 0.72
        st = np.stack([mono * np.cos((pan_c + 1) * np.pi / 4), mono * np.sin((pan_c + 1) * np.pi / 4)], axis=1)
        out = _apply_reverb(st, wet=0.14)[: int(SR * 0.35)]

    elif sfx_name == "gavel_slam":
        # 法廷判決木槌・公式スタンプ強打のタイトな重厚インパクト
        dur = 0.38
        n = int(SR * dur)
        t = np.linspace(0.0, dur, n, dtype=np.float64)
        rng = np.random.default_rng(163)
        wood_body = (np.sin(2 * np.pi * 145.0 * t) + 0.6 * np.sin(2 * np.pi * 290.0 * t)) * np.exp(-26.0 * t)
        crack = _butter_bandpass(rng.normal(0.0, 1.0, n), 600.0, 3400.0) * np.exp(-150.0 * t) * 0.85
        thud = np.sin(2 * np.pi * (55.0 + 95.0 * np.exp(-45.0 * t)) * t) * np.exp(-18.0 * t) * 0.7
        mono = np.minimum(1.0, t / 0.002) * (wood_body * 0.7 + crack + thud)
        out = _apply_reverb(_pan_stereo(mono, 0.0), wet=0.28)[: int(SR * 0.58)]

    elif sfx_name == "glitch_zap":
        # RGBグリッチ切替・ブラウン管切替のデジタルノイズスパーク
        dur = 0.16
        n = int(SR * dur)
        t = np.linspace(0.0, dur, n, dtype=np.float64)
        rng = np.random.default_rng(174)
        static = _butter_bandpass(rng.normal(0.0, 1.0, n), 1400.0, 8200.0)
        mod = np.sign(np.sin(2 * np.pi * 92.0 * t))
        chirp = np.sin(2 * np.pi * np.linspace(2600.0, 320.0, n) * t) * 0.35
        env = np.exp(-22.0 * t)
        mono = (static * mod * 0.65 + chirp) * env * 0.6
        out = _apply_reverb(_pan_stereo(mono, 0.22), wet=0.08)[: int(SR * 0.22)]

    else:
        return np.zeros((int(SR * 0.1), 2), dtype=np.float32)

    peak = float(np.max(np.abs(out))) + 1e-9
    out = out * (0.80 / peak)
    return out.astype(np.float32)


def ensure_audio_assets(force: bool = False) -> None:
    """全BGMループ（11種・3チャンネル分離）および全Foley/シネマティック効果音（13種）を生成・キャッシュする"""
    BGM_DIR.mkdir(parents=True, exist_ok=True)
    SFX_DIR.mkdir(parents=True, exist_ok=True)

    moods = (
        # Ch.1: GeoMystery
        "mystery_pulse",
        "tense_geopolitics",
        "cinematic_discovery",
        "quirky_investigative",
        "arctic_ambient",
        # Ch.2: Vault & Loophole
        "boardroom_tension",
        "corporate_pulse",
        "courtroom_dossier",
        # Ch.3: Edge of Failure
        "telemetry_pulse",
        "structural_warning",
        "deep_frontier",
    )
    for m in moods:
        p = BGM_DIR / f"{m}.wav"
        if force or not p.exists():
            print(f"  [AudioStudio] Generating BGM loop: {m}.wav ...", flush=True)
            audio = _generate_bgm_track(m)
            sf.write(p, audio, SR, subtype="PCM_16")

    sfx_list = (
        "sub_boom",
        "map_whoosh",
        "shutter_click",
        "paper_flip",
        "sonar_ping",
        "chalk_draw",
        "data_tick",
        "alarm_pulse",
        "vinyl_stop",
        "riser_swell",
        "marker_swipe",
        "type_tick",
        "bass_drop_hit",
        "sms_pop",
        "error_buzz",
        "flap_click",
        "redact_rip",
        "gavel_slam",
        "glitch_zap",
    )
    for s in sfx_list:
        p = SFX_DIR / f"{s}.wav"
        if force or not p.exists():
            print(f"  [AudioStudio] Generating Foley SFX: {s}.wav ...", flush=True)
            audio = _generate_sfx(s)
            sf.write(p, audio, SR, subtype="PCM_16")


if __name__ == "__main__":
    ensure_audio_assets(force=True)
    print("All studio audio assets generated at", ASSETS_AUDIO_DIR)
