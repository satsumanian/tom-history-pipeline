"""Step 4: マルチチャンネル対応・米国ゴールデンタイム自動配信＆YouTube自動議論コメント投稿モジュール

1. チャンネル別の米国ゴールデンタイム自動計算＋決定論的ランダムジッター（0〜11分揺らぎ）
   - Ch.1 (geo_mystery):      平日 17:15 ET / 週末 15:15 ET
   - Ch.2 (money_loopholes):  平日 12:15 ET / 週末 11:30 ET
   - Ch.3 (extreme_science):  平日 19:35 ET / 週末 18:10 ET
   ※ 3アカウントが毎日同時刻に一斉投稿するクロスチャンネルBot指紋を回避。
2. YouTube Data API v3 で YouTube Shorts を米国ピーク時刻へ予約公開 (`publishAt`)。
3. YouTube Data API v3 (`commentThreads.insert`) で投稿主の二択議論コメントを1件目に自動書き込み
   （`youtube.force-ssl` 未付与時はエラー停止せず安全スキップ＋Museカードにコピー用テキストを表示）。
4. 将来のTikTok 3アカウント運用に備え、公式API v2（Direct/Inbox）および Upload-Post ブリッジを
   チャンネル完全分離でサポート（`ENABLE_TIKTOK_PUBLISH=false` 時はYouTube集中モードとしてスキップ）。
"""

import argparse
import hashlib
import json
import os
import re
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

from channels import ChannelConfig, get_channel, list_channel_ids
from notifier import JST, save_state, send_management_report
from tiktok_token_store import (
    TikTokAuthExpiredError,
    exchange_refresh_token,
    load_encrypted_tiktok_token,
)

load_dotenv()

GOOGLE_TOKEN_URI = "https://oauth2.googleapis.com/token"


def has_google_credentials(ch: ChannelConfig) -> bool:
    """指定チャンネル用の Google OAuth 3点セットが設定されているか厳密判定する"""
    return bool(
        ch.get_shared_env("GOOGLE_CLIENT_ID")
        and ch.get_shared_env("GOOGLE_CLIENT_SECRET")
        and ch.get_isolated_env("GOOGLE_REFRESH_TOKEN")
    )


def has_tiktok_official_credentials(ch: ChannelConfig) -> bool:
    """指定チャンネル用の TikTok Content Posting API v2 認証情報が設定されているか判定する"""
    plain_path = ch.output_dir / "tiktok_token_state.json"
    has_refresh = (
        bool(ch.get_isolated_env("TIKTOK_REFRESH_TOKEN"))
        or plain_path.exists()
        or ch.enc_tiktok_token_path.exists()
    )
    return bool(ch.get_shared_env("TIKTOK_CLIENT_KEY") and ch.get_shared_env("TIKTOK_CLIENT_SECRET") and has_refresh)


def has_upload_post_credentials(ch: ChannelConfig) -> bool:
    """指定チャンネル用の Upload-Post API 認証情報が設定されているか判定する"""
    return bool(ch.get_shared_env("UPLOAD_POST_API_KEY") and ch.get_isolated_env("UPLOAD_POST_USER"))


def has_any_tiktok_auto_credentials(ch: ChannelConfig) -> bool:
    if os.environ.get("ENABLE_TIKTOK_PUBLISH", "false").strip().lower() != "true":
        return False
    return has_tiktok_official_credentials(ch) or has_upload_post_credentials(ch)


def build_google_credentials(ch: ChannelConfig) -> Credentials:
    """チャンネル固有の Refresh Token から有効な Google OAuth Credentials を構築する"""
    creds = Credentials(
        token=None,
        refresh_token=ch.get_isolated_env("GOOGLE_REFRESH_TOKEN"),
        token_uri=GOOGLE_TOKEN_URI,
        client_id=ch.get_shared_env("GOOGLE_CLIENT_ID"),
        client_secret=ch.get_shared_env("GOOGLE_CLIENT_SECRET"),
    )
    creds.refresh(Request())
    return creds


def _parse_hm(raw: str, default_h: int, default_m: int) -> tuple[int, int]:
    try:
        hh, mm = [int(x) for x in raw.strip().split(":", 1)]
        return hh, mm
    except Exception:
        return default_h, default_m


