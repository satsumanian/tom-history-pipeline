import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from notifier import EXIT_QUOTA_PAUSED, load_state, save_state, send_management_report

ROOT = Path(__file__).parent
OUTPUT_DIR = ROOT / "output"


def run_step(script_name: str, extra_args: list[str] | None = None) -> int:
    cmd = [sys.executable, str(ROOT / script_name)] + (extra_args or [])
    print(f"\n=== Running: {' '.join(cmd)} ===", flush=True)
    result = subprocess.run(cmd, cwd=str(ROOT))
    return result.returncode


def wait_until_reset(resume_after_utc: str) -> None:
    target = datetime.fromisoformat(resume_after_utc)
    while True:
        now = datetime.now(timezone.utc)
        remaining = int((target - now).total_seconds())
        if remaining <= 0:
            print("\n[Resume] 利用枠リセット時刻になったため作業を自動再開します！", flush=True)
            return
        hrs, rem = divmod(remaining, 3600)
        mins = rem // 60
        print(f"  [待機中] 再開まで残り {hrs}時間{mins:02d}分（Ctrl+Cで手動終了可）...", end="\r", flush=True)
        time.sleep(min(60, remaining))


def execute_once(advance: bool, force_new_script: bool) -> int:
    state = load_state()
    script_exists = (OUTPUT_DIR / "script.json").exists()

    # 前回 audio 工程でクォータ一時停止していた場合、台本生成をスキップして途中から再開
    resume_audio_only = (
        not force_new_script
        and script_exists
        and state.get("status") == "paused_quota"
        and state.get("stage") == "audio"
    )

    if resume_audio_only:
        print("[Resume] 前回の台本を引き継ぎ、未完了の音声生成バッチから再開します。", flush=True)
    else:
        script_args = ["--advance"] if advance else []
        rc = run_step("debate_engine.py", script_args)
        if rc != 0:
            return rc

    rc = run_step("build_audio.py")
    if rc != 0:
        return rc

    # ここにStep 3（Remotion書き出し）・Step 4（YouTube限定公開アップ）を順次追加
    timeline = json.loads((OUTPUT_DIR / "timeline.json").read_text(encoding="utf-8"))
    save_state(
        "ready_for_render",
        "completed",
        {
            "episode_id": timeline["episode_id"],
            "title": timeline["title"],
            "total_duration_sec": round(timeline["total_duration_ms"] / 1000.0, 1),
        },
    )
    send_management_report(
        event="pipeline_completed",
        title=f"台本・音声生成が完了しました: {timeline['title']}",
        message=(
            f"Episode `{timeline['episode_id']}` の全ビート音声と timeline.json が完成しました"
            f"（尺: {timeline['total_duration_ms'] / 1000:.1f}秒）。"
        ),
        data={
            "episode_id": timeline["episode_id"],
            "era_label": timeline["era_label"],
            "duration_sec": round(timeline["total_duration_ms"] / 1000.0, 1),
            "next_teaser": timeline.get("next_episode_teaser_line", ""),
        },
    )
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--wait-and-resume",
        action="store_true",
        help="日次枠到達時にリセット時刻（日本時間17:05頃）まで自動待機してそのまま再開する",
    )
    parser.add_argument(
        "--advance",
        action="store_true",
        help="series_memory.json と topics.json を進める（本番運用時のみ指定）",
    )
    parser.add_argument(
        "--new-script",
        action="store_true",
        help="一時停止状態を無視して台本生成から新しく作り直す",
    )
    args = parser.parse_args()

    while True:
        rc = execute_once(advance=args.advance, force_new_script=args.new_script)
        if rc == 0:
            print("\n[All Done] パイプラインが正常完了しました。", flush=True)
            sys.exit(0)

        if rc == EXIT_QUOTA_PAUSED:
            state = load_state()
            resume_jst = state.get("details", {}).get("resume_after_jst", "次回リセット後")
            resume_utc = state.get("details", {}).get("resume_after_utc")
            print(f"\n[Paused] 日次枠上限のため安全停止しました（再開予定: {resume_jst}）。", flush=True)

            if args.wait_and_resume and resume_utc:
                wait_until_reset(resume_utc)
                args.new_script = False
                continue

            # タスクスケジューラやGitHub Actionsから呼ぶ場合は異常エラーにせず正常終了扱い
            sys.exit(0)

        print(f"\n[Error] 想定外のエラーで終了しました (exit code={rc})", flush=True)
        sys.exit(rc)


if __name__ == "__main__":
    main()