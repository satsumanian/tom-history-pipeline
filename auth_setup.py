"""Google (YouTube Data API v3 動画投稿＋コメント自動投稿) & TikTok (OAuth 2.0 + PKCE) マルチチャンネル認証ヘルパー

ローカルPCでチャンネルごとに1回実行してブラウザ承認するだけで、
クラウド全自動アップロード＆自動議論コメント投稿に必要な Refresh Token を
チャンネル専用環境変数名で .env へ保存し、GitHub Actions Secrets 登録値も出力する。

使用例:
    python auth_setup.py --channel geo_mystery
    python auth_setup.py --channel money_loopholes
    python auth_setup.py --channel extreme_science
"""

import argparse
import base64
import hashlib
import json
import os
import re
import secrets
import urllib.parse
from pathlib import Path

import requests
from dotenv import load_dotenv
from google_auth_oauthlib.flow import InstalledAppFlow

from channels import ChannelConfig, get_channel, list_channel_ids

load_dotenv()

ROOT = Path(__file__).parent
ENV_PATH = ROOT / ".env"

# デフォルトで youtube.force-ssl を含めることで、動画アップロード＋投稿主の自動コメント投稿を1トークンで両立
GOOGLE_SCOPES_YT_WITH_COMMENTS = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
]
GOOGLE_SCOPES_YT_UPLOAD_ONLY = [
    "https://www.googleapis.com/auth/youtube.upload",
]
GOOGLE_SCOPES_FULL = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
    "https://www.googleapis.com/auth/drive.file",
]


def upsert_env_vars(updates: dict[str, str]) -> None:
    """既存の .env のコメントや他設定を壊さずに指定キーを更新・追記する"""
    if ENV_PATH.exists():
        lines = ENV_PATH.read_text(encoding="utf-8").splitlines()
    else:
        lines = []

    remaining = dict(updates)
    new_lines: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key = stripped.split("=", 1)[0].strip()
            if key in remaining:
                new_lines.append(f"{key}={remaining.pop(key)}")
                continue
        new_lines.append(line)

    if remaining:
        if new_lines and new_lines[-1].strip() != "":
            new_lines.append("")
        for k, v in remaining.items():
            new_lines.append(f"{k}={v}")

    ENV_PATH.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


def find_client_secret_file(explicit_path: str | None) -> Path | None:
    """プロジェクトルートにある client_secret*.json を自動検出する"""
    if explicit_path:
        p = Path(explicit_path)
        if not p.exists():
            raise FileNotFoundError(f"指定されたファイルが見つかりません: {p}")
        return p

    candidates = sorted(ROOT.glob("client_secret*.json"))
    return candidates[0] if candidates else None


def run_google_oauth(
    ch: ChannelConfig,
    client_secret_arg: str | None,
    with_drive: bool,
    upload_only: bool,
) -> None:
    """指定チャンネル用にブラウザでGoogle OAuth同意画面を実行し、Refresh Tokenを取得・保存する"""
    if with_drive:
        scopes = GOOGLE_SCOPES_FULL
    elif upload_only:
        scopes = GOOGLE_SCOPES_YT_UPLOAD_ONLY
    else:
        scopes = GOOGLE_SCOPES_YT_WITH_COMMENTS

    secret_file = find_client_secret_file(client_secret_arg)

    if secret_file:
        print(f"[Auth/{ch.display_name}] OAuthクライアントJSONを読み込みました: {secret_file.name}", flush=True)
        raw = json.loads(secret_file.read_text(encoding="utf-8"))
        cfg = raw.get("installed") or raw.get("web") or {}
        client_id = cfg.get("client_id", "")
        client_secret = cfg.get("client_secret", "")
        flow = InstalledAppFlow.from_client_secrets_file(str(secret_file), scopes=scopes)
    else:
        client_id = ch.get_shared_env("GOOGLE_CLIENT_ID")
        client_secret = ch.get_shared_env("GOOGLE_CLIENT_SECRET")
        if not (client_id and client_secret):
            raise RuntimeError(
                "プロジェクト直下に `client_secret.json` を置くか、`.env` に GOOGLE_CLIENT_ID と "
                "GOOGLE_CLIENT_SECRET を設定してから実行してください。"
            )
        client_config = {
            "installed": {
                "client_id": client_id,
                "client_secret": client_secret,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": ["http://localhost"],
            }
        }
        flow = InstalledAppFlow.from_client_config(client_config, scopes=scopes)

    print(
        f"\n[Auth/{ch.display_name}] ブラウザを開きます。\n"
        f"→ 対象チャンネル `{ch.brand_name}` ({ch.channel_id}) のYouTubeアカウントを選択して「許可」を押してください...",
        flush=True,
    )
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")

    if not creds.refresh_token:
        raise RuntimeError(
            "refresh_token が返却されませんでした。Googleアカウントの「サードパーティ製アプリのアクセス権」から一度削除して再実行してください。"
        )

    refresh_env_key = ch.env_key("GOOGLE_REFRESH_TOKEN")
    updates = {
        "ENABLE_AUTO_PUBLISH": "true",
        "GOOGLE_CLIENT_ID": client_id or creds.client_id,
        "GOOGLE_CLIENT_SECRET": client_secret or creds.client_secret,
        refresh_env_key: creds.refresh_token,
    }
    upsert_env_vars(updates)

    print("\n============================================================")
    print(f"Google OAuth 認証完了！ [{ch.display_name}] -> .env ({refresh_env_key}) に保存しました。")
    if not upload_only:
        print("付与スコープ: youtube.upload + youtube.force-ssl (動画投稿＆自動議論コメント対応 ✅)")
    print("============================================================")
    print("GitHub Actions Secrets に以下を登録（更新）してください:\n")
    print(f"GOOGLE_CLIENT_ID     = {updates['GOOGLE_CLIENT_ID']}")
    print(f"GOOGLE_CLIENT_SECRET = {updates['GOOGLE_CLIENT_SECRET']}")
    print(f"{refresh_env_key:20s} = {updates[refresh_env_key]}")
    print("============================================================\n")


