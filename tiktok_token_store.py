"""TikTok OAuth 2.0 単発ローテーション Refresh Token の暗号化永続化ストア

TikTok の `/v2/oauth/token/` は refresh_token を使うたびに新しい refresh_token を発行し、
直前のトークンを即座に無効化する（Single-use Strict Rotation）。
GitHub Actions のキャッシュ揮発や後続ステップ失敗で新しい refresh_token が失われるのを防ぐため、
`TIKTOK_CLIENT_KEY` と `TIKTOK_CLIENT_SECRET` から PBKDF2-HMAC-SHA256 で鍵を導出し、
Fernet (AES-128-CBC + HMAC-SHA256) で暗号化した `tiktok_token_state.enc` をリポジトリへ安全に保存する。
"""

import base64
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import requests
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

ROOT = Path(__file__).parent
OUTPUT_DIR = ROOT / "output"
ENC_TOKEN_PATH = ROOT / "tiktok_token_state.enc"
PLAIN_CACHE_PATH = OUTPUT_DIR / "tiktok_token_state.json"


class TikTokAuthExpiredError(RuntimeError):
    """TikTok の refresh_token が失効またはクライアントキー不一致で再認証が必要な場合の例外"""


def _derive_fernet_key(client_key: str, client_secret: str, salt: bytes) -> bytes:
    """client_key と client_secret から認証付き暗号用の32バイト鍵を導出する"""
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=200_000,
    )
    secret_material = f"{client_key.strip()}:{client_secret.strip()}".encode("utf-8")
    return base64.urlsafe_b64encode(kdf.derive(secret_material))


def save_rotated_tiktok_token(client_key: str, client_secret: str, refresh_token: str) -> None:
    """新しく発行された refresh_token を即座に暗号化ファイル (.enc) とローカルキャッシュへ保存する"""
    clean_tok = (refresh_token or "").strip()
    if not (clean_tok and client_key.strip() and client_secret.strip()):
        return

    now_utc = datetime.now(timezone.utc).isoformat()
    payload_bytes = json.dumps(
        {
            "client_key": client_key.strip(),
            "refresh_token": clean_tok,
            "updated_at_utc": now_utc,
        },
        ensure_ascii=False,
    ).encode("utf-8")

    salt = os.urandom(16)
    fernet = Fernet(_derive_fernet_key(client_key, client_secret, salt))
    ciphertext = fernet.encrypt(payload_bytes).decode("ascii")

    enc_wrapper = {
        "v": 1,
        "salt_b64": base64.b64encode(salt).decode("ascii"),
        "ciphertext": ciphertext,
        "updated_at_utc": now_utc,
    }
    ENC_TOKEN_PATH.write_text(json.dumps(enc_wrapper, indent=2) + "\n", encoding="utf-8")

    OUTPUT_DIR.mkdir(exist_ok=True)
    PLAIN_CACHE_PATH.write_text(
        json.dumps(
            {
                "client_key": client_key.strip(),
                "refresh_token": clean_tok,
                "updated_at_utc": now_utc,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def load_encrypted_tiktok_token(client_key: str, client_secret: str) -> tuple[str, str]:
    """暗号化ファイル (.enc) を復号して (refresh_token, updated_at_utc) を返す（鍵不一致時は空文字）"""
    if not ENC_TOKEN_PATH.exists():
        return "", ""
    try:
        wrapper = json.loads(ENC_TOKEN_PATH.read_text(encoding="utf-8"))
        salt = base64.b64decode(wrapper["salt_b64"])
        fernet = Fernet(_derive_fernet_key(client_key, client_secret, salt))
        decrypted = json.loads(fernet.decrypt(wrapper["ciphertext"].encode("ascii")).decode("utf-8"))
        if decrypted.get("client_key") == client_key.strip():
            return decrypted.get("refresh_token", "").strip(), decrypted.get("updated_at_utc", "")
    except (InvalidToken, Exception):
        # Sandbox から Production へキーを切り替えた場合などは自動的に復号失敗として無視する
        pass
    return "", ""


def get_candidate_refresh_tokens(client_key: str, client_secret: str) -> list[str]:
    """有効な可能性が高い順（最新ローテーション済暗号化ストア -> ローカルキャッシュ -> 環境変数）で候補を返す"""
    timed_tokens: list[tuple[str, str]] = []

    enc_tok, enc_ts = load_encrypted_tiktok_token(client_key, client_secret)
    if enc_tok:
        timed_tokens.append((enc_ts or "1", enc_tok))

    if PLAIN_CACHE_PATH.exists():
        try:
            raw = json.loads(PLAIN_CACHE_PATH.read_text(encoding="utf-8"))
            c_key = raw.get("client_key", "")
            p_tok = (raw.get("refresh_token") or "").strip()
            if p_tok and (not c_key or c_key == client_key.strip()):
                timed_tokens.append((raw.get("updated_at_utc", "0"), p_tok))
        except Exception:
            pass

    timed_tokens.sort(key=lambda x: x[0], reverse=True)
    candidates: list[str] = []
    for _, tok in timed_tokens:
        if tok not in candidates:
            candidates.append(tok)

    env_tok = (os.environ.get("TIKTOK_REFRESH_TOKEN") or "").strip().strip('"').strip("'")
    if env_tok and env_tok not in candidates:
        candidates.append(env_tok)

    return candidates


def exchange_refresh_token(client_key: str, client_secret: str) -> str:
    """候補トークンを順に試して access_token を取得し、回転後の新しい refresh_token を即座に暗号化保存する"""
    candidates = get_candidate_refresh_tokens(client_key, client_secret)
    if not candidates:
        raise TikTokAuthExpiredError("TikTok refresh_token が未設定です。`python tiktok_audit_portal.py` で認証してください。")

    last_err_data: dict = {}
    for idx, cand_token in enumerate(candidates):
        res = requests.post(
            "https://open.tiktokapis.com/v2/oauth/token/",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data={
                "client_key": client_key.strip(),
                "client_secret": client_secret.strip(),
                "grant_type": "refresh_token",
                "refresh_token": cand_token,
            },
            timeout=30,
        )
        res.raise_for_status()
        tok_data = res.json()
        access_token = tok_data.get("access_token")
        if access_token:
            new_refresh = tok_data.get("refresh_token") or cand_token
            save_rotated_tiktok_token(client_key, client_secret, new_refresh)
            return access_token

        last_err_data = tok_data
        if tok_data.get("error") == "invalid_grant" and idx + 1 < len(candidates):
            print("  [TikTok Auth] 保存済みトークンが失効していたため、環境変数の新しいトークンで再試行します...", flush=True)
            continue
        break

    if last_err_data.get("error") == "invalid_grant":
        raise TikTokAuthExpiredError(
            f"TikTok refresh_token が失効または Sandbox/Production キー不一致です ({last_err_data})。"
            "手元で `python tiktok_audit_portal.py` を1回実行して再認証し、`git push`（または GitHub Secrets 更新）を行ってください。"
        )
    raise RuntimeError(f"TikTok access_token 更新失敗: {last_err_data}")
