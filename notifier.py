"""Muse司令塔通知・パイプライン状態管理モジュール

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

load_dotenv()

ROOT = Path(__file__).parent
OUTPUT_DIR = ROOT / "output"
OUTPUT_DIR.mkdir(exist_ok=True)

STATE_PATH = OUTPUT_DIR / "pipeline_state.json"
REPORT_PATH = OUTPUT_DIR / "muse_report.json"
REPORT_HISTORY_PATH = OUTPUT_DIR / "muse_report_history.jsonl"

# クォータ上限によるクリーン一時停止を表す専用終了コード（EX_TEMPFAIL）
EXIT_QUOTA_PAUSED = 75

JST = timezone(timedelta(hours=9))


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


def load_state() -> dict:
    """現在のパイプライン実行ステージ状態をファイルから読み込む"""
    if STATE_PATH.exists():
        try:
            return json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def save_state(stage: str, status: str, details: dict | None = None) -> dict:
    """パイプラインの現在ステージと状態をJSONへ保存する"""
    now_jst = datetime.now(JST).strftime("%Y-%m-%d %H:%M:%S JST")
    state = {
        "updated_at_jst": now_jst,
        "stage": stage,
        "status": status,
        "details": details or {},
    }
    STATE_PATH.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    return state


def format_muse_cockpit_body(event: str, title: str, message: str, now_jst: str, data: dict) -> str:
    """スマホのMuseキャンバス上で一目で確認・ワンタップ操作できる司令塔カードを整形する"""
    lines = [
        "==========================================",
        f"🛰️ Muse 司令塔レポート [{event}]",
        f"時刻: {now_jst}",
        "==========================================",
        message,
    ]

    social = data.get("social_pack")
    if isinstance(social, dict):
        durs = data.get("durations") or {}
        yt_s = durs.get("youtube_sec")
        tt_s = durs.get("tiktok_sec")
        tt_badge = " (1分超収益化OK ✅)" if (isinstance(tt_s, (int, float)) and tt_s >= 60.0) else ""

        lines.extend([
            "",
            "------------------------------------------",
            "🎬 エピソード概要",
            "------------------------------------------",
            f"タイトル : {data.get('title', title)}",
            f"0秒フック: \"{social.get('hook_line', '')}\"",
            f"動画尺   : YouTube {yt_s or '-'}秒 / TikTok {tt_s or '-'}秒{tt_badge}",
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
                lines.append(f"状態: ⏰ 米国ゴールデンタイム自動公開予約済")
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
            lines.append(f"状態: 未アップロード ({yt_status}) — `python auth_setup.py` で自動連携できます")

        gd = data.get("gdrive_tiktok") or {}
        tt_api = data.get("tiktok") or {}
        tt_st = tt_api.get("status", "")
        lines.extend([
            "",
            "------------------------------------------",
            "📱 [2] TikTok (1分超え収益化版) 自動配信ステータス",
            "------------------------------------------",
        ])
        if tt_st in ("queued_us_prime", "queued_us_prime_dry_run"):
            lines.append(f"状態: ⏰ 米国ゴールデンタイム自動投稿キュー待機中")
            lines.append(f"公開予定: {tt_api.get('publish_at_display', '')}")
            lines.append("（※放置で上記時刻に GitHub Actions が TikTok へ自動投稿します）")
        elif tt_st == "uploaded":
            lines.append(
                f"状態: 📲 TikTok自動送信完了 (mode={tt_api.get('mode')}, privacy={tt_api.get('privacy_level', 'INBOX')})"
            )
            if tt_api.get("note"):
                lines.append(f"補足: {tt_api['note']}")
        else:
            lines.append("状態: Google Drive 経由の手動ワンタップ投稿モード（TikTok API キー設定で完全自動化も可能）")
        if gd.get("view_url"):
            lines.append(f"📥 バックアップ/確認用MP4 (Google Drive): {gd['view_url']}")
        lines.extend([
            "",
            "📋 【TikTok キャプション】",
            social.get("tiktok_caption", ""),
        ])

        if social.get("x_intent_url"):
            lines.extend([
                "",
                "------------------------------------------",
                "𝕏 [3] X (旧Twitter) ワンタップ投稿",
                "------------------------------------------",
                f"🐦 投稿画面を開く: {social['x_intent_url']}",
            ])

        rem = data.get("remaining_topics")
        if rem is not None:
            warn = " ⚠️残りわずか（自動補充対象）" if int(rem) <= 3 else ""
            lines.extend([
                "",
                "------------------------------------------",
                f"📚 [4] 未使用トピック在庫: 残り {rem} 件{warn}",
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
) -> bool:
    """Gmail SMTP経由でMuse専用アドレス（@muse.ai）へ司令塔カードを送信する"""
    to_addr = os.environ.get("MUSE_EMAIL_TO", "").strip()
    gmail_user = os.environ.get("GMAIL_USER", "").strip()
    app_pass = "".join(os.environ.get("GMAIL_APP_PASSWORD", "").split())

    if not (to_addr and gmail_user and app_pass):
        return False

    for key, val in (("MUSE_EMAIL_TO", to_addr), ("GMAIL_USER", gmail_user), ("GMAIL_APP_PASSWORD", app_pass)):
        if not val.isascii():
            print(f"  [Muse Email Error] .env の {key} に全角文字または日本語が含まれています。半角で入力してください。", flush=True)
            return False

    msg = EmailMessage()
    msg["Subject"] = f"[GeoMystery/{event}] {title}"
    msg["From"] = gmail_user
    msg["To"] = to_addr
    msg.set_content(format_muse_cockpit_body(event, title, message, now_jst, data))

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
        print(f"  [Muse Email] 送信完了 -> {to_addr}", flush=True)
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
) -> None:
    """Muse等の管理システムへ報告（ローカルJSON保存 ＋ Museメール送信 ＋ 任意Webhook）"""
    now_jst = datetime.now(JST).strftime("%Y-%m-%d %H:%M:%S JST")
    details = data or {}
    report = {
        "event": event,
        "title": title,
        "message": message,
        "timestamp_jst": now_jst,
        "data": details,
    }

    # 1. ローカルレポート＆履歴を保存
    REPORT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    with open(REPORT_HISTORY_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(report, ensure_ascii=False) + "\n")

    print(f"\n[Report -> Management] {event}: {title}", flush=True)
    print(f"  {message}", flush=True)
    print(f"  Saved to: {REPORT_PATH}", flush=True)

    # 2. Museメール（@muse.ai）へ送信
    send_muse_email(event, title, message, now_jst, details, attachments=attachments)

    # 3. Webhook URLが設定されている場合のみ追加送信
    webhook_url = os.environ.get("MANAGEMENT_WEBHOOK_URL", "").strip()
    if not webhook_url:
        return

    token = os.environ.get("MANAGEMENT_WEBHOOK_TOKEN", "").strip()
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    if "discord.com/api/webhooks" in webhook_url or "discordapp.com/api/webhooks" in webhook_url:
        payload = {"content": f"**[{event}] {title}**\n{message}\n`{now_jst}`"}
    elif "hooks.slack.com" in webhook_url:
        payload = {"text": f"*[{event}] {title}*\n{message} ({now_jst})"}
    else:
        payload = report

    try:
        res = requests.post(webhook_url, json=payload, headers=headers, timeout=15)
        res.raise_for_status()
        print("  [Webhook] 送信完了", flush=True)
    except Exception as e:
        print(f"  [Webhook Warning] 送信失敗（ローカル報告ファイルには保存済み）: {e}", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Muse司令塔メール疎通テスト")
    parser.add_argument("--test", action="store_true", help="テスト用の司令塔ブリーフィングカードをMuseへ送信する")
    args = parser.parse_args()

    if args.test:
        send_management_report(
            event="cockpit_test",
            title="Muse司令塔 接続テスト完了",
            message="自動投稿パイプラインから Muse (@muse.ai) へのブリーフィング通知が正常に機能しています。",
            data={
                "title": "The Only Land on Earth No Country Wants",
                "durations": {"youtube_sec": 41.8, "tiktok_sec": 66.5},
                "youtube": {
                    "status": "dry_run",
                    "privacy_mode": "scheduled",
                    "publish_at_jst": "2026-12-08 21:00 JST",
                    "watch_url": "https://youtube.com/shorts/TEST_PREVIEW",
                    "studio_url": "https://studio.youtube.com/video/TEST_PREVIEW/edit",
                },
                "gdrive_tiktok": {
                    "status": "dry_run",
                    "view_url": "https://drive.google.com/file/d/TEST_DRIVE_FILE/view",
                },
                "social_pack": {
                    "hook_line": "There is ONE patch of free land on Earth that literally NO country wants.",
                    "tiktok_caption": "There is ONE patch of free land on Earth that literally NO country wants.\n\n#geography #history #mapmystery #didyouknow",
                    "x_intent_url": "https://x.com/intent/post?text=There%20is%20ONE%20patch%20of%20free%20land%20on%20Earth",
                },
                "remaining_topics": 15,
            },
        )


if __name__ == "__main__":
    main()
