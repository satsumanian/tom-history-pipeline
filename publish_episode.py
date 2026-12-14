"""Step 4: 米国ゴールデンタイム基準・マルチプラットフォーム完全自動配信＆Muse司令塔連携モジュール

1. 米国視聴者ピーク時間自動計算 (`America/New_York` 基準・夏時間EDT/冬時間EST自動追従)
   - 米国平日 (月〜金): 17:15 ET (東海岸・中部の終業/放課後ラッシュ〜西海岸夕方ピークまで連続波及)
   - 米国週末 (土・日): 15:15 ET (東海岸15時〜西海岸12時の全米同時アクティブ帯)
2. YouTube Shorts (`output/final_youtube.mp4`) を YouTube Data API v3 で米国ピーク時刻へ自動公開予約 (`publishAt`)
3. TikTok 1分超え版 (`output/final_tiktok.mp4`) の完全自動投稿エンジン
   - ルートA (完全無料・公式直結): TikTok Content Posting API v2 (`creator_info/query` 事前検証 + `PUBLIC_TO_EVERYONE` 自動公開 / 審査中は自動でアプリ通知 `inbox` へ安全フォールバック + トークンローテーション永続化)
   - ルートB (審査待ちゼロブリッジ): Upload-Post API (`UPLOAD_POST_API_KEY` 設定時)
   - 夕方(17:15 JST)の生成時は米国深夜(3:30 AM ET)での即時投稿を避けて予約キューへ保存し、
     米国ゴールデンタイム到来時に `--flush-scheduled-tiktok` で自動公開する2段階クラウド配信に対応。
4. Google Drive バックアップ保存・X ワンタップ投稿URL・Muse司令塔ブリーフィングカード送信。
"""

import argparse
import json
import os
import time
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from dotenv import load_dotenv
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

from notifier import JST, save_state, send_management_report
from tiktok_token_store import (
    ENC_TOKEN_PATH,
    TikTokAuthExpiredError,
    exchange_refresh_token,
    load_encrypted_tiktok_token,
)

load_dotenv()

ROOT = Path(__file__).parent
OUTPUT_DIR = ROOT / "output"
SCRIPT_PATH = OUTPUT_DIR / "script.json"
TIMELINE_YT_PATH = OUTPUT_DIR / "timeline_youtube.json"
TIMELINE_TT_PATH = OUTPUT_DIR / "timeline_tiktok.json"
TIMELINE_SINGLE_PATH = OUTPUT_DIR / "timeline.json"
RECEIPT_PATH = OUTPUT_DIR / "publish_receipt.json"
PENDING_TIKTOK_PATH = OUTPUT_DIR / "pending_tiktok_publish.json"
TIKTOK_TOKEN_STATE_PATH = OUTPUT_DIR / "tiktok_token_state.json"

GOOGLE_TOKEN_URI = "https://oauth2.googleapis.com/token"
DEFAULT_DRIVE_FOLDER_NAME = "GeoMystery_AutoUploads"


def has_google_credentials() -> bool:
    """Google OAuth 3点セットが環境変数に設定されているか判定する"""
    return all(
        bool(os.environ.get(k, "").strip())
        for k in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN")
    )


def has_tiktok_official_credentials() -> bool:
    """TikTok Content Posting API v2 認証情報が設定されているか判定する"""
    has_refresh = (
        bool(os.environ.get("TIKTOK_REFRESH_TOKEN", "").strip())
        or TIKTOK_TOKEN_STATE_PATH.exists()
        or ENC_TOKEN_PATH.exists()
    )
    return (
        bool(os.environ.get("TIKTOK_CLIENT_KEY", "").strip())
        and bool(os.environ.get("TIKTOK_CLIENT_SECRET", "").strip())
        and has_refresh
    )


def has_upload_post_credentials() -> bool:
    """審査不要ブリッジ Upload-Post API の認証情報が設定されているか判定する"""
    return bool(os.environ.get("UPLOAD_POST_API_KEY", "").strip()) and bool(
        os.environ.get("UPLOAD_POST_USER", "").strip()
    )


def has_any_tiktok_auto_credentials() -> bool:
    """TikTok 自動投稿（公式API または Upload-Post ブリッジ）が利用可能か判定する"""
    return has_tiktok_official_credentials() or has_upload_post_credentials()


def build_google_credentials() -> Credentials:
    """Refresh Token から有効な Google OAuth Credentials を構築・自動更新する"""
    creds = Credentials(
        token=None,
        refresh_token=os.environ["GOOGLE_REFRESH_TOKEN"].strip(),
        token_uri=GOOGLE_TOKEN_URI,
        client_id=os.environ["GOOGLE_CLIENT_ID"].strip(),
        client_secret=os.environ["GOOGLE_CLIENT_SECRET"].strip(),
    )
    creds.refresh(Request())
    return creds


def _parse_hm(raw: str, default_h: int, default_m: int) -> tuple[int, int]:
    try:
        hh, mm = [int(x) for x in raw.strip().split(":", 1)]
        return hh, mm
    except Exception:
        return default_h, default_m