def compute_us_prime_publish_time(ch: ChannelConfig, episode_id: str = "") -> dict:
    """チャンネル固有の米国ゴールデンタイム（夏時間EDT/冬時間EST・平日/週末・ジッター付き）を算出する"""
    tz_name = os.environ.get("TARGET_PUBLISH_TIMEZONE", "America/New_York").strip() or "America/New_York"
    try:
        us_tz = ZoneInfo(tz_name)
    except Exception:
        us_tz = timezone(timedelta(hours=-5))

    wk_raw = ch.get_isolated_env("US_PUBLISH_AT_WEEKDAY") or ch.weekday_publish_et
    we_raw = ch.get_isolated_env("US_PUBLISH_AT_WEEKEND") or ch.weekend_publish_et
    wk_h, wk_m = _parse_hm(wk_raw, 17, 15)
    we_h, we_m = _parse_hm(we_raw, 15, 15)

    try:
        min_hours = float(os.environ.get("YOUTUBE_MIN_REVIEW_HOURS", "2.0"))
    except Exception:
        min_hours = 2.0

    now_utc = datetime.now(timezone.utc)
    now_us = now_utc.astimezone(us_tz)
    min_ready_utc = now_utc + timedelta(hours=max(0.25, min_hours))

    # クロスチャンネルBot指紋回避：Ch.2/Ch.3（および任意有効化時）に0〜11分の自然な決定論的揺らぎを加える
    jitter_min = 0
    if ch.jitter_seed_offset > 0 or os.environ.get("ENABLE_PUBLISH_JITTER", "true").strip().lower() == "true":
        seed_src = f"{ch.channel_id}:{episode_id}:{now_us.date().isoformat()}".encode("utf-8")
        digest_num = int(hashlib.sha256(seed_src).hexdigest()[:6], 16)
        jitter_min = 0 if ch.channel_id == "geo_mystery" else ((digest_num + ch.jitter_seed_offset) % 11)

    selected_us = None
    for day_offset in range(0, 3):
        cand_date = (now_us + timedelta(days=day_offset)).date()
        is_weekend = cand_date.weekday() >= 5
        hh, mm = (we_h, we_m) if is_weekend else (wk_h, wk_m)
        cand_us = datetime(cand_date.year, cand_date.month, cand_date.day, hh, mm, 0, tzinfo=us_tz) + timedelta(
            minutes=jitter_min
        )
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
        "jitter_minutes": jitter_min,
    }


def build_social_metadata(script: dict, ch: ChannelConfig) -> dict:
    """script.json から米国視聴者向けの高CTR YouTube / TikTok / X メタデータと自動コメント本文を生成する"""
    raw_title = re.sub(r"\s*#shorts\b", "", script.get("title", f"{ch.brand_name} Mystery"), flags=re.IGNORECASE).strip()
    yt_title = raw_title[:100]

    beats = script.get("beats", [])
    hook_line = beats[0]["line"].strip() if beats else raw_title
    region_label = script.get("region_label", ch.brand_name.upper())
    series_badge = script.get("series_badge", ch.series_prefix)

    base_desc = script.get("youtube_description", "").strip()
    tag_block = ch.default_youtube_hashtags
    engagement_comment = (script.get("engagement_comment") or "").strip()

    desc_parts = [
        hook_line,
        base_desc,
        f"Series: {series_badge} | Focus: {region_label}",
        tag_block,
    ]
    yt_description = "\n\n".join(p for p in desc_parts if p)[:4900]

    tiktok_caption = f"{hook_line}\n\n{raw_title} ({series_badge})\n{ch.default_tiktok_hashtags}"
    x_base = script.get("x_post_caption", "").strip() or f"{hook_line}\n\n{raw_title}"

    return {
        "raw_title": raw_title,
        "series_badge": series_badge,
        "hook_line": hook_line,
        "region_label": region_label,
        "youtube_title": yt_title,
        "youtube_description": yt_description,
        "youtube_tags": list(ch.default_youtube_tags),
        "engagement_comment": engagement_comment,
        "tiktok_caption": tiktok_caption,
        "x_caption_base": x_base,
    }


def build_x_intent_url(x_caption_base: str, youtube_url: str | None) -> str:
    text = f"{x_caption_base}\n{youtube_url}" if youtube_url else x_caption_base
    return f"https://x.com/intent/post?text={urllib.parse.quote(text[:275])}"


