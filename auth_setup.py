"""Google (YouTube Data API v3 + Google Drive API) & TikTok (OAuth 2.0 + PKCE) 初回認証ヘルパー

ローカルPCで1回だけ実行してブラウザでアカウントを承認すると、
クラウド全自動アップロードに必要な Refresh Token を自動的に .env へ保存し、
GitHub Actions Secrets 登録用の値もコンソールへ分かりやすく出力する。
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

load_dotenv()

ROOT = Path(__file__).parent
ENV_PATH = ROOT / ".env"

GOOGLE_SCOPES_FULL = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/drive.file",
]
GOOGLE_SCOPES_YT_ONLY = [
    "https://www.googleapis.com/auth/youtube.upload",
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


def run_google_oauth(client_secret_arg: str | None, with_drive: bool) -> None:
    """ブラウザを開いてGoogle OAuth同意画面を実行し、Refresh Tokenを取得・保存する"""
    # ブランドアカウントのYouTubeチャンネルは drive.file との同時要求がGoogle仕様で不可のため、デフォルトは youtube.upload のみ
    scopes = GOOGLE_SCOPES_FULL if with_drive else GOOGLE_SCOPES_YT_ONLY
    secret_file = find_client_secret_file(client_secret_arg)

    if secret_file:
        print(f"[Auth] OAuthクライアントJSONを読み込みました: {secret_file.name}", flush=True)
        raw = json.loads(secret_file.read_text(encoding="utf-8"))
        cfg = raw.get("installed") or raw.get("web") or {}
        client_id = cfg.get("client_id", "")
        client_secret = cfg.get("client_secret", "")
        flow = InstalledAppFlow.from_client_secrets_file(str(secret_file), scopes=scopes)
    else:
        client_id = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
        client_secret = os.environ.get("GOOGLE_CLIENT_SECRET", "").strip()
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

    print("\n[Auth] ブラウザを開きます。投稿先YouTubeチャンネルのGoogleアカウントでログインし「許可」を押してください...", flush=True)
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")

    if not creds.refresh_token:
        raise RuntimeError(
            "refresh_token が返却されませんでした。Googleアカウントの「サードパーティ製アプリのアクセス権」から一度削除して再実行してください。"
        )

    updates = {
        "ENABLE_AUTO_PUBLISH": "true",
        "GOOGLE_CLIENT_ID": client_id or creds.client_id,
        "GOOGLE_CLIENT_SECRET": client_secret or creds.client_secret,
        "GOOGLE_REFRESH_TOKEN": creds.refresh_token,
    }
    upsert_env_vars(updates)

    print("\n============================================================")
    print("Google OAuth 認証完了！ .env に自動保存しました。")
    print("============================================================")
    print("GitHub Actions Secrets に以下の3つを登録してください:\n")
    print(f"GOOGLE_CLIENT_ID     = {updates['GOOGLE_CLIENT_ID']}")
    print(f"GOOGLE_CLIENT_SECRET = {updates['GOOGLE_CLIENT_SECRET']}")
    print(f"GOOGLE_REFRESH_TOKEN = {updates['GOOGLE_REFRESH_TOKEN']}")
    print("============================================================\n")


def _generate_pkce_pair() -> tuple[str, str]:
    """TikTok OAuth v2 (Web / Desktop 両対応) 用の PKCE code_verifier & S256 code_challenge を生成する"""
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    return verifier, challenge


def run_tiktok_oauth(redirect_uri: str) -> None:
    """TikTok Official Content Posting API v2 用の PKCE 対応初回トークン取得ヘルパー"""
    client_key = os.environ.get("TIKTOK_CLIENT_KEY", "").strip()
    client_secret = os.environ.get("TIKTOK_CLIENT_SECRET", "").strip()
    if not (client_key and client_secret):
        raise RuntimeError("先に .env に TIKTOK_CLIENT_KEY と TIKTOK_CLIENT_SECRET を設定してください。")

    code_verifier, code_challenge = _generate_pkce_pair()
    params = {
        "client_key": client_key,
        "response_type": "code",
        "scope": "user.info.basic,video.upload,video.publish",
        "redirect_uri": redirect_uri,
        "state": "geomystery_setup",
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }
    auth_url = f"https://www.tiktok.com/v2/auth/authorize/?{urllib.parse.urlencode(params)}"
    print("\n============================================================")
    print("[TikTok OAuth 2.0 + PKCE 初回認証]")
    print("1. 以下のURLをブラウザで開いてTikTokアカウントで「承認」してください:\n")
    print(auth_url)
    print("\n2. 承認後にブラウザのアドレスバーへ表示されたリダイレクト先URL（全文）を貼り付けて Enter を押してください:")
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

    upsert_env_vars(
        {
            "TIKTOK_REFRESH_TOKEN": refresh_token,
            "TIKTOK_POST_MODE": "auto_direct",
            "TIKTOK_DEFER_TO_US_PRIME": "true",
        }
    )
    # ローカルキャッシュにも最新トークンを初期保存
    out_dir = ROOT / "output"
    out_dir.mkdir(exist_ok=True)
    (out_dir / "tiktok_token_state.json").write_text(
        json.dumps({"refresh_token": refresh_token}, indent=2), encoding="utf-8"
    )

    print("\n============================================================")
    print("TikTok OAuth 認証完了！ .env に自動保存しました。")
    print("============================================================")
    print("GitHub Actions Secrets に以下の3つを登録してください:\n")
    print(f"TIKTOK_CLIENT_KEY    = {client_key}")
    print(f"TIKTOK_CLIENT_SECRET = {client_secret}")
    print(f"TIKTOK_REFRESH_TOKEN = {refresh_token}")
    print("============================================================\n")


def main():
    parser = argparse.ArgumentParser(description="YouTube / Google Drive / TikTok 初回OAuthトークン取得ツール")
    parser.add_argument("--client-secret", type=str, default=None, help="Google OAuth client_secret.json のパス")
    parser.add_argument("--with-drive", action="store_true", help="個人チャンネル等でGoogle Drive保存も同時認証したい場合のみ指定")
    parser.add_argument("--youtube-only", action="store_true", help="（後方互換用・現在はデフォルトでYouTubeのみ認証）")
    parser.add_argument("--tiktok", action="store_true", help="TikTok Content Posting API (PKCE対応) の初回認証を行う")
    parser.add_argument(
        "--tiktok-redirect-uri",
        type=str,
        default="https://satsumanian.github.io/tom-history-pipeline/callback.html",
        help="TikTok Developer Portal の Login Kit に登録した Redirect URI（HTTPS URL）",
    )
    args = parser.parse_args()

    if args.tiktok:
        run_tiktok_oauth(args.tiktok_redirect_uri)
    else:
        run_google_oauth(args.client_secret, with_drive=args.with_drive and not args.youtube_only)


if __name__ == "__main__":
    main()