def _generate_pkce_pair() -> tuple[str, str]:
    """TikTok OAuth v2 (Web / Desktop 両対応) 用の PKCE code_verifier & S256 code_challenge を生成する"""
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    return verifier, challenge


def _default_tiktok_redirect_uri() -> str:
    env_uri = (os.environ.get("TIKTOK_REDIRECT_URI") or "").strip()
    if env_uri:
        return env_uri
    base = (os.environ.get("APP_PUBLIC_BASE_URL") or "").strip().rstrip("/")
    if base:
        return f"{base}/callback.html"
    return "https://satsumanian.github.io/tom-history-pipeline/callback.html"


def run_tiktok_oauth(ch: ChannelConfig, redirect_uri: str) -> None:
    """TikTok Official Content Posting API v2 用の PKCE 対応初回トークン取得ヘルパー"""
    client_key = ch.get_shared_env("TIKTOK_CLIENT_KEY")
    client_secret = ch.get_shared_env("TIKTOK_CLIENT_SECRET")
    if not (client_key and client_secret):
        raise RuntimeError("先に .env に TIKTOK_CLIENT_KEY と TIKTOK_CLIENT_SECRET を設定してください。")

    code_verifier, code_challenge = _generate_pkce_pair()
    params = {
        "client_key": client_key,
        "response_type": "code",
        "scope": "user.info.basic,video.upload,video.publish",
        "redirect_uri": redirect_uri,
        "state": f"atlascast_{ch.channel_id}",
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }
    auth_url = f"https://www.tiktok.com/v2/auth/authorize/?{urllib.parse.urlencode(params)}"
    print("\n============================================================")
    print(f"[TikTok OAuth 2.0 + PKCE 認証: {ch.display_name} ({ch.channel_id})]")
    print("1. 以下のURLをブラウザで開いて対象TikTokアカウントで「承認」してください:\n")
    print(auth_url)
    print("\n2. 承認後にブラウザへ表示された認可コードまたはリダイレクトURL全文を貼り付けて Enter:")
    pasted = input("> ").strip()

    code = pasted
    if "code=" in pasted:
        parsed = urllib.parse.urlparse(pasted)
        qs = urllib.parse.parse_qs(parsed.query)
        code = qs.get("code", [pasted])[0]
    code = urllib.parse.unquote(re.sub(r"#.*$", "", code))

    res = requests.post(
        "https://open.tiktokapis.com/v2/oauth/token/",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        data={
            "client_key": client_key,
            "client_secret": client_secret,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": redirect_uri,
            "code_verifier": code_verifier,
        },
        timeout=30,
    )
    res.raise_for_status()
    payload = res.json()
    refresh_token = payload.get("refresh_token")
    if not refresh_token:
        raise RuntimeError(f"TikTok トークン取得失敗: {payload}")

    refresh_env_key = ch.env_key("TIKTOK_REFRESH_TOKEN")
    upsert_env_vars(
        {
            refresh_env_key: refresh_token,
            "TIKTOK_POST_MODE": "auto_direct",
            "TIKTOK_DEFER_TO_US_PRIME": "true",
        }
    )
    from tiktok_token_store import save_rotated_tiktok_token

    save_rotated_tiktok_token(client_key, client_secret, refresh_token, channel=ch)

    print("\n============================================================")
    print(f"TikTok OAuth 認証完了！ [{ch.display_name}] -> .env ({refresh_env_key}) & 暗号化ストアに保存しました。")
    print("============================================================")
    print("GitHub Actions Secrets に登録する値:\n")
    print(f"TIKTOK_CLIENT_KEY       = {client_key}")
    print(f"TIKTOK_CLIENT_SECRET    = {client_secret}")
    print(f"{refresh_env_key:23s} = {refresh_token}")
    print("============================================================\n")


def main():
    parser = argparse.ArgumentParser(description="YouTube (動画＆自動コメント) / TikTok マルチチャンネル初回OAuth認証ツール")
    parser.add_argument(
        "--channel",
        type=str,
        default="geo_mystery",
        choices=list_channel_ids(),
        help="認証対象のチャンネルID（デフォルト: geo_mystery）",
    )
    parser.add_argument("--client-secret", type=str, default=None, help="Google OAuth client_secret.json のパス")
    parser.add_argument("--with-drive", action="store_true", help="Google Driveバックアップ権限も同時に付与する")
    parser.add_argument("--upload-only", action="store_true", help="自動コメント権限(youtube.force-ssl)を外し動画投稿のみで認証する")
    parser.add_argument("--tiktok", action="store_true", help="TikTok Content Posting API (PKCE対応) の初回認証を行う")
    parser.add_argument(
        "--tiktok-redirect-uri",
        type=str,
        default=_default_tiktok_redirect_uri(),
        help="TikTok Developer Portal の Login Kit に登録した独自ドメイン Redirect URI",
    )
    args = parser.parse_args()

    ch = get_channel(args.channel)
    if args.tiktok:
        run_tiktok_oauth(ch, args.tiktok_redirect_uri)
    else:
        run_google_oauth(ch, args.client_secret, with_drive=args.with_drive, upload_only=args.upload_only)


if __name__ == "__main__":
    main()