def compute_us_prime_publish_time() -> dict:
    """米国視聴者の再生数が最も伸びるゴールデンタイム（夏時間EDT/冬時間EST・平日/週末対応）を算出する"""
    tz_name = os.environ.get("TARGET_PUBLISH_TIMEZONE", "America/New_York").strip() or "America/New_York"
    try:
        us_tz = ZoneInfo(tz_name)
    except Exception:
        us_tz = timezone(timedelta(hours=-5))

    wk_h, wk_m = _parse_hm(os.environ.get("US_PUBLISH_AT_WEEKDAY", "17:15"), 17, 15)
    we_h, we_m = _parse_hm(os.environ.get("US_PUBLISH_AT_WEEKEND", "15:15"), 15, 15)

    try:
        min_hours = float(os.environ.get("YOUTUBE_MIN_REVIEW_HOURS", "2.0"))
    except Exception:
        min_hours = 2.0

    now_utc = datetime.now(timezone.utc)
    now_us = now_utc.astimezone(us_tz)
    min_ready_utc = now_utc + timedelta(hours=max(0.25, min_hours))

    # 今日または明日の米国スロットのうち、最低レビュー猶予時間を満たす直近のゴールデンタイムを選択
    selected_us = None
    for day_offset in range(0, 3):
        cand_date = (now_us + timedelta(days=day_offset)).date()
        is_weekend = cand_date.weekday() >= 5
        hh, mm = (we_h, we_m) if is_weekend else (wk_h, wk_m)
        cand_us = datetime(cand_date.year, cand_date.month, cand_date.day, hh, mm, 0, tzinfo=us_tz)
        if cand_us.astimezone(timezone.utc) >= min_ready_utc:
            selected_us = cand_us
            break

    if selected_us is None:
        selected_us = (now_utc + timedelta(hours=max(1.0, min_hours))).astimezone(us_tz)

    target_utc = selected_us.astimezone(timezone.utc)
    target_jst = selected_us.astimezone(JST)
    tz_abbr = selected_us.tzname() or "ET"
    et_str = f"{selected_us.strftime('%Y-%m-%d %H:%M')} {tz_abbr}"
    jst_str = target_jst.strftime("%Y-%m-%d %H:%M JST")

    return {
        "publish_at_utc": target_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "publish_at_et": et_str,
        "publish_at_jst": jst_str,
        "publish_at_display": f"{et_str} (日本時間 {jst_str})",
    }


def build_social_metadata(script: dict) -> dict:
    """script.json から米国視聴者向けの YouTube / TikTok / X 最適化メタデータを生成する"""
    raw_title = script.get("title", "The Strangest Border Mystery on Earth").strip()
    if "#shorts" not in raw_title.lower() and len(raw_title) <= 91:
        yt_title = f"{raw_title} #Shorts"
    else:
        yt_title = raw_title[:100]

    beats = script.get("beats", [])
    hook_line = beats[0]["line"].strip() if beats else raw_title
    region_label = script.get("region_label", "WORLD MAP")

    base_desc = script.get("youtube_description", "").strip()
    tag_block = "#Shorts #Geography #History #MapMystery #Geopolitics #DidYouKnow"
    yt_description = "\n\n".join(
        part for part in [hook_line, base_desc, f"Region: {region_label}", tag_block] if part
    )[:4900]

    tt_hashtags = "#geography #history #mapmystery #geopolitics #learntok #didyouknow #worldmap"
    tiktok_caption = f"{hook_line}\n\n{raw_title} ({region_label})\n{tt_hashtags}"

    x_base = script.get("x_post_caption", "").strip() or f"{hook_line}\n\n{raw_title}"
    return {
        "raw_title": raw_title,
        "hook_line": hook_line,
        "region_label": region_label,
        "youtube_title": yt_title,
        "youtube_description": yt_description,
        "youtube_tags": ["Shorts", "Geography", "History", "Maps", "Geopolitics", "Mystery", "Facts"],
        "tiktok_caption": tiktok_caption,
        "x_caption_base": x_base,
    }


def build_x_intent_url(x_caption_base: str, youtube_url: str | None) -> str:
    """Museから1タップでX投稿画面を開ける Intent URL を構築する"""
    text = f"{x_caption_base}\n{youtube_url}" if youtube_url else x_caption_base
    return f"https://x.com/intent/post?text={urllib.parse.quote(text[:275])}"


def _execute_resumable_upload(request, label: str) -> dict:
    """チャンク分割アップロードを実行し、一時的な5xxエラーをリトライする"""
    response = None
    retry = 0
    while response is None:
        try:
            status, response = request.next_chunk()
            if status:
                pct = int(status.progress() * 100)
                print(f"  [{label}] Uploading... {pct}%", flush=True)
        except HttpError as e:
            if e.resp.status in (500, 502, 503, 504) and retry < 4:
                retry += 1
                wait_s = 2 ** retry
                print(f"  [{label}] 一時サーバーエラー ({e.resp.status}) -> {wait_s}秒後に再試行します...", flush=True)
                time.sleep(wait_s)
                continue
            raise
    return response


