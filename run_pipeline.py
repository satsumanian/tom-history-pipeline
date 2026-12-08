"""統合パイプラインランナー（Muse司令塔・4段階自動再開＆アトミック更新対応）

Step 0: topic_replenisher.py (未使用トピック残数チェック＆Wikipedia検証つき自動補充)
Step 1: debate_engine.py     (4層フックエンジン・3ラウンド討論・Wikimedia実在画像取得)
Step 2: build_audio.py       (Gemini TTS 1.14x バッチ音声合成・YouTube/TikTok デュアルタイムライン構築)
Step 3: render_video.py      (多層BGM/SEミックス・Remotion デュアルMP4レンダリング)
Step 4: publish_episode.py   (YouTube自動アップロード・Google Drive/TikTok配信・Muse司令塔カード通知)

全工程が完了した時点でのみ `--advance` による topics.json / series_memory.json 更新を確定させるため、
クォータ一時停止 (終了コード 75) やネットワーク瞬断が起きてもトピックが消費済みになる事故を防止する。
"""

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

from notifier import EXIT_QUOTA_PAUSED, load_state, save_state, send_management_report
from topic_replenisher import replenish_if_needed

load_dotenv()

ROOT = Path(__file__).parent
OUTPUT_DIR = ROOT / "output"
TOPICS_PATH = ROOT / "topics.json"
MEMORY_PATH = ROOT / "series_memory.json"


def run_step(script_name: str, extra_args: list[str] | None = None) -> int:
    """サブプロセスとして各ステップのスクリプトを実行し終了コードを返す"""
    cmd = [sys.executable, str(ROOT / script_name)] + (extra_args or [])
    print(f"\n=== Running: {' '.join(cmd)} ===", flush=True)
    result = subprocess.run(cmd, cwd=str(ROOT))
    return result.returncode


def wait_until_reset(resume_after_utc: str) -> None:
    """日次クォータリセット予定時刻（太平洋時間0:05）までスリープ待機する"""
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


