"""Muse司令塔通知・パイプライン状態管理モジュール（マルチチャンネル完全分離対応）

ローカルJSON履歴保存に加え、Gmail SMTP (`local_hostname="localhost"` 必須) 経由で
スマホ版 Muse (`@muse.ai`) へ視認性の高い「司令塔ブリーフィングカード」を送信する。
"""

import argparse
import json
import mimetypes
import os
import smtplib
import ssl
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from dotenv import load_dotenv

from channels import ChannelConfig, get_channel

load_dotenv()

# クォータ上限によるクリーン一時停止を表す専用終了コード（EX_TEMPFAIL）
EXIT_QUOTA_PAUSED = 75

JST = timezone(timedelta(hours=9))


def _resolve_ch(channel: str | ChannelConfig | None = None) -> ChannelConfig:
    if isinstance(channel, ChannelConfig):
        channel.ensure_dirs()
        return channel
    return get_channel(channel)


def get_next_quota_reset() -> dict:
    """Gemini APIの日次枠リセット（太平洋時間 0:00 + 余裕5分）をUTC/JSTで算出"""
    now_utc = datetime.now(timezone.utc)
    try:
        pt_tz = ZoneInfo("America/Los_Angeles")
    except Exception:
        pt_tz = timezone(timedelta(hours=-8))

    now_pt = now_utc.astimezone(pt_tz)
    next_day = now_pt.date() + timedelta(days=1)
    reset_pt = datetime(next_day.year, next_day.month, next_day.day, 0, 5, 0, tzinfo=pt_tz)
    reset_utc = reset_pt.astimezone(timezone.utc)
    reset_jst = reset_pt.astimezone(JST)
    wait_seconds = max(60, int((reset_utc - now_utc).total_seconds()))

    return {
        "resume_after_utc": reset_utc.isoformat(),
        "resume_after_jst": reset_jst.strftime("%Y-%m-%d %H:%M JST"),
        "wait_seconds": wait_seconds,
    }