def _execute_resumable_upload(request, label: str) -> dict:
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
    ch: ChannelConfig,
    us_schedule: dict | None = None,
) -> dict:
    """YouTube Data API v3 で YouTube Shorts をアップロード（米国ピーク時刻へ予約公開対応）する"""
    youtube = build("youtube", "v3", credentials=creds, cache_discovery=False)
    category_id = ch.get_isolated_env("YOUTUBE_CATEGORY_ID") or ch.youtube_category_id

    status_body: dict = {"selfDeclaredMadeForKids": False}
    sched_info = None
    mode_norm = privacy_mode.lower().strip()
    if mode_norm == "scheduled":
        sched_info = us_schedule or compute_us_prime_publish_time(ch)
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
    print(f"[Publish/YouTube/{ch.display_name}] Uploading {mp4_path.name} (mode={mode_norm}, cat={category_id})...", flush=True)
    res = _execute_resumable_upload(req, f"YouTube/{ch.channel_id}")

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
    print(f"  [YouTube Done/{ch.display_name}] {out['watch_url']}", flush=True)
    return out


def upload_youtube_thumbnail(
    creds: Credentials,
    video_id: str,
    thumb_path: Path,
    ch: ChannelConfig,
) -> dict:
    """YouTube Shorts 公式仕様に準拠し、動画処理完了 (processingStatus=succeeded) を待機してからカスタムサムネイルを登録する"""
    if os.environ.get("ENABLE_AUTO_THUMBNAIL", "true").strip().lower() == "false":
        return {"status": "disabled"}
    if not thumb_path.exists():
        return {"status": "skipped_missing_file"}

    youtube = build("youtube", "v3", credentials=creds, cache_discovery=False)

    # Google公式仕様: Shortsは processingDetails.processingStatus == "succeeded" になってから thumbnails.set を呼ぶ必要がある
    proc_status = "unknown"
    for poll_idx in range(1, 10):
        try:
            info = youtube.videos().list(part="processingDetails,status", id=video_id).execute()
            items = info.get("items") or []
            if items:
                proc_status = (items[0].get("processingDetails") or {}).get("processingStatus", "unknown")
                up_status = (items[0].get("status") or {}).get("uploadStatus", "")
                print(
                    f"[Publish/Thumbnail/{ch.display_name}] 処理状況確認 ({poll_idx}/9): processing={proc_status}, upload={up_status}",
                    flush=True,
                )
                if proc_status == "succeeded" or up_status == "processed":
                    break
                if proc_status in ("failed", "terminated"):
                    return {"status": "skipped_video_failed", "processing_status": proc_status}
        except HttpError as e:
            err_body = e.content.decode("utf-8", errors="ignore") if getattr(e, "content", None) else str(e)
            if e.resp.status == 403:
                print(
                    f"  [Thumbnail Poll] 読み取りスコープ未付与のため18秒待機後に thumbnails.set を直接実行します。",
                    flush=True,
                )
                time.sleep(18)
                break
            print(f"  [Thumbnail Poll Warn] HTTP {e.resp.status}: {err_body[:120]}", flush=True)
        except Exception as e:
            print(f"  [Thumbnail Poll Warn] {str(e)[:120]}", flush=True)
        time.sleep(8)

    # thumbnails.set を最大2回試行（処理完了直後の反映ラグを吸収）
    last_err = ""
    for attempt in range(1, 3):
        try:
            print(f"[Publish/Thumbnail/{ch.display_name}] カスタムサムネイルを登録中 ({thumb_path.name}, 試行 {attempt}/2)...", flush=True)
            media = MediaFileUpload(str(thumb_path), mimetype="image/jpeg", resumable=False)
            res = youtube.thumbnails().set(videoId=video_id, media_body=media).execute()
            items = res.get("items") or []
            thumb_url = ((items[0].get("high") or items[0].get("default") or {}).get("url", "")) if items else ""
            print(f"  [Thumbnail Done/{ch.display_name}] カスタムサムネイル設定完了!", flush=True)
            return {
                "status": "uploaded",
                "processing_status": proc_status,
                "file": thumb_path.name,
                "url": thumb_url,
            }
        except HttpError as e:
            err_body = e.content.decode("utf-8", errors="ignore") if getattr(e, "content", None) else str(e)
            last_err = f"HTTP {e.resp.status}: {err_body[:240]}"
            if e.resp.status == 403 and any(k in err_body.lower() for k in ("forbidden", "verified", "permission", "custom")):
                print(
                    f"  [Thumbnail Skip/{ch.display_name}] アカウントの電話番号認証（中級者向け機能）が未有効のためカスタムサムネイルをスキップしました。",
                    flush=True,
                )
                return {
                    "status": "requires_phone_verification",
                    "reason": "YouTube Studio > 設定 > チャンネル > 機能の利用資格 で「中級者向け機能（電話番号確認）」を有効化すると自動設定が通ります。",
                    "detail": last_err,
                }
            if attempt < 2:
                time.sleep(6)
        except Exception as e:
            last_err = str(e)
            if attempt < 2:
                time.sleep(6)

    print(f"  [Thumbnail Warning/{ch.display_name}] サムネイル設定スキップ: {last_err}", flush=True)
    return {"status": "failed", "reason": last_err}