def upload_to_youtube(
    creds: Credentials,
    mp4_path: Path,
    meta: dict,
    privacy_mode: str,
    us_schedule: dict | None = None,
) -> dict:
    """YouTube Data API v3 で YouTube Shorts 動画をアップロード（米国ピーク時刻へ予約公開対応）する"""
    youtube = build("youtube", "v3", credentials=creds, cache_discovery=False)
    category_id = os.environ.get("YOUTUBE_CATEGORY_ID", "27").strip() or "27"

    status_body: dict = {
        "selfDeclaredMadeForKids": False,
    }
    sched_info = None
    mode_norm = privacy_mode.lower().strip()
    if mode_norm == "scheduled":
        sched_info = us_schedule or compute_us_prime_publish_time()
        status_body["privacyStatus"] = "private"
        status_body["publishAt"] = sched_info["publish_at_utc"]
    elif mode_norm in ("public", "private", "unlisted"):
        status_body["privacyStatus"] = mode_norm
    else:
        mode_norm = "unlisted"
        status_body["privacyStatus"] = "unlisted"

    body = {
        "snippet": {
            "title": meta["youtube_title"],
            "description": meta["youtube_description"],
            "tags": meta["youtube_tags"],
            "categoryId": category_id,
            "defaultLanguage": "en",
            "defaultAudioLanguage": "en",
        },
        "status": status_body,
    }

    media = MediaFileUpload(str(mp4_path), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
    req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    print(f"[Publish/YouTube] Uploading {mp4_path.name} (mode={mode_norm})...", flush=True)
    res = _execute_resumable_upload(req, "YouTube")

    vid = res["id"]
    out = {
        "status": "uploaded",
        "privacy_mode": mode_norm,
        "video_id": vid,
        "watch_url": f"https://youtube.com/shorts/{vid}",
        "studio_url": f"https://studio.youtube.com/video/{vid}/edit",
    }
    if sched_info:
        out.update(sched_info)
    print(f"  [YouTube Done] {out['watch_url']}", flush=True)
    return out


def _ensure_drive_folder(drive, folder_name: str) -> str:
    """Google Drive 上の保存先フォルダIDを取得（未作成なら自動作成）する"""
    explicit_id = os.environ.get("GDRIVE_FOLDER_ID", "").strip()
    if explicit_id:
        return explicit_id

    q = f"mimeType='application/vnd.google-apps.folder' and name='{folder_name}' and trashed=false"
    res = drive.files().list(q=q, spaces="drive", fields="files(id, name)", pageSize=5).execute()
    files = res.get("files", [])
    if files:
        return files[0]["id"]

    created = (
        drive.files()
        .create(body={"name": folder_name, "mimeType": "application/vnd.google-apps.folder"}, fields="id")
        .execute()
    )
    return created["id"]


def upload_to_gdrive(creds: Credentials, mp4_path: Path, remote_filename: str) -> dict:
    """TikTok 1分超えMP4を Google Drive 専用フォルダへバックアップ＆スマホ確認用に保存する"""
    try:
        drive = build("drive", "v3", credentials=creds, cache_discovery=False)
        folder_id = _ensure_drive_folder(drive, DEFAULT_DRIVE_FOLDER_NAME)

        q = f"name='{remote_filename}' and '{folder_id}' in parents and trashed=false"
        existing = drive.files().list(q=q, spaces="drive", fields="files(id)", pageSize=1).execute().get("files", [])

        media = MediaFileUpload(str(mp4_path), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
        print(f"[Publish/Drive] Uploading {remote_filename} to Google Drive...", flush=True)

        if existing:
            file_id = existing[0]["id"]
            req = drive.files().update(
                fileId=file_id,
                media_body=media,
                fields="id, name, webViewLink, webContentLink",
            )
        else:
            req = drive.files().create(
                body={"name": remote_filename, "parents": [folder_id]},
                media_body=media,
                fields="id, name, webViewLink, webContentLink",
            )

        res = _execute_resumable_upload(req, "GDrive")
        fid = res["id"]
        view_url = res.get("webViewLink") or f"https://drive.google.com/file/d/{fid}/view"
        dl_url = res.get("webContentLink") or f"https://drive.google.com/uc?id={fid}&export=download"
        print(f"  [GDrive Done] {view_url}", flush=True)
        return {
            "status": "uploaded",
            "file_id": fid,
            "folder_id": folder_id,
            "view_url": view_url,
            "download_url": dl_url,
        }
    except HttpError as e:
        print(f"  [GDrive Skipped] Google Drive API 未有効またはスコープ未付与のためスキップしました ({e.resp.status})。", flush=True)
        return {"status": "skipped", "reason": f"HTTP {e.resp.status}"}
    except Exception as e:
        print(f"  [GDrive Warning] アップロード失敗（パイプラインは継続します）: {e}", flush=True)
        return {"status": "failed", "reason": str(e)}


def upload_to_tiktok_official(mp4_path: Path, caption: str) -> dict:
    """TikTok Official Content Posting API v2 で完全自動公開 (PUBLIC_TO_EVERYONE) または Inbox 通知送信を行う"""
    client_key = os.environ["TIKTOK_CLIENT_KEY"].strip()
    client_secret = os.environ["TIKTOK_CLIENT_SECRET"].strip()
    post_mode = os.environ.get("TIKTOK_POST_MODE", "auto_direct").strip().lower()
    desired_privacy = os.environ.get("TIKTOK_PRIVACY_LEVEL", "PUBLIC_TO_EVERYONE").strip().upper()

    # 単発ローテーション対応の暗号化ストア経由で access_token を取得＆新 refresh_token を即時保存
    access_token = exchange_refresh_token(client_key, client_secret)

    auth_headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json; charset=UTF-8",
    }

    # TikTok API v2 必須ステップ: creator_info/query で公開権限リスト (privacy_level_options) を確認
    creator_res = requests.post(
        "https://open.tiktokapis.com/v2/post/publish/creator_info/query/",
        headers=auth_headers,
        json={},
        timeout=30,
    )
    privacy_options: list[str] = []
    comment_disabled = False
    duet_disabled = False
    stitch_disabled = False
    if creator_res.status_code == 200:
        c_data = creator_res.json().get("data", {})
        privacy_options = c_data.get("privacy_level_options", []) or []
        comment_disabled = bool(c_data.get("comment_disabled", False))
        duet_disabled = bool(c_data.get("duet_disabled", False))
        stitch_disabled = bool(c_data.get("stitch_disabled", False))

    file_size = mp4_path.stat().st_size
    # TikTok FILE_UPLOAD 仕様: 64MB以下は1チャンク一括、64MB超は floor(file_size / chunk_size) で最終チャンクに端数を合算する
    if file_size <= 64 * 1024 * 1024:
        chunk_size = file_size
        total_chunks = 1
    else:
        chunk_size = 32 * 1024 * 1024
        total_chunks = max(1, file_size // chunk_size)

    # モード判定: 審査通過済みで PUBLIC_TO_EVERYONE が解放されていれば完全自動公開、未審査期間は自動で inbox へフォールバック
    effective_mode = post_mode
    chosen_privacy = desired_privacy
    fallback_note = ""

    if post_mode in ("auto_direct", "direct"):
        if desired_privacy in privacy_options:
            effective_mode = "direct"
            chosen_privacy = desired_privacy
        elif "PUBLIC_TO_EVERYONE" in privacy_options:
            effective_mode = "direct"
            chosen_privacy = "PUBLIC_TO_EVERYONE"
        elif post_mode == "direct" and privacy_options:
            effective_mode = "direct"
            chosen_privacy = privacy_options[0]
            fallback_note = f"アプリ未審査のため {chosen_privacy} で投稿されました"
        else:
            effective_mode = "inbox"
            fallback_note = "TikTokアプリ審査待ち期間中のためスマホ通知（下書きInbox）へ自動転送しました（審査通過後は自動で一般公開へ切り替わります）"

    if effective_mode == "direct":
        is_aigc = os.environ.get("TIKTOK_IS_AIGC", "true").strip().lower() == "true"
        init_url = "https://open.tiktokapis.com/v2/post/publish/video/init/"
        init_payload = {
            "post_info": {
                "title": caption[:2100],
                "privacy_level": chosen_privacy,
                "disable_duet": duet_disabled,
                "disable_comment": comment_disabled,
                "disable_stitch": stitch_disabled,
                "is_aigc": is_aigc,
            },
            "source_info": {
                "source": "FILE_UPLOAD",
                "video_size": file_size,
                "chunk_size": chunk_size,
                "total_chunk_count": total_chunks,
            },
        }
    else:
        init_url = "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/"
        init_payload = {
            "source_info": {
                "source": "FILE_UPLOAD",
                "video_size": file_size,
                "chunk_size": chunk_size,
                "total_chunk_count": total_chunks,
            }
        }

    print(
        f"[Publish/TikTok] Initializing TikTok API v2 (mode={effective_mode}, privacy={chosen_privacy if effective_mode == 'direct' else 'inbox'})...",
        flush=True,
    )
    init_res = requests.post(init_url, headers=auth_headers, json=init_payload, timeout=30)
    if effective_mode == "direct" and (
        init_res.status_code != 200 or "upload_url" not in init_res.json().get("data", {})
    ):
        # 審査未完了や非公開制限等で Direct Post が拒否された場合、即座に Inbox（アプリ通知下書き）へフォールバック
        print(
            f"  [TikTok Fallback] Direct Post が拒否されたため ({init_res.status_code})、スマホ通知 (Inbox) 送信へ自動切替します...",
            flush=True,
        )
        effective_mode = "inbox"
        fallback_note = "Direct Post 権限審査中または制限のため TikTokアプリ通知（下書きInbox）へ自動転送しました"
        init_res = requests.post(
            "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/",
            headers=auth_headers,
            json={
                "source_info": {
                    "source": "FILE_UPLOAD",
                    "video_size": file_size,
                    "chunk_size": chunk_size,
                    "total_chunk_count": total_chunks,
                }
            },
            timeout=30,
        )

    init_res.raise_for_status()
    init_body = init_res.json()
    init_json = init_body.get("data", {})
    if "upload_url" not in init_json:
        raise RuntimeError(f"TikTok upload_url 取得失敗: {init_body}")

    upload_url = init_json["upload_url"]
    publish_id = init_json.get("publish_id", "")

    with open(mp4_path, "rb") as f:
        offset = 0
        for idx in range(total_chunks):
            read_len = (file_size - offset) if idx == total_chunks - 1 else chunk_size
            chunk = f.read(read_len)
            start_b = offset
            end_b = offset + len(chunk) - 1
            offset += len(chunk)
            up_res = requests.put(
                upload_url,
                headers={
                    "Content-Type": "video/mp4",
                    "Content-Length": str(len(chunk)),
                    "Content-Range": f"bytes {start_b}-{end_b}/{file_size}",
                },
                data=chunk,
                timeout=120,
            )
            up_res.raise_for_status()

    # 非同期公開ステータスの確認ポーリング
    final_api_status = "PROCESSING_UPLOAD"
    if publish_id:
        for wait_s in (3, 5, 7):
            time.sleep(wait_s)
            st_res = requests.post(
                "https://open.tiktokapis.com/v2/post/publish/status/fetch/",
                headers=auth_headers,
                json={"publish_id": publish_id},
                timeout=20,
            )
            if st_res.status_code == 200:
                final_api_status = st_res.json().get("data", {}).get("status", final_api_status)
                if final_api_status in ("PUBLISH_COMPLETE", "SEND_TO_USER_INBOX", "FAILED"):
                    break

    if final_api_status == "FAILED":
        raise RuntimeError(f"TikTok サーバー側で公開処理が失敗しました (publish_id={publish_id})")

    print(f"  [TikTok Done] publish_id={publish_id} | mode={effective_mode} | status={final_api_status}", flush=True)
    result = {
        "status": "uploaded",
        "provider": "tiktok_official_v2",
        "mode": effective_mode,
        "privacy_level": chosen_privacy if effective_mode == "direct" else "INBOX_DRAFT",
        "api_status": final_api_status,
        "publish_id": publish_id,
    }
    if fallback_note:
        result["note"] = fallback_note
    return result


def upload_to_tiktok_bridge(mp4_path: Path, raw_title: str, caption: str) -> dict:
    """Upload-Post API ブリッジ経由で TikTok へ審査待ちなしの完全自動公開を行う"""
    api_key = os.environ["UPLOAD_POST_API_KEY"].strip()
    user_id = os.environ["UPLOAD_POST_USER"].strip()

    print(f"[Publish/TikTok-Bridge] Uploading {mp4_path.name} via Upload-Post API (user={user_id})...", flush=True)
    with open(mp4_path, "rb") as vf:
        res = requests.post(
            "https://api.upload-post.com/api/upload",
            headers={"Authorization": f"Apikey {api_key}"},
            data={
                "user": user_id,
                "title": raw_title[:150],
                "tiktok_title": caption[:2100],
                "platform[]": "tiktok",
            },
            files={"video": (mp4_path.name, vf, "video/mp4")},
            timeout=180,
        )
    res.raise_for_status()
    payload = res.json()
    print("  [TikTok-Bridge Done] 公開完了！", flush=True)
    return {
        "status": "uploaded",
        "provider": "upload_post_bridge",
        "mode": "direct",
        "privacy_level": "PUBLIC_TO_EVERYONE",
        "response": payload,
    }


def execute_tiktok_auto_upload(mp4_path: Path, raw_title: str, caption: str) -> dict:
    """設定されている認証方式（ブリッジ優先 or 公式API v2）で TikTok 自動投稿を実行する"""
    if has_upload_post_credentials():
        return upload_to_tiktok_bridge(mp4_path, raw_title, caption)
    if has_tiktok_official_credentials():
        return upload_to_tiktok_official(mp4_path, caption)
    return {"status": "manual_via_muse_drive"}


def should_defer_tiktok_to_us_prime() -> bool:
    """生成時刻が米国ゴールデンタイムより大幅に早い場合、TikTok直接公開を米国ピーク時刻まで待機すべきか判定する"""
    defer_flag = os.environ.get("TIKTOK_DEFER_TO_US_PRIME", "true").strip().lower() == "true"
    if not defer_flag or not has_any_tiktok_auto_credentials():
        return False
    # inbox（下書き通知）専用指定のときは即座にスマホへ届けて問題ないため待機不要
    if not has_upload_post_credentials() and os.environ.get("TIKTOK_POST_MODE", "auto_direct").strip().lower() == "inbox":
        return False
    return True


def flush_scheduled_tiktok(force_now: bool = False) -> int:
    """予約キューに待機中の TikTok 動画が米国ゴールデンタイムに達していれば自動公開を実行する"""
    if not PENDING_TIKTOK_PATH.exists():
        print("[TikTok Queue] 待機中の TikTok 予約ジョブはありません。", flush=True)
        return 0

    job = json.loads(PENDING_TIKTOK_PATH.read_text(encoding="utf-8"))
    st = job.get("status")
    if st == "failed_auth" and not force_now:
        # トークン再認証 (.enc 更新) が行われていれば自動的に再試行対象へ復帰させる
        ck = os.environ.get("TIKTOK_CLIENT_KEY", "").strip()
        cs = os.environ.get("TIKTOK_CLIENT_SECRET", "").strip()
        _, enc_updated = load_encrypted_tiktok_token(ck, cs)
        if enc_updated and enc_updated > job.get("failed_at_utc", "9"):
            print("[TikTok Queue] 新しい暗号化トークンを検知したため、保留ジョブを自動再開します！", flush=True)
            st = "queued"
        else:
            print("[TikTok Queue] トークン再認証待ち (`failed_auth`) のため重複エラー送信を抑止してスキップします。", flush=True)
            return 0

    if st not in ("queued", "failed_auth"):
        print(f"[TikTok Queue] ジョブ状態が `{st}` のためスキップします。", flush=True)
        return 0

    sched_utc_str = job["publish_at_utc"]
    sched_dt = datetime.strptime(sched_utc_str, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    now_utc = datetime.now(timezone.utc)

    # cron の起動揺らぎを考慮し、予定時刻の15分前より早ければまだ待機を継続（夏時間/冬時間の別スロット対策）
    if not force_now and now_utc < (sched_dt - timedelta(minutes=15)):
        rem_min = int((sched_dt - now_utc).total_seconds() // 60)
        print(
            f"[TikTok Queue] 米国公開予定時刻 ({job.get('publish_at_display', sched_utc_str)}) まで残り約 {rem_min} 分のため待機を継続します。",
            flush=True,
        )
        return 0

    mp4_path = Path(job["mp4_path"])
    if not mp4_path.exists():
        mp4_path = OUTPUT_DIR / "final_tiktok.mp4"
    if not mp4_path.exists():
        print("[TikTok Queue Error] final_tiktok.mp4 が見つかりません。", flush=True)
        return 1

    try:
        res = execute_tiktok_auto_upload(mp4_path, job["title"], job["tiktok_caption"])
        job["status"] = "published"
        job["published_at_utc"] = now_utc.isoformat()
        job["result"] = res
        PENDING_TIKTOK_PATH.write_text(json.dumps(job, indent=2, ensure_ascii=False), encoding="utf-8")

        send_management_report(
            event="tiktok_us_prime_published",
            title=f"TikTok 米国ゴールデンタイム自動投稿完了: {job['title']}",
            message=(
                f"Episode `{job['episode_id']}` の TikTok 1分超え動画を米国ピーク時間 "
                f"({job.get('publish_at_display')}) に自動送信しました（mode={res.get('mode')}, privacy={res.get('privacy_level')}）。"
            ),
            data={"episode_id": job["episode_id"], "tiktok": res},
        )
        return 0
    except TikTokAuthExpiredError as e:
        # 恒久的なトークン失効時はステータスを failed_auth に更新し、毎時の無限エラーメール連投を防止する
        job["status"] = "failed_auth"
        job["failed_at_utc"] = now_utc.isoformat()
        job["last_error"] = str(e)
        PENDING_TIKTOK_PATH.write_text(json.dumps(job, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[TikTok Auth Expired] {e}", flush=True)
        send_management_report(
            event="tiktok_reauth_required",
            title=f"TikTok トークン再認証が必要です: {job['title']}",
            message=(
                f"TikTok のリフレッシュトークンが失効（または Sandbox/Production キー不一致）のため自動投稿を一時保留しました。\n"
                f"手元のPCで `python tiktok_audit_portal.py` を1回実行してログイン承認し、生成される `tiktok_token_state.enc` を "
                f"`git push` すると次回から自動復旧・半永久的に自動更新されます。\n詳細: {e}"
            ),
            data={"episode_id": job["episode_id"], "error": str(e)},
        )
        return 0
    except Exception as e:
        print(f"[TikTok Queue Error] 自動投稿失敗: {e}", flush=True)
        send_management_report(
            event="tiktok_publish_warning",
            title=f"TikTok 自動投稿エラー: {job['title']}",
            message=f"TikTok API 送信中にエラーが発生しました（前日夕方の Muse カード内の Google Drive リンクから手動投稿も可能です）: {e}",
            data={"episode_id": job["episode_id"], "error": str(e)},
        )
        return 1


def cancel_scheduled_tiktok() -> None:
    """待機中の TikTok 予約公開ジョブをキャンセルする（Muse確認後の緊急停止用）"""
    if PENDING_TIKTOK_PATH.exists():
        job = json.loads(PENDING_TIKTOK_PATH.read_text(encoding="utf-8"))
        job["status"] = "cancelled"
        PENDING_TIKTOK_PATH.write_text(json.dumps(job, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[TikTok Queue] Episode `{job.get('episode_id')}` の TikTok 予約公開をキャンセルしました。", flush=True)
        send_management_report(
            event="tiktok_schedule_cancelled",
            title=f"TikTok 予約公開をキャンセルしました: {job.get('title', '')}",
            message="ユーザー指定により待機中の TikTok 自動公開を停止しました。",
            data=job,
        )
    else:
        print("[TikTok Queue] キャンセル対象の待機ジョブはありません。", flush=True)


def load_existing_receipt(episode_id: str) -> dict:
    """同一エピソードのアップロード済みレシートを読み込む（二重投稿防止）"""
    if RECEIPT_PATH.exists():
        try:
            rec = json.loads(RECEIPT_PATH.read_text(encoding="utf-8"))
            if rec.get("episode_id") == episode_id:
                return rec
        except Exception:
            pass
    return {}


def count_remaining_topics(exclude_episode_id: str | None = None) -> int:
    """今話完了時点での topics.json の未使用トピック残数を集計する"""
    tp = ROOT / "topics.json"
    if not tp.exists():
        return 0
    topics = json.loads(tp.read_text(encoding="utf-8"))
    return sum(1 for t in topics if not t.get("used") and t.get("id") != exclude_episode_id)


def main():
    parser = argparse.ArgumentParser(description="米国ゴールデンタイム基準・YouTube Shorts & TikTok 完全自動配信")
    parser.add_argument("--dry-run", action="store_true", help="APIアップロードを行わず米国予約時刻とMuseカードを検証する")
    parser.add_argument("--force", action="store_true", help="既存レシートがあっても強制的に再アップロードする")
    parser.add_argument(
        "--flush-scheduled-tiktok",
        action="store_true",
        help="予約キューに待機中の TikTok 動画が米国ゴールデンタイムに達していれば自動公開する",
    )
    parser.add_argument(
        "--force-tiktok-now",
        action="store_true",
        help="--flush-scheduled-tiktok 時に予定時刻を待たず今すぐ TikTok へ自動投稿する",
    )
    parser.add_argument(
        "--cancel-scheduled-tiktok",
        action="store_true",
        help="待機中の TikTok 自動公開予約をキャンセルする",
    )
    parser.add_argument(
        "--privacy",
        choices=["scheduled", "unlisted", "public", "private"],
        default=None,
        help="YouTube公開モードを上書き指定する",
    )
    args = parser.parse_args()

    if args.cancel_scheduled_tiktok:
        cancel_scheduled_tiktok()
        return

    if args.flush_scheduled_tiktok:
        raise SystemExit(flush_scheduled_tiktok(force_now=args.force_tiktok_now))

    if not SCRIPT_PATH.exists():
        raise FileNotFoundError("output/script.json が見つかりません。先に台本・動画生成を実行してください。")

    script = json.loads(SCRIPT_PATH.read_text(encoding="utf-8"))
    episode_id = script["episode_id"]
    meta = build_social_metadata(script)
    privacy_mode = args.privacy or os.environ.get("YOUTUBE_PRIVACY_MODE", "scheduled").strip() or "scheduled"
    us_schedule = compute_us_prime_publish_time()

    yt_mp4 = OUTPUT_DIR / "final_youtube.mp4"
    if not yt_mp4.exists():
        yt_mp4 = OUTPUT_DIR / "final.mp4"
    tt_mp4 = OUTPUT_DIR / "final_tiktok.mp4"
    if not tt_mp4.exists():
        tt_mp4 = OUTPUT_DIR / "final.mp4"

    yt_sec = None
    if TIMELINE_YT_PATH.exists():
        yt_sec = round(json.loads(TIMELINE_YT_PATH.read_text(encoding="utf-8"))["total_duration_ms"] / 1000.0, 2)
    tt_tl_p = TIMELINE_TT_PATH if TIMELINE_TT_PATH.exists() else TIMELINE_SINGLE_PATH
    tt_sec = round(json.loads(tt_tl_p.read_text(encoding="utf-8"))["total_duration_ms"] / 1000.0, 2) if tt_tl_p.exists() else None

    receipt = {} if args.force else load_existing_receipt(episode_id)
    receipt["episode_id"] = episode_id
    receipt["title"] = meta["raw_title"]
    receipt["us_prime_schedule"] = us_schedule

    save_state("publish", "running", {"episode_id": episode_id, "privacy_mode": privacy_mode, "us_schedule": us_schedule})

    if args.dry_run:
        sched_preview = us_schedule if privacy_mode == "scheduled" else {}
        receipt["youtube"] = {
            "status": "dry_run",
            "privacy_mode": privacy_mode,
            "watch_url": "https://youtube.com/shorts/DRY_RUN_ID",
            "studio_url": "https://studio.youtube.com/video/DRY_RUN_ID/edit",
            **sched_preview,
        }
        receipt["gdrive_tiktok"] = {
            "status": "dry_run",
            "view_url": "https://drive.google.com/file/d/DRY_RUN_DRIVE_ID/view",
        }
        receipt["tiktok"] = {
            "status": "queued_us_prime_dry_run",
            "mode": os.environ.get("TIKTOK_POST_MODE", "auto_direct"),
            "publish_at_display": us_schedule["publish_at_display"],
        }
    else:
        # 1. Google (YouTube Shorts 米国ゴールデンタイム予約 + Google Drive バックアップ)
        if has_google_credentials():
            creds = build_google_credentials()
            if receipt.get("youtube", {}).get("status") == "uploaded":
                print(f"[Publish/YouTube] 既にアップロード済みのためスキップします: {receipt['youtube'].get('watch_url')}", flush=True)
            elif yt_mp4.exists():
                receipt["youtube"] = upload_to_youtube(creds, yt_mp4, meta, privacy_mode, us_schedule=us_schedule)
            else:
                receipt["youtube"] = {"status": "skipped", "reason": "MP4 file missing"}

            if receipt.get("gdrive_tiktok", {}).get("status") == "uploaded":
                print(f"[Publish/Drive] 既にアップロード済みのためスキップします: {receipt['gdrive_tiktok'].get('view_url')}", flush=True)
            elif tt_mp4.exists():
                receipt["gdrive_tiktok"] = upload_to_gdrive(creds, tt_mp4, f"{episode_id}_tiktok_1min.mp4")
        else:
            print(
                "[Publish] GOOGLE_CLIENT_ID / SECRET / REFRESH_TOKEN が未設定のため YouTube・Drive 自動アップロードをスキップしました。",
                flush=True,
            )
            receipt.setdefault("youtube", {"status": "unconfigured"})
            receipt.setdefault("gdrive_tiktok", {"status": "unconfigured"})

        # 2. TikTok 完全自動投稿（米国ゴールデンタイム予約キュー または 即時送信）
        if has_any_tiktok_auto_credentials() and tt_mp4.exists():
            if receipt.get("tiktok", {}).get("status") in ("uploaded", "queued_us_prime"):
                print(f"[Publish/TikTok] 既に処理済み ({receipt['tiktok']['status']}) のためスキップします。", flush=True)
            elif privacy_mode == "scheduled" and should_defer_tiktok_to_us_prime():
                pending_job = {
                    "status": "queued",
                    "episode_id": episode_id,
                    "title": meta["raw_title"],
                    "mp4_path": str(tt_mp4),
                    "tiktok_caption": meta["tiktok_caption"],
                    **us_schedule,
                }
                PENDING_TIKTOK_PATH.write_text(json.dumps(pending_job, indent=2, ensure_ascii=False), encoding="utf-8")
                print(
                    f"[Publish/TikTok] 米国ゴールデンタイム ({us_schedule['publish_at_display']}) の自動公開キューへ登録しました！",
                    flush=True,
                )
                receipt["tiktok"] = {
                    "status": "queued_us_prime",
                    "mode": os.environ.get("TIKTOK_POST_MODE", "auto_direct"),
                    **us_schedule,
                }
            else:
                try:
                    receipt["tiktok"] = execute_tiktok_auto_upload(tt_mp4, meta["raw_title"], meta["tiktok_caption"])
                except Exception as e:
                    print(f"  [TikTok Warning] API送信失敗（Google Drive経由のスマホ投稿は利用可能）: {e}", flush=True)
                    receipt["tiktok"] = {"status": "failed", "reason": str(e)}
        else:
            receipt.setdefault("tiktok", {"status": "manual_via_muse_drive"})

    yt_url = receipt.get("youtube", {}).get("watch_url")
    x_intent_url = build_x_intent_url(meta["x_caption_base"], yt_url if yt_url and "DRY_RUN" not in yt_url else None)
    remaining_topics = count_remaining_topics(exclude_episode_id=episode_id)

    receipt["social_pack"] = {
        "hook_line": meta["hook_line"],
        "youtube_title": meta["youtube_title"],
        "tiktok_caption": meta["tiktok_caption"],
        "x_intent_url": x_intent_url,
    }
    receipt["durations"] = {
        "youtube_sec": yt_sec,
        "tiktok_sec": tt_sec,
    }
    receipt["remaining_topics"] = remaining_topics

    if not args.dry_run:
        RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
        save_state("publish", "completed", receipt)

    attach_files: list[str] = []
    if (
        not args.dry_run
        and os.environ.get("MUSE_ATTACH_MP4", "false").strip().lower() == "true"
        and tt_mp4.exists()
        and tt_mp4.stat().st_size <= 20 * 1024 * 1024
    ):
        attach_files.append(str(tt_mp4))

    yt_info = receipt.get("youtube", {})
    yt_status = yt_info.get("status", "unconfigured")
    if yt_status in ("uploaded", "dry_run"):
        if yt_info.get("privacy_mode") == "scheduled":
            yt_headline = f"米国ピーク予約済 ({yt_info.get('publish_at_display', yt_info.get('publish_at_jst', ''))})"
        else:
            yt_headline = f"アップロード済 ({yt_info.get('privacy_mode')})"
    else:
        yt_headline = f"ローカル生成完了 (YouTube未連携: {yt_status})"

    event_name = "episode_ready_dryrun" if args.dry_run else "episode_published"
    if args.dry_run:
        print("\n=== [Dry-Run Preview] US Prime-Time Muse Command Card Payload ===", flush=True)
        print(json.dumps(receipt, indent=2, ensure_ascii=False), flush=True)
    else:
        send_management_report(
            event=event_name,
            title=f"米国ピーク自動配信セット完了: {meta['raw_title']}",
            message=f"Episode `{episode_id}` のデュアル動画生成＆自動配信予約が完了しました（YouTube: {yt_headline}）。",
            data=receipt,
            attachments=attach_files,
        )


if __name__ == "__main__":
    main()
