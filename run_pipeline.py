"""統合パイプラインランナー（マルチチャンネル対応・YouTube優先高速モード・4段階自動再開＆アトミック更新）

Step 0: topic_replenisher.py (未使用トピック残数チェック＆Wikipedia検証つき自動補充)
Step 1: debate_engine.py     (V5二段オチ討論・Wikimedia実在画像取得・自動コメント生成)
Step 2: build_audio.py       (チャンネル別Gemini TTS・YouTube優先3バッチ節約対応)
Step 3: render_video.py      (チャンネル別BGM/SEミックス・Remotionレンダリング)
Step 4: publish_episode.py   (米国ピーク分散予約投稿・投稿主コメント自動書き込み・Muse司令塔通知)

使用例:
    python run_pipeline.py --channel geo_mystery --advance
    python run_pipeline.py --channel money_loopholes --advance
    python run_pipeline.py --channel extreme_science --advance
    python run_pipeline.py --channel all --advance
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

from channels import ChannelConfig, get_channel, list_channel_ids
from notifier import EXIT_QUOTA_PAUSED, load_state, save_state, send_management_report
from topic_replenisher import replenish_if_needed

load_dotenv()

ROOT = Path(__file__).parent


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


def commit_episode_advance(ch: ChannelConfig, script_data: dict) -> None:
    """全工程完了後にアトミックかつ冪等にチャンネル別の topics.json と series_memory.json を更新する"""
    ep_id = script_data["episode_id"]
    topics = json.loads(ch.topics_path.read_text(encoding="utf-8")) if ch.topics_path.exists() else []
    matched_cat = script_data.get("topic_geo_meta", {}).get("category", "general")

    for t in topics:
        if t["id"] == ep_id:
            t["used"] = True
            matched_cat = t.get("category", matched_cat)
    ch.topics_path.write_text(json.dumps(topics, indent=2, ensure_ascii=False), encoding="utf-8")

    if ch.memory_path.exists():
        memory = json.loads(ch.memory_path.read_text(encoding="utf-8"))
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
                "visual_theme": script_data.get("visual_theme", ch.default_theme),
                "bgm_mood": script_data.get("bgm_mood", ch.default_bgm),
                "used_angles": script_data.get("used_angles", [])[:5],
            }
        )
        ch.memory_path.write_text(json.dumps(memory, indent=2, ensure_ascii=False), encoding="utf-8")
        print(
            f"[Advance ✅] [{ch.display_name}] {ch.series_prefix} #{next_ep:02d} (`{ep_id}`) を確定記録しました。",
            flush=True,
        )


def execute_once(
    ch: ChannelConfig,
    advance: bool,
    force_new_script: bool,
    topic_id: str | None,
    no_publish: bool,
    dry_run_publish: bool,
    privacy_override: str | None,
    render_target: str,
) -> int:
    """指定チャンネルの4段階ステージを実行する"""
    out_dir = ch.output_dir
    state = load_state(ch)
    script_exists = (out_dir / "script.json").exists()
    timeline_exists = (out_dir / "timeline_youtube.json").exists() or (out_dir / "timeline.json").exists()
    mp4_exists = (out_dir / "final_youtube.mp4").exists() or (out_dir / "final.mp4").exists()

    stage = state.get("stage", "")
    status = state.get("status", "")
    ch_args = ["--channel", ch.channel_id]

    resume_publish_only = (
        not force_new_script
        and script_exists
        and timeline_exists
        and mp4_exists
        and ((stage == "render" and status == "completed") or (stage == "publish" and status in ("running", "failed")))
    )
    resume_render_only = (
        not force_new_script
        and not resume_publish_only
        and script_exists
        and timeline_exists
        and ((stage == "audio" and status == "completed") or (stage == "render" and status in ("running", "failed")))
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
        print(f"[Resume/{ch.display_name}] レンダリング済みMP4から配信・自動コメント工程を再開します。", flush=True)
    elif resume_render_only:
        print(f"[Resume/{ch.display_name}] 音声生成済みタイムラインから動画レンダリングを再開します。", flush=True)
        rc = run_step("render_video.py", ch_args + ["--target", render_target, "--quiet-report"])
        if rc != 0:
            return rc
    elif resume_audio_only:
        print(f"[Resume/{ch.display_name}] 前回の台本を引き継ぎ、未完了の音声生成バッチから再開します。", flush=True)
        rc = run_step("build_audio.py", ch_args + ["--target", render_target])
        if rc != 0:
            return rc
        rc = run_step("render_video.py", ch_args + ["--target", render_target, "--quiet-report"])
        if rc != 0:
            return rc
    else:
        try:
            replenish_if_needed(channel=ch)
        except Exception as e:
            print(f"[Replenish Warning/{ch.display_name}] 自動補充チェック中に軽微なエラーが発生しましたが継続します: {e}", flush=True)

        receipt_p = out_dir / "publish_receipt.json"
        if receipt_p.exists():
            receipt_p.unlink()

        script_args = list(ch_args)
        if topic_id:
            script_args.extend(["--topic-id", topic_id])
        save_state("script", "running", {"topic_id": topic_id or "auto"}, channel=ch)
        rc = run_step("debate_engine.py", script_args)
        if rc != 0:
            return rc
        save_state("script", "completed", {}, channel=ch)

        rc = run_step("build_audio.py", ch_args + ["--target", render_target])
        if rc != 0:
            return rc

        rc = run_step("render_video.py", ch_args + ["--target", render_target, "--quiet-report"])
        if rc != 0:
            return rc

    script_data = json.loads((out_dir / "script.json").read_text(encoding="utf-8"))
    auto_pub_env = os.environ.get("ENABLE_AUTO_PUBLISH", "true").strip().lower() != "false"
    should_publish = (not no_publish) and auto_pub_env

    if should_publish:
        pub_args = list(ch_args)
        if dry_run_publish:
            pub_args.append("--dry-run")
        if privacy_override:
            pub_args.extend(["--privacy", privacy_override])
        rc = run_step("publish_episode.py", pub_args)
        if rc != 0:
            return rc
        if advance and not dry_run_publish:
            commit_episode_advance(ch, script_data)
    else:
        if advance:
            commit_episode_advance(ch, script_data)
        tl_p = out_dir / "timeline_youtube.json"
        if not tl_p.exists():
            tl_p = out_dir / "timeline.json"
        timeline = json.loads(tl_p.read_text(encoding="utf-8"))
        yt_sec = round(timeline["total_duration_ms"] / 1000.0, 2)
        send_management_report(
            event="pipeline_completed",
            title=f"動画制作完了 (配信スキップ): {timeline['title']}",
            message=f"[{ch.display_name}] Episode `{timeline['episode_id']}` のMP4が完成しました（YouTube: {yt_sec}秒）。",
            data={"episode_id": timeline["episode_id"], "youtube_duration_sec": yt_sec},
            channel=ch,
        )

    save_state(
        "pipeline",
        "completed",
        {"episode_id": script_data["episode_id"], "title": script_data["title"]},
        channel=ch,
    )
    return 0


def run_single_channel(ch: ChannelConfig, args, render_target: str) -> int:
    while True:
        rc = execute_once(
            ch=ch,
            advance=args.advance,
            force_new_script=args.new_script,
            topic_id=args.topic_id,
            no_publish=args.no_publish,
            dry_run_publish=args.dry_run_publish,
            privacy_override=args.privacy,
            render_target=render_target,
        )
        if rc == 0:
            print(f"\n[All Done ✅] [{ch.display_name}] パイプラインが正常完了しました。", flush=True)
            return 0

        if rc == EXIT_QUOTA_PAUSED:
            state = load_state(ch)
            resume_jst = state.get("details", {}).get("resume_after_jst", "次回リセット後")
            resume_utc = state.get("details", {}).get("resume_after_utc")
            print(f"\n[Paused/{ch.display_name}] 日次枠上限のため安全停止しました（再開予定: {resume_jst}）。", flush=True)

            if args.wait_and_resume and resume_utc:
                wait_until_reset(resume_utc)
                args.new_script = False
                continue
            return 0

        send_management_report(
            event="pipeline_error",
            title=f"パイプライン異常停止 (exit code={rc})",
            message=f"[{ch.display_name}] 自動実行中にエラーが発生しました（次回は完了済みステージから自動再開されます）。",
            data={"exit_code": rc, "last_state": load_state(ch)},
            channel=ch,
        )
        print(f"\n[Error/{ch.display_name}] 想定外のエラーで終了しました (exit code={rc})", flush=True)
        return rc


def main():
    parser = argparse.ArgumentParser(description="マルチチャンネル全自動YouTube Shorts生成＆配信ランナー")
    parser.add_argument(
        "--channel",
        type=str,
        default="geo_mystery",
        choices=list_channel_ids() + ["all"],
        help="対象チャンネルID（all指定で全3チャンネルを順次実行）",
    )
    parser.add_argument("--topic-id", type=str, default=None, help="特定トピックIDを指定して実行")
    parser.add_argument(
        "--target",
        choices=["youtube", "all"],
        default=None,
        help="youtube=YouTube用のみ高速生成(デフォルト) / all=TikTok拡張版も同時生成",
    )
    parser.add_argument("--wait-and-resume", action="store_true", help="日次枠到達時にリセットまで自動待機して再開する")
    parser.add_argument("--advance", action="store_true", help="完了後に series_memory.json と topics.json を進める")
    parser.add_argument("--new-script", action="store_true", help="途中再開キャッシュを無視して台本生成から作り直す")
    parser.add_argument("--no-publish", action="store_true", help="動画レンダリングまで行い、アップロードをスキップする")
    parser.add_argument("--dry-run-publish", action="store_true", help="アップロード工程のみドライランで実行する")
    parser.add_argument("--privacy", choices=["scheduled", "unlisted", "public", "private"], default=None)
    args = parser.parse_args()

    render_target = (args.target or os.environ.get("RENDER_TARGET", "youtube")).strip().lower()
    if render_target not in ("youtube", "all"):
        render_target = "youtube"

    target_channels = list_channel_ids() if args.channel == "all" else [args.channel]
    worst_rc = 0
    for cid in target_channels:
        ch = get_channel(cid)
        rc = run_single_channel(ch, args, render_target)
        if rc != 0:
            worst_rc = rc
    sys.exit(worst_rc)


if __name__ == "__main__":
    main()