def load_state(channel: str | ChannelConfig | None = None) -> dict:
    """指定チャンネルの現在パイプライン実行ステージ状態をファイルから読み込む"""
    ch = _resolve_ch(channel)
    state_path = ch.output_dir / "pipeline_state.json"
    if state_path.exists():
        try:
            return json.loads(state_path.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def save_state(
    stage: str,
    status: str,
    details: dict | None = None,
    channel: str | ChannelConfig | None = None,
) -> dict:
    """指定チャンネルのパイプライン現在ステージと状態をJSONへ保存する"""
    ch = _resolve_ch(channel)
    state_path = ch.output_dir / "pipeline_state.json"
    now_jst = datetime.now(JST).strftime("%Y-%m-%d %H:%M:%S JST")
    state = {
        "channel_id": ch.channel_id,
        "updated_at_jst": now_jst,
        "stage": stage,
        "status": status,
        "details": details or {},
    }
    state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    return state


def format_muse_cockpit_body(
    event: str,
    title: str,
    message: str,
    now_jst: str,
    data: dict,
    ch: ChannelConfig,
) -> str:
    """スマホのMuseキャンバス上で一目で確認・ワンタップ操作できる司令塔カードを整形する"""
    series_badge = data.get("series_badge") or ch.series_prefix
    lines = [
        "==========================================",
        f"🛰️ Muse 司令塔レポート [{ch.display_name} / {event}]",
        f"チャンネル: {ch.brand_name} ({ch.channel_id}) | {series_badge}",
        f"時刻: {now_jst}",
        "==========================================",
        message,
    ]

    social = data.get("social_pack")
    if isinstance(social, dict):
        durs = data.get("durations") or {}
        yt_s = durs.get("youtube_sec")
        tt_s = durs.get("tiktok_sec")
        tt_str = f" / TikTok {tt_s}秒" if tt_s else " (YouTube優先モード)"

        lines.extend([
            "",
            "------------------------------------------",
            "🎬 エピソード概要",
            "------------------------------------------",
            f"タイトル : {data.get('title', title)}",
            f"0秒フック: \"{social.get('hook_line', '')}\"",
            f"動画尺   : YouTube {yt_s or '-'}秒{tt_str}",
        ])

        yt = data.get("youtube") or {}
        yt_status = yt.get("status", "unconfigured")
        lines.extend([
            "",
            "------------------------------------------",
            "📺 [1] YouTube Shorts 配信ステータス",
            "------------------------------------------",
        ])
        if yt_status in ("uploaded", "dry_run"):
            pmode = yt.get("privacy_mode", "unlisted")
            if pmode == "scheduled":
                disp_time = yt.get("publish_at_display") or yt.get("publish_at_jst")
                lines.append("状態: ⏰ 米国ゴールデンタイム自動公開予約済")
                lines.append(f"公開予定: {disp_time}")
                lines.append("（※問題なければ放置で自動公開されます。停止・修正する場合のみ下のStudioを開いてください）")
            elif pmode == "unlisted":
                lines.append("状態: 🔒 限定公開でアップロード済み（確認後、Studioから公開へ切替）")
            elif pmode == "public":
                lines.append("状態: 🌍 公開済み")
            else:
                lines.append(f"状態: {pmode}")
            if yt.get("watch_url"):
                lines.append(f"▶ プレビュー再生 : {yt['watch_url']}")
            if yt.get("studio_url"):
                lines.append(f"⚙️ YouTube Studio: {yt['studio_url']}")
        else:
            lines.append(
                f"状態: 未アップロード ({yt_status}) — `python auth_setup.py --channel {ch.channel_id}` で自動連携できます"
            )

        yt_cmt = data.get("youtube_comment") or {}
        if yt_cmt or social.get("engagement_comment"):
            lines.extend([
                "",
                "------------------------------------------",
                "💬 [2] 投稿主の議論誘発コメント（視聴維持率＆登録率ブースト）",
                "------------------------------------------",
            ])
            c_st = yt_cmt.get("status", "not_run")
            if c_st == "posted":
                lines.append("状態: ✅ YouTube Data API で自動書き込み完了（1件目コメントとして表示中）")
                lines.append("（※ピン固定したい場合のみ上のStudioリンクから1タップ固定）")
            elif c_st == "dry_run":
                lines.append("状態: 🧪 ドライラン（本番時は自動書き込み）")
            elif c_st == "skipped_scope":
                lines.append(
                    f"状態: ⚠️ コメント権限(youtube.force-ssl)未付与のためスキップ — "
                    f"`python auth_setup.py --channel {ch.channel_id}` の再実行で自動化できます"
                )
            elif c_st != "not_run":
                lines.append(f"状態: {c_st} ({yt_cmt.get('reason', '')})")
            if social.get("engagement_comment"):
                lines.append(f"投稿文: {social['engagement_comment']}")

        gd = data.get("gdrive_tiktok") or {}
        tt_api = data.get("tiktok") or {}
        tt_st = tt_api.get("status", "")
        if tt_st and tt_st not in ("disabled_youtube_only", "manual_via_muse_drive"):
            lines.extend([
                "",
                "------------------------------------------",
                "📱 [3] TikTok 自動配信ステータス",
                "------------------------------------------",
            ])
            if tt_st in ("queued_us_prime", "queued_us_prime_dry_run"):
                lines.append("状態: ⏰ 米国ゴールデンタイム自動投稿キュー待機中")
                lines.append(f"公開予定: {tt_api.get('publish_at_display', '')}")
            elif tt_st == "uploaded":
                lines.append(
                    f"状態: 📲 TikTok自動送信完了 (mode={tt_api.get('mode')}, privacy={tt_api.get('privacy_level', 'INBOX')})"
                )
                if tt_api.get("note"):
                    lines.append(f"補足: {tt_api['note']}")
        if gd.get("view_url"):
            lines.append(f"📥 バックアップMP4 (Google Drive): {gd['view_url']}")

        if social.get("x_intent_url"):
            lines.extend([
                "",
                "------------------------------------------",
                "𝕏 [4] X (旧Twitter) ワンタップ投稿",
                "------------------------------------------",
                f"🐦 投稿画面を開く: {social['x_intent_url']}",
            ])

        rem = data.get("remaining_topics")
        if rem is not None:
            warn = " ⚠️残りわずか（自動補充対象）" if int(rem) <= 3 else ""
            lines.extend([
                "",
                "------------------------------------------",
                f"📚 [5] 未使用トピック在庫 ({ch.channel_id}): 残り {rem} 件{warn}",
                "------------------------------------------",
            ])

    if data:
        lines.extend([
            "",
            "--- 詳細データ (JSON) ---",
            json.dumps(data, indent=2, ensure_ascii=False),
        ])

    return "\n".join(lines)


def send_muse_email(
    event: str,
    title: str,
    message: str,
    now_jst: str,
    data: dict,
    attachments: list[str] | None = None,
    channel: str | ChannelConfig | None = None,
) -> bool:
    """Gmail SMTP経由でMuse専用アドレス（@muse.ai）へ司令塔カードを送信する"""
    ch = _resolve_ch(channel)
    to_addr = ch.get_shared_env("MUSE_EMAIL_TO")
    gmail_user = ch.get_shared_env("GMAIL_USER")
    app_pass = "".join(ch.get_shared_env("GMAIL_APP_PASSWORD").split())

    if not (to_addr and gmail_user and app_pass):
        return False

    for key, val in (("MUSE_EMAIL_TO", to_addr), ("GMAIL_USER", gmail_user), ("GMAIL_APP_PASSWORD", app_pass)):
        if not val.isascii():
            print(f"  [Muse Email Error] .env の {key} に全角文字または日本語が含まれています。半角で入力してください。", flush=True)
            return False

    msg = EmailMessage()
    msg["Subject"] = f"[{ch.display_name}/{event}] {title}"
    msg["From"] = gmail_user
    msg["To"] = to_addr
    msg.set_content(format_muse_cockpit_body(event, title, message, now_jst, data, ch))

    for file_str in attachments or []:
        fp = Path(file_str)
        if not fp.exists() or not fp.is_file():
            continue
        mime_type, _ = mimetypes.guess_type(str(fp))
        maintype, subtype = (mime_type or "application/octet-stream").split("/", 1)
        msg.add_attachment(
            fp.read_bytes(),
            maintype=maintype,
            subtype=subtype,
            filename=fp.name,
        )

    try:
        context = ssl.create_default_context()
        # Windows日本語PC名によるASCIIエンコードエラー防止のため local_hostname="localhost" を厳守
        with smtplib.SMTP_SSL(
            "smtp.gmail.com", 465, local_hostname="localhost", timeout=30, context=context
        ) as server:
            server.login(gmail_user, app_pass)
            server.send_message(msg)
        print(f"  [Muse Email] 送信完了 ({ch.display_name}) -> {to_addr}", flush=True)
        return True
    except Exception as e:
        print(f"  [Muse Email Warning] 送信失敗（ローカル報告ファイルには保存済み）: {e}", flush=True)
        return False


def send_management_report(
    event: str,
    title: str,
    message: str,
    data: dict | None = None,
    attachments: list[str] | None = None,
    channel: str | ChannelConfig | None = None,
) -> None:
    """Muse等の管理システムへ報告（ローカルJSON保存 ＋ Museメール送信 ＋ 任意Webhook）"""
    ch = _resolve_ch(channel)
    report_path = ch.output_dir / "muse_report.json"
    history_path = ch.output_dir / "muse_report_history.jsonl"

    now_jst = datetime.now(JST).strftime("%Y-%m-%d %H:%M:%S JST")
    details = dict(data or {})
    details.setdefault("channel_id", ch.channel_id)
    details.setdefault("channel_name", ch.display_name)
    report = {
        "channel_id": ch.channel_id,
        "event": event,
        "title": title,
        "message": message,
        "timestamp_jst": now_jst,
        "data": details,
    }

    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    with open(history_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(report, ensure_ascii=False) + "\n")

    print(f"\n[Report -> Management ({ch.display_name})] {event}: {title}", flush=True)
    print(f"  {message}", flush=True)
    print(f"  Saved to: {report_path}", flush=True)

    send_muse_email(event, title, message, now_jst, details, attachments=attachments, channel=ch)

    webhook_url = ch.get_shared_env("MANAGEMENT_WEBHOOK_URL")
    if not webhook_url:
        return

    token = ch.get_shared_env("MANAGEMENT_WEBHOOK_TOKEN")
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    if "discord.com/api/webhooks" in webhook_url or "discordapp.com/api/webhooks" in webhook_url:
        payload = {"content": f"**[{ch.display_name}/{event}] {title}**\n{message}\n`{now_jst}`"}
    elif "hooks.slack.com" in webhook_url:
        payload = {"text": f"*[{ch.display_name}/{event}] {title}*\n{message} ({now_jst})"}
    else:
        payload = report

    try:
        res = requests.post(webhook_url, json=payload, headers=headers, timeout=15)
        res.raise_for_status()
        print("  [Webhook] 送信完了", flush=True)
    except Exception as e:
        print(f"  [Webhook Warning] 送信失敗: {e}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Muse司令塔への通知接続テスト")
    parser.add_argument("--channel", type=str, default=None, help="対象チャンネルID")
    parser.add_argument("--test", action="store_true", help="テスト用司令塔ブリーフィングカードを送信する")
    args = parser.parse_args()

    ch_cfg = get_channel(args.channel)
    if args.test:
        send_management_report(
            event="cockpit_test",
            title=f"Muse司令塔 接続テスト完了 ({ch_cfg.display_name})",
            message=f"チャンネル `{ch_cfg.channel_id}` からの通知接続が正常に機能しています。",
            data={
                "title": f"{ch_cfg.brand_name} Sample Episode",
                "series_badge": f"{ch_cfg.series_prefix} #01",
                "durations": {"youtube_sec": 40.2},
                "youtube": {
                    "status": "dry_run",
                    "privacy_mode": "scheduled",
                    "publish_at_display": f"Today {ch_cfg.weekday_publish_et} ET",
                    "watch_url": "https://youtube.com/shorts/TEST_PREVIEW",
                    "studio_url": "https://studio.youtube.com/video/TEST_PREVIEW/edit",
                },
                "youtube_comment": {"status": "dry_run"},
                "social_pack": {
                    "hook_line": "Sample scroll-stopping hook line.",
                    "engagement_comment": "Be honest — A or B? Drop your vote below!",
                    "x_intent_url": "https://x.com/intent/post?text=Test",
                },
                "remaining_topics": 10,
            },
            channel=ch_cfg,
        )
    else:
        print(json.dumps(load_state(ch_cfg), indent=2, ensure_ascii=False))