def post_youtube_engagement_comment(
    creds: Credentials,
    video_id: str,
    comment_text: str,
    ch: ChannelConfig,
) -> dict:
    """YouTube Data API v3 (`commentThreads.insert`) で投稿主の二択議論コメントを自動書き込みする"""
    clean_text = (comment_text or "").strip()
    if not clean_text:
        return {"status": "skipped_empty"}
    if os.environ.get("ENABLE_AUTO_COMMENT", "true").strip().lower() == "false":
        return {"status": "disabled"}

    youtube = build("youtube", "v3", credentials=creds, cache_discovery=False)
    body = {
        "snippet": {
            "videoId": video_id,
            "topLevelComment": {
                "snippet": {
                    "textOriginal": clean_text[:9500],
                }
            },
        }
    }

    # アップロード直後の動画処理反映待ちを考慮して最大3回リトライ
    last_err = ""
    for attempt, delay_s in enumerate((4, 8, 12), 1):
        time.sleep(delay_s)
        try:
            print(f"[Publish/Comment/{ch.display_name}] 投稿主コメントを書き込み中 (試行 {attempt}/3)...", flush=True)
            res = youtube.commentThreads().insert(part="snippet", body=body).execute()
            cid = res.get("id", "")
            print(f"  [Comment Done/{ch.display_name}] comment_id={cid}", flush=True)
            return {
                "status": "posted",
                "comment_id": cid,
                "text": clean_text,
            }
        except HttpError as e:
            err_body = e.content.decode("utf-8", errors="ignore") if getattr(e, "content", None) else str(e)
            last_err = f"HTTP {e.resp.status}: {err_body[:240]}"
            if e.resp.status == 403 and any(k in err_body.lower() for k in ("insufficient", "scope", "forbidden", "permission")):
                print(
                    f"  [Comment Skipped/{ch.display_name}] `youtube.force-ssl` 権限未付与のためスキップしました。"
                    f"(`python auth_setup.py --channel {ch.channel_id}` で有効化可能)",
                    flush=True,
                )
                return {"status": "skipped_scope", "reason": "youtube.force-ssl scope not granted yet", "text": clean_text}
            if e.resp.status == 403 and "commentsDisabled" in err_body:
                return {"status": "skipped_disabled", "reason": "Comments disabled on video", "text": clean_text}
            if attempt < 3 and e.resp.status in (400, 404, 500, 502, 503):
                print(f"  [Comment Retry] 動画処理反映待ち ({e.resp.status}) のため再試行します...", flush=True)
                continue
            break
        except Exception as e:
            last_err = str(e)
            break

    print(f"  [Comment Warning/{ch.display_name}] 自動コメント書き込み失敗（動画投稿は成功済み）: {last_err}", flush=True)
    return {"status": "failed", "reason": last_err, "text": clean_text}


def _ensure_drive_folder(drive, ch: ChannelConfig) -> str:
    explicit_id = ch.get_isolated_env("GDRIVE_FOLDER_ID")
    if explicit_id:
        return explicit_id

    folder_name = ch.drive_folder_name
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


