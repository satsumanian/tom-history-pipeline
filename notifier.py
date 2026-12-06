import json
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
    if STATE_PATH.exists():
        try:
            return json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def save_state(stage: str, status: str, details: dict | None = None) -> dict:
    now_jst = datetime.now(JST).strftime("%Y-%m-%d %H:%M:%S JST")
    state = {
        "updated_at_jst": now_jst,
        "stage": stage,
        "status": status,
        "details": details or {},
    }
    STATE_PATH.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    return state


def send_muse_email(event: str, title: str, message: str, now_jst: str, data: dict) -> None:
    """Gmail SMTP経由でMuse専用アドレス（@muse.ai）へ構造化レポートを送信"""
    to_addr = os.environ.get("MUSE_EMAIL_TO", "").strip()
    gmail_user = os.environ.get("GMAIL_USER", "").strip()
    app_pass = "".join(os.environ.get("GMAIL_APP_PASSWORD", "").split())

    if not (to_addr and gmail_user and app_pass):
        return

    for key, val in (("MUSE_EMAIL_TO", to_addr), ("GMAIL_USER", gmail_user), ("GMAIL_APP_PASSWORD", app_pass)):
        if not val.isascii():
            print(f"  [Muse Email Error] .env の {key} に全角文字または日本語が含まれています。半角で入力してください。", flush=True)
            return

    msg = EmailMessage()
    msg["Subject"] = f"[TomHistory/{event}] {title}"
    msg["From"] = gmail_user
    msg["To"] = to_addr

    body_lines = [
        f"イベント: {event}",
        f"時刻: {now_jst}",
        "",
        message,
    ]
    if data:
        body_lines.extend([
            "",
            "--- 詳細データ (JSON) ---",
            json.dumps(data, indent=2, ensure_ascii=False),
        ])
    msg.set_content("\n".join(body_lines))

    try:
        context = ssl.create_default_context()
        with smtplib.SMTP_SSL(
            "smtp.gmail.com", 465, local_hostname="localhost", timeout=20, context=context
        ) as server:
            server.login(gmail_user, app_pass)
            server.send_message(msg)
        print(f"  [Muse Email] 送信完了 -> {to_addr}", flush=True)
    except Exception as e:
        print(f"  [Muse Email Warning] 送信失敗（ローカル報告ファイルには保存済み）: {e}", flush=True)


def send_management_report(event: str, title: str, message: str, data: dict | None = None) -> None:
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
    send_muse_email(event, title, message, now_jst, details)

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