def commit_episode_advance(script_data: dict) -> None:
    """全工程完了後にアトミックかつ冪等に topics.json と series_memory.json を更新する"""
    ep_id = script_data["episode_id"]
    topics = json.loads(TOPICS_PATH.read_text(encoding="utf-8")) if TOPICS_PATH.exists() else []
    matched_cat = script_data.get("topic_geo_meta", {}).get("category", "border_anomaly")

    for t in topics:
        if t["id"] == ep_id:
            t["used"] = True
            matched_cat = t.get("category", matched_cat)
    TOPICS_PATH.write_text(json.dumps(topics, indent=2, ensure_ascii=False), encoding="utf-8")

    if MEMORY_PATH.exists():
        memory = json.loads(MEMORY_PATH.read_text(encoding="utf-8"))
    else:
        memory = {"episode_count": 0, "completed_episodes": []}

    already_recorded = any(ep.get("id") == ep_id for ep in memory.get("completed_episodes", []))
    if not already_recorded:
        next_ep = int(memory.get("episode_count", 0)) + 1
        memory["episode_count"] = next_ep
        memory.setdefault("completed_episodes", []).append(
            {
                "ep": next_ep,
                "id": ep_id,
                "category": matched_cat,
                "visual_theme": script_data.get("visual_theme", "tactical_dark"),
                "bgm_mood": script_data.get("bgm_mood", "mystery_pulse"),
                "used_angles": script_data.get("used_angles", [])[:5],
            }
        )
        MEMORY_PATH.write_text(json.dumps(memory, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[Advance ✅] Ep {next_ep} (`{ep_id}`) を series_memory.json & topics.json に確定記録しました。", flush=True)


def execute_once(
    advance: bool,
    force_new_script: bool,
    topic_id: str | None,
    no_publish: bool,
    dry_run_publish: bool,
    privacy_override: str | None,
) -> int:
    """4段階ステージの途中再開判定を行いながら1話分の生成〜配信を実行する"""
    state = load_state()
    script_exists = (OUTPUT_DIR / "script.json").exists()
    timeline_exists = (OUTPUT_DIR / "timeline.json").exists()
    mp4_exists = (OUTPUT_DIR / "final_youtube.mp4").exists() or (OUTPUT_DIR / "final.mp4").exists()

    stage = state.get("stage", "")
    status = state.get("status", "")

    resume_publish_only = (
        not force_new_script
        and script_exists
        and timeline_exists
        and mp4_exists
        and (
            (stage == "render" and status == "completed")
            or (stage == "publish" and status in ("running", "failed"))
        )
    )
    resume_render_only = (
        not force_new_script
        and not resume_publish_only
        and script_exists
        and timeline_exists
        and (
            (stage == "audio" and status == "completed")
            or (stage == "render" and status in ("running", "failed"))
        )
    )
    resume_audio_only = (
        not force_new_script
        and not resume_publish_only
        and not resume_render_only
        and script_exists
        and status == "paused_quota"
        and stage == "audio"
    )

    if resume_publish_only:
        print("[Resume] レンダリング済みのデュアルMP4から配信・Muse通知工程を再開します。", flush=True)
    elif resume_render_only:
        print("[Resume] 音声生成済みのタイムラインから動画レンダリング工程を再開します。", flush=True)
        rc = run_step("render_video.py", ["--quiet-report"])
        if rc != 0:
            return rc
    elif resume_audio_only:
        print("[Resume] 前回の台本を引き継ぎ、未完了の音声生成バッチから再開します。", flush=True)
        rc = run_step("build_audio.py")
        if rc != 0:
            return rc
        rc = run_step("render_video.py", ["--quiet-report"])
        if rc != 0:
            return rc
    else:
        # Step 0: 未使用トピック残数が少なければ自動発掘・Wikipedia検証補充
        try:
            replenish_if_needed()
        except Exception as e:
            print(f"[Replenish Warning] 自動補充チェック中に軽微なエラーが発生しましたが本編生成を継続します: {e}", flush=True)

        # 新規エピソード開始時は前回の配信レシートをクリア
        receipt_p = OUTPUT_DIR / "publish_receipt.json"
        if receipt_p.exists():
            receipt_p.unlink()

        script_args: list[str] = []
        if topic_id:
            script_args.extend(["--topic-id", topic_id])
        save_state("script", "running", {"topic_id": topic_id or "auto"})
        rc = run_step("debate_engine.py", script_args)
        if rc != 0:
            return rc
        save_state("script", "completed", {})

        rc = run_step("build_audio.py")
        if rc != 0:
            return rc

        rc = run_step("render_video.py", ["--quiet-report"])
        if rc != 0:
            return rc

    # 本番フラグ指定時は動画生成完了時点で先に topics.json を確定させるか、配信完了後に確定させる
    script_data = json.loads((OUTPUT_DIR / "script.json").read_text(encoding="utf-8"))

    auto_pub_env = os.environ.get("ENABLE_AUTO_PUBLISH", "true").strip().lower() != "false"
    should_publish = (not no_publish) and auto_pub_env

    if should_publish:
        pub_args: list[str] = []
        if dry_run_publish:
            pub_args.append("--dry-run")
        if privacy_override:
            pub_args.extend(["--privacy", privacy_override])
        rc = run_step("publish_episode.py", pub_args)
        if rc != 0:
            return rc
        if advance and not dry_run_publish:
            commit_episode_advance(script_data)
    else:
        if advance:
            commit_episode_advance(script_data)
        timeline = json.loads((OUTPUT_DIR / "timeline.json").read_text(encoding="utf-8"))
        yt_sec = None
        if (OUTPUT_DIR / "timeline_youtube.json").exists():
            tl_yt = json.loads((OUTPUT_DIR / "timeline_youtube.json").read_text(encoding="utf-8"))
            yt_sec = round(tl_yt["total_duration_ms"] / 1000.0, 2)
        tt_sec = round(timeline["total_duration_ms"] / 1000.0, 2)
        send_management_report(
            event="pipeline_completed",
            title=f"デュアル動画制作完了 (配信スキップ): {timeline['title']}",
            message=f"Episode `{timeline['episode_id']}` のデュアルMP4が完成しました（YouTube: {yt_sec}秒 / TikTok: {tt_sec}秒）。",
            data={
                "episode_id": timeline["episode_id"],
                "youtube_duration_sec": yt_sec,
                "tiktok_duration_sec": tt_sec,
            },
        )

    save_state(
        "pipeline",
        "completed",
        {
            "episode_id": script_data["episode_id"],
            "title": script_data["title"],
        },
    )
    return 0


def main():
    parser = argparse.ArgumentParser(description="Muse司令塔・全自動デュアル動画生成＆配信ランナー")
    parser.add_argument("--topic-id", type=str, default=None, help="特定トピックIDを指定して実行")
    parser.add_argument(
        "--wait-and-resume",
        action="store_true",
        help="日次枠到達時にリセット時刻（日本時間17:05頃）まで自動待機してそのまま再開する",
    )
    parser.add_argument(
        "--advance",
        action="store_true",
        help="完了後に series_memory.json と topics.json を進める（本番運用フラグ）",
    )
    parser.add_argument(
        "--new-script",
        action="store_true",
        help="途中再開キャッシュを無視して台本生成から新しく作り直す",
    )
    parser.add_argument(
        "--no-publish",
        action="store_true",
        help="動画レンダリングまで行い、YouTube/Drive等へのアップロードをスキップする",
    )
    parser.add_argument(
        "--dry-run-publish",
        action="store_true",
        help="アップロード工程のみドライラン（Museカード出力プレビュー）で実行する",
    )
    parser.add_argument(
        "--privacy",
        choices=["scheduled", "unlisted", "public", "private"],
        default=None,
        help="YouTube公開モードを一時的に上書き指定する",
    )
    args = parser.parse_args()

    while True:
        rc = execute_once(
            advance=args.advance,
            force_new_script=args.new_script,
            topic_id=args.topic_id,
            no_publish=args.no_publish,
            dry_run_publish=args.dry_run_publish,
            privacy_override=args.privacy,
        )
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

            # GitHub Actions 等での定時ジョブが赤色エラー扱いにならないよう正常コード0で終了し翌日キャッシュから再開
            sys.exit(0)

        # 想定外エラー時はMuse司令塔にも障害通知を送る
        send_management_report(
            event="pipeline_error",
            title=f"パイプライン異常停止 (exit code={rc})",
            message="自動実行中にエラーが発生しました。ログを確認してください（次回実行時は完了済みステージから自動再開されます）。",
            data={"exit_code": rc, "last_state": load_state()},
        )
        print(f"\n[Error] 想定外のエラーで終了しました (exit code={rc})", flush=True)
        sys.exit(rc)


if __name__ == "__main__":
    main()