def upload_to_gdrive(creds: Credentials, mp4_path: Path, remote_filename: str, ch: ChannelConfig) -> dict:
    try:
        drive = build("drive", "v3", credentials=creds, cache_discovery=False)
        folder_id = _ensure_drive_folder(drive, ch)
        q = f"name='{remote_filename}' and '{folder_id}' in parents and trashed=false"
        existing = drive.files().list(q=q, spaces="drive", fields="files(id)", pageSize=1).execute().get("files", [])

        media = MediaFileUpload(str(mp4_path), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
        if existing:
            req = drive.files().update(fileId=existing[0]["id"], media_body=media, fields="id, name, webViewLink, webContentLink")
        else:
            req = drive.files().create(
                body={"name": remote_filename, "parents": [folder_id]},
                media_body=media,
                fields="id, name, webViewLink, webContentLink",
            )
        res = _execute_resumable_upload(req, f"GDrive/{ch.channel_id}")
        fid = res["id"]
        return {
            "status": "uploaded",
            "file_id": fid,
            "folder_id": folder_id,
            "view_url": res.get("webViewLink") or f"https://drive.google.com/file/d/{fid}/view",
            "download_url": res.get("webContentLink") or f"https://drive.google.com/uc?id={fid}&export=download",
        }
    except HttpError as e:
        return {"status": "skipped", "reason": f"HTTP {e.resp.status}"}
    except Exception as e:
        return {"status": "failed", "reason": str(e)}


def upload_to_tiktok_official(mp4_path: Path, caption: str, ch: ChannelConfig) -> dict:
    """TikTok Official Content Posting API v2 でチャンネル別に自動公開または Inbox 送信を行う"""
    client_key = ch.get_shared_env("TIKTOK_CLIENT_KEY")
    client_secret = ch.get_shared_env("TIKTOK_CLIENT_SECRET")
    post_mode = (ch.get_shared_env("TIKTOK_POST_MODE", "auto_direct") or "auto_direct").lower()
    desired_privacy = (ch.get_shared_env("TIKTOK_PRIVACY_LEVEL", "PUBLIC_TO_EVERYONE") or "PUBLIC_TO_EVERYONE").upper()

    access_token = exchange_refresh_token(client_key, client_secret, channel=ch)
    auth_headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json; charset=UTF-8",
    }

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
    if file_size <= 64 * 1024 * 1024:
        chunk_size = file_size
        total_chunks = 1
    else:
        chunk_size = 32 * 1024 * 1024
        total_chunks = max(1, file_size // chunk_size)

    effective_mode = post_mode
    chosen_privacy = desired_privacy
    fallback_note = ""

    if post_mode in ("auto_direct", "direct"):
        if desired_privacy in privacy_options:
            effective_mode = "direct"
        elif "PUBLIC_TO_EVERYONE" in privacy_options:
            effective_mode = "direct"
            chosen_privacy = "PUBLIC_TO_EVERYONE"
        else:
            effective_mode = "inbox"
            fallback_note = "Direct Post未承認のためTikTokアプリ通知（下書きInbox）へ安全転送しました"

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

    init_res = requests.post(init_url, headers=auth_headers, json=init_payload, timeout=30)
    if effective_mode == "direct" and (init_res.status_code != 200 or "upload_url" not in init_res.json().get("data", {})):
        effective_mode = "inbox"
        fallback_note = "Direct Post制限のためスマホ通知(Inbox)へ自動切替しました"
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
    init_json = init_res.json().get("data", {})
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


def upload_to_tiktok_bridge(mp4_path: Path, raw_title: str, caption: str, ch: ChannelConfig) -> dict:
    """Upload-Post API ブリッジ経由でチャンネル固有ユーザーへ自動公開を行う"""
    api_key = ch.get_shared_env("UPLOAD_POST_API_KEY")
    user_id = ch.get_isolated_env("UPLOAD_POST_USER")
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
    return {
        "status": "uploaded",
        "provider": "upload_post_bridge",
        "mode": "direct",
        "privacy_level": "PUBLIC_TO_EVERYONE",
        "response": res.json(),
    }


def execute_tiktok_auto_upload(mp4_path: Path, raw_title: str, caption: str, ch: ChannelConfig) -> dict:
    if has_upload_post_credentials(ch):
        return upload_to_tiktok_bridge(mp4_path, raw_title, caption, ch)
    if has_tiktok_official_credentials(ch):
        return upload_to_tiktok_official(mp4_path, caption, ch)
    return {"status": "disabled_youtube_only"}


def should_defer_tiktok_to_us_prime(ch: ChannelConfig) -> bool:
    defer_flag = os.environ.get("TIKTOK_DEFER_TO_US_PRIME", "true").strip().lower() == "true"
    if not defer_flag or not has_any_tiktok_auto_credentials(ch):
        return False
    if not has_upload_post_credentials(ch) and os.environ.get("TIKTOK_POST_MODE", "auto_direct").strip().lower() == "inbox":
        return False
    return True


def flush_scheduled_tiktok(ch: ChannelConfig, force_now: bool = False) -> int:
    pending_path = ch.output_dir / "pending_tiktok_publish.json"
    if not pending_path.exists():
        print(f"[TikTok Queue/{ch.channel_id}] 待機中の予約ジョブはありません。", flush=True)
        return 0

    job = json.loads(pending_path.read_text(encoding="utf-8"))
    st = job.get("status")
    if st == "failed_auth" and not force_now:
        ck = ch.get_shared_env("TIKTOK_CLIENT_KEY")
        cs = ch.get_shared_env("TIKTOK_CLIENT_SECRET")
        _, enc_updated = load_encrypted_tiktok_token(ck, cs, channel=ch)
        if enc_updated and enc_updated > job.get("failed_at_utc", "9"):
            st = "queued"
        else:
            print(f"[TikTok Queue/{ch.channel_id}] 再認証待ち (`failed_auth`) のためスキップします。", flush=True)
            return 0

    if st not in ("queued", "failed_auth"):
        return 0

    sched_dt = datetime.strptime(job["publish_at_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    now_utc = datetime.now(timezone.utc)
    if not force_now and now_utc < (sched_dt - timedelta(minutes=15)):
        rem_min = int((sched_dt - now_utc).total_seconds() // 60)
        print(f"[TikTok Queue/{ch.channel_id}] 公開予定まで残り約 {rem_min} 分のため待機継続。", flush=True)
        return 0

    mp4_path = Path(job["mp4_path"])
    if not mp4_path.exists():
        mp4_path = ch.output_dir / "final_tiktok.mp4"
    if not mp4_path.exists():
        return 1

    try:
        res = execute_tiktok_auto_upload(mp4_path, job["title"], job["tiktok_caption"], ch)
        job["status"] = "published"
        job["published_at_utc"] = now_utc.isoformat()
        job["result"] = res
        pending_path.write_text(json.dumps(job, indent=2, ensure_ascii=False), encoding="utf-8")
        send_management_report(
            event="tiktok_us_prime_published",
            title=f"TikTok 自動投稿完了: {job['title']}",
            message=f"Episode `{job['episode_id']}` を米国ピーク時間に自動送信しました。",
            data={"episode_id": job["episode_id"], "tiktok": res},
            channel=ch,
        )
        return 0
    except TikTokAuthExpiredError as e:
        job["status"] = "failed_auth"
        job["failed_at_utc"] = now_utc.isoformat()
        job["last_error"] = str(e)
        pending_path.write_text(json.dumps(job, indent=2, ensure_ascii=False), encoding="utf-8")
        send_management_report(
            event="tiktok_reauth_required",
            title=f"TikTok トークン再認証が必要です: {job['title']}",
            message=str(e),
            data={"episode_id": job["episode_id"], "error": str(e)},
            channel=ch,
        )
        return 0
    except Exception as e:
        send_management_report(
            event="tiktok_publish_warning",
            title=f"TikTok 自動投稿エラー: {job['title']}",
            message=str(e),
            data={"episode_id": job["episode_id"], "error": str(e)},
            channel=ch,
        )
        return 1


def cancel_scheduled_tiktok(ch: ChannelConfig) -> None:
    pending_path = ch.output_dir / "pending_tiktok_publish.json"
    if pending_path.exists():
        job = json.loads(pending_path.read_text(encoding="utf-8"))
        job["status"] = "cancelled"
        pending_path.write_text(json.dumps(job, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[TikTok Queue/{ch.channel_id}] 予約をキャンセルしました。", flush=True)


def load_existing_receipt(ch: ChannelConfig, episode_id: str) -> dict:
    receipt_path = ch.output_dir / "publish_receipt.json"
    if receipt_path.exists():
        try:
            rec = json.loads(receipt_path.read_text(encoding="utf-8"))
            if rec.get("episode_id") == episode_id:
                return rec
        except Exception:
            pass
    return {}


def count_remaining_topics(ch: ChannelConfig, exclude_episode_id: str | None = None) -> int:
    if not ch.topics_path.exists():
        return 0
    topics = json.loads(ch.topics_path.read_text(encoding="utf-8"))
    return sum(1 for t in topics if not t.get("used") and t.get("id") != exclude_episode_id)


def main():
    parser = argparse.ArgumentParser(description="マルチチャンネル対応・米国ゴールデンタイムYouTube自動投稿＆自動コメント")
    parser.add_argument("--channel", type=str, default=None, choices=list_channel_ids(), help="対象チャンネルID")
    parser.add_argument("--dry-run", action="store_true", help="APIアップロードを行わず予約時刻とMuseカードを検証する")
    parser.add_argument("--force", action="store_true", help="既存レシートがあっても強制的に再アップロードする")
    parser.add_argument("--flush-scheduled-tiktok", action="store_true", help="待機中TikTok動画を米国ピーク時刻に公開する")
    parser.add_argument("--force-tiktok-now", action="store_true", help="予定時刻を待たず今すぐTikTokへ投稿する")
    parser.add_argument("--cancel-scheduled-tiktok", action="store_true", help="待機中のTikTok予約をキャンセルする")
    parser.add_argument("--privacy", choices=["scheduled", "unlisted", "public", "private"], default=None)
    args = parser.parse_args()

    ch = get_channel(args.channel)
    if args.cancel_scheduled_tiktok:
        cancel_scheduled_tiktok(ch)
        return
    if args.flush_scheduled_tiktok:
        raise SystemExit(flush_scheduled_tiktok(ch, force_now=args.force_tiktok_now))

    script_path = ch.output_dir / "script.json"
    if not script_path.exists():
        raise FileNotFoundError(f"{script_path} が見つかりません。先に台本・動画生成を実行してください。")

    script = json.loads(script_path.read_text(encoding="utf-8"))
    episode_id = script["episode_id"]
    meta = build_social_metadata(script, ch)
    privacy_mode = args.privacy or os.environ.get("YOUTUBE_PRIVACY_MODE", "scheduled").strip() or "scheduled"
    us_schedule = compute_us_prime_publish_time(ch, episode_id=episode_id)

    yt_mp4 = ch.output_dir / "final_youtube.mp4"
    if not yt_mp4.exists():
        yt_mp4 = ch.output_dir / "final.mp4"
    yt_thumb = ch.output_dir / "thumbnail_youtube.jpg"
    tt_mp4 = ch.output_dir / "final_tiktok.mp4"

    tl_yt_path = ch.output_dir / "timeline_youtube.json"
    tl_tt_path = ch.output_dir / "timeline_tiktok.json"
    yt_sec = round(json.loads(tl_yt_path.read_text(encoding="utf-8"))["total_duration_ms"] / 1000.0, 2) if tl_yt_path.exists() else None
    tt_sec = round(json.loads(tl_tt_path.read_text(encoding="utf-8"))["total_duration_ms"] / 1000.0, 2) if tl_tt_path.exists() else None

    receipt = {} if args.force else load_existing_receipt(ch, episode_id)
    receipt["channel_id"] = ch.channel_id
    receipt["series_badge"] = meta["series_badge"]
    receipt["episode_id"] = episode_id
    receipt["title"] = meta["raw_title"]
    receipt["us_prime_schedule"] = us_schedule

    save_state("publish", "running", {"episode_id": episode_id, "privacy_mode": privacy_mode, "us_schedule": us_schedule}, channel=ch)

    if args.dry_run:
        sched_preview = us_schedule if privacy_mode == "scheduled" else {}
        receipt["youtube"] = {
            "status": "dry_run",
            "privacy_mode": privacy_mode,
            "watch_url": "https://youtube.com/shorts/DRY_RUN_ID",
            "studio_url": "https://studio.youtube.com/video/DRY_RUN_ID/edit",
            **sched_preview,
        }
        receipt["youtube_thumbnail"] = {
            "status": "dry_run",
            "file": yt_thumb.name if yt_thumb.exists() else "thumbnail_youtube.jpg (will render)",
        }
        receipt["youtube_comment"] = {
            "status": "dry_run",
            "text": meta["engagement_comment"],
        }
        receipt["tiktok"] = {"status": "disabled_youtube_only"}
    else:
        if has_google_credentials(ch):
            creds = build_google_credentials(ch)
            if receipt.get("youtube", {}).get("status") == "uploaded":
                print(f"[Publish/YouTube/{ch.display_name}] 既にアップロード済みのためスキップします。", flush=True)
            elif yt_mp4.exists():
                receipt["youtube"] = upload_to_youtube(creds, yt_mp4, meta, privacy_mode, ch, us_schedule=us_schedule)
            else:
                receipt["youtube"] = {"status": "skipped", "reason": "MP4 file missing"}

            # 動画アップロード成功時、Shorts処理完了を確認してからカスタムサムネイル＆投稿主コメントを自動設定
            vid_id = (receipt.get("youtube") or {}).get("video_id")
            if vid_id and receipt.get("youtube_thumbnail", {}).get("status") != "uploaded":
                receipt["youtube_thumbnail"] = upload_youtube_thumbnail(creds, vid_id, yt_thumb, ch)
            if vid_id and receipt.get("youtube_comment", {}).get("status") != "posted":
                receipt["youtube_comment"] = post_youtube_engagement_comment(creds, vid_id, meta["engagement_comment"], ch)

            if tt_mp4.exists() and receipt.get("gdrive_tiktok", {}).get("status") != "uploaded":
                receipt["gdrive_tiktok"] = upload_to_gdrive(creds, tt_mp4, f"{ch.channel_id}_{episode_id}_tiktok.mp4", ch)
        else:
            token_key = ch.env_key("GOOGLE_REFRESH_TOKEN")
            print(
                f"[Publish/{ch.display_name}] `{token_key}` が未設定のため YouTube アップロードをスキップしました。"
                f"(`python auth_setup.py --channel {ch.channel_id}` で設定可能)",
                flush=True,
            )
            receipt.setdefault("youtube", {"status": "unconfigured", "missing_env": token_key})
            receipt.setdefault("youtube_comment", {"status": "unconfigured", "text": meta["engagement_comment"]})

        # TikTok は明示有効化 (ENABLE_TIKTOK_PUBLISH=true) かつ認証済み時のみ動作
        if has_any_tiktok_auto_credentials(ch) and tt_mp4.exists():
            if receipt.get("tiktok", {}).get("status") in ("uploaded", "queued_us_prime"):
                pass
            elif privacy_mode == "scheduled" and should_defer_tiktok_to_us_prime(ch):
                pending_job = {
                    "channel_id": ch.channel_id,
                    "status": "queued",
                    "episode_id": episode_id,
                    "title": meta["raw_title"],
                    "mp4_path": str(tt_mp4),
                    "tiktok_caption": meta["tiktok_caption"],
                    **us_schedule,
                }
                (ch.output_dir / "pending_tiktok_publish.json").write_text(
                    json.dumps(pending_job, indent=2, ensure_ascii=False), encoding="utf-8"
                )
                receipt["tiktok"] = {"status": "queued_us_prime", **us_schedule}
            else:
                try:
                    receipt["tiktok"] = execute_tiktok_auto_upload(tt_mp4, meta["raw_title"], meta["tiktok_caption"], ch)
                except Exception as e:
                    receipt["tiktok"] = {"status": "failed", "reason": str(e)}
        else:
            receipt.setdefault("tiktok", {"status": "disabled_youtube_only"})

    yt_url = (receipt.get("youtube") or {}).get("watch_url")
    x_intent_url = build_x_intent_url(meta["x_caption_base"], yt_url if yt_url and "DRY_RUN" not in yt_url else None)
    remaining_topics = count_remaining_topics(ch, exclude_episode_id=episode_id)

    receipt["social_pack"] = {
        "hook_line": meta["hook_line"],
        "youtube_title": meta["youtube_title"],
        "engagement_comment": meta["engagement_comment"],
        "tiktok_caption": meta["tiktok_caption"],
        "x_intent_url": x_intent_url,
    }
    receipt["durations"] = {"youtube_sec": yt_sec, "tiktok_sec": tt_sec}
    receipt["remaining_topics"] = remaining_topics

    if not args.dry_run:
        (ch.output_dir / "publish_receipt.json").write_text(
            json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        save_state("publish", "completed", receipt, channel=ch)

    yt_info = receipt.get("youtube", {})
    yt_status = yt_info.get("status", "unconfigured")
    if yt_status in ("uploaded", "dry_run"):
        yt_headline = (
            f"米国ピーク予約済 ({yt_info.get('publish_at_display', '')})"
            if yt_info.get("privacy_mode") == "scheduled"
            else f"アップロード済 ({yt_info.get('privacy_mode')})"
        )
    else:
        yt_headline = f"ローカル生成完了 (YouTube未連携: {yt_status})"

    if args.dry_run:
        print(f"\n=== [Dry-Run Preview: {ch.display_name}] ===", flush=True)
        print(json.dumps(receipt, indent=2, ensure_ascii=False), flush=True)
    else:
        send_management_report(
            event="episode_published",
            title=f"自動配信セット完了: {meta['raw_title']}",
            message=f"[{ch.display_name}] {meta['series_badge']} (`{episode_id}`) の生成＆配信処理が完了しました（YouTube: {yt_headline}）。",
            data=receipt,
            channel=ch,
        )


if __name__ == "__main__":
    main()
