"""TikTok Content Posting API (Direct Post) 審査通過＆初回OAuthトークン自動取得用 Webポータル

起動コマンド:
    python tiktok_audit_portal.py

機能:
1. `http://localhost:8080` で TikTok Content Sharing UX Guidelines に100%準拠した投稿Web画面を起動する。
2. 「Continue with TikTok」から OAuth 2.0 + PKCE ログインを実行すると、GitHub Pages (`docs/callback.html`) 経由で
   自動的にローカルサーバーへ認可コードが戻り、`.env` と `output/tiktok_token_state.json` に
   `TIKTOK_REFRESH_TOKEN` を自動保存する（手作業でのURLコピペ不要）。
3. 審査担当者がチェックする全必須UI要件を完全実装:
   - `/v2/post/publish/creator_info/query/` による投稿先アカウント名・アイコン表示＆最大尺チェック
   - 動画プレビュー再生とキャプション編集欄
   - 初期値が「未選択」の公開範囲ドロップダウン（選択するまで投稿ボタン無効）
   - 初期値がすべて「OFF」の Comment / Duet / Stitch 許可チェックボックス（アカウント側設定の無効化も反映）
   - 初期値「OFF」の商用コンテンツ開示トグル（Your brand / Branded content 選択、Branded時のPrivate禁止連動）
   - Music Usage Confirmation / Branded Content Policy の動的同意文言と処理中ステータスポーリング表示
4. Windows標準の画面録画（Win + Alt + R）でこの画面の操作を約45秒録画して TikTok Developer Portal に提出するだけで、
   完全無料（$0）の公式 Direct Post (`PUBLIC_TO_EVERYONE`) 審査を通過できるように設計されている。
"""

import argparse
import base64
import hashlib
import json
import os
import secrets
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import requests
from dotenv import load_dotenv

from auth_setup import upsert_env_vars
from tiktok_token_store import save_rotated_tiktok_token

load_dotenv()

ROOT = Path(__file__).parent
OUTPUT_DIR = ROOT / "output"
DEFAULT_REDIRECT_URI = "https://satsumanian.github.io/tom-history-pipeline/callback.html"

# ローカルセッション状態（単一クリエイター審査＆認証用）
SESSION: dict = {
    "code_verifier": "",
    "oauth_state": "",
    "redirect_uri": DEFAULT_REDIRECT_URI,
    "access_token": "",
    "refresh_token": "",
    "open_id": "",
    "creator_info": None,
    "last_error": "",
}


def _generate_pkce() -> tuple[str, str]:
    """PKCE 用の code_verifier と S256 code_challenge を生成する"""
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    return verifier, challenge


def _get_sample_video_path() -> Path | None:
    """プレビュー・審査テスト投稿に使用する最新の生成済みMP4を探す"""
    for name in ("final_tiktok.mp4", "final.mp4", "final_youtube.mp4"):
        p = OUTPUT_DIR / name
        if p.exists():
            return p
    return None


def _get_default_caption() -> str:
    """output/script.json があればテスト投稿用の初期キャプションを組み立てる"""
    sp = OUTPUT_DIR / "script.json"
    if sp.exists():
        try:
            sc = json.loads(sp.read_text(encoding="utf-8"))
            beats = sc.get("beats", [])
            hook = beats[0]["line"].strip() if beats else sc.get("title", "")
            return f"{hook} #geography #history #mapmystery #didyouknow"
        except Exception:
            pass
    return "There is ONE patch of free land on Earth that literally NO country wants. #geography #history #mapmystery"


def _fetch_creator_info(access_token: str) -> dict:
    """TikTok API v2 必須の creator_info/query を呼び出し、投稿先情報と選択可能な公開範囲を取得する"""
    res = requests.post(
        "https://open.tiktokapis.com/v2/post/publish/creator_info/query/",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
        },
        json={},
        timeout=30,
    )
    res.raise_for_status()
    body = res.json()
    if body.get("error", {}).get("code", "ok") != "ok":
        raise RuntimeError(f"creator_info error: {body}")
    return body.get("data", {})


PORTAL_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>GeoMystery Studio — TikTok Direct Post Publisher</title>
  <style>
    * { box-sizing: border-box; }
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #0b1020; color: #eef2ff; margin: 0; padding: 28px 20px; }
    .container { max-width: 960px; margin: 0 auto; }
    .topbar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 22px; padding-bottom: 16px; border-bottom: 1px solid #243156; }
    .brand { display: flex; align-items: center; gap: 12px; }
    .logo { width: 38px; height: 38px; border-radius: 10px; background: linear-gradient(135deg, #25f4ee, #fe2c55); display: flex; align-items: center; justify-content: center; font-weight: 900; color: #0b1020; }
    .brand h1 { font-size: 20px; margin: 0; }
    .sub { font-size: 13px; color: #9aa8d1; }
    .card { background: #141c33; border: 1px solid #26345c; border-radius: 16px; padding: 26px; margin-bottom: 20px; }
    .grid { display: grid; grid-template-columns: 300px 1fr; gap: 28px; align-items: start; }
    @media (max-width: 780px) { .grid { grid-template-columns: 1fr; } }
    video { width: 100%; border-radius: 12px; background: #050811; border: 1px solid #2b3b68; aspect-ratio: 9 / 16; }
    .btn-tiktok { display: inline-flex; align-items: center; gap: 10px; background: #fe2c55; color: #fff; font-weight: 700; font-size: 15px; border: none; border-radius: 10px; padding: 13px 22px; cursor: pointer; text-decoration: none; }
    .btn-tiktok:hover { background: #e62249; }
    .btn-tiktok:disabled { background: #47506e; cursor: not-allowed; opacity: 0.65; }
    .btn-outline { background: transparent; color: #9db4ff; border: 1px solid #35487d; padding: 8px 14px; border-radius: 8px; cursor: pointer; font-size: 13px; text-decoration: none; }
    .creator-bar { display: flex; align-items: center; justify-content: space-between; background: #0e1528; border: 1px solid #283863; padding: 12px 16px; border-radius: 12px; margin-bottom: 18px; }
    .creator-left { display: flex; align-items: center; gap: 12px; }
    .avatar { width: 42px; height: 42px; border-radius: 50%; object-fit: cover; background: #26345c; }
    .field { margin-bottom: 18px; }
    .field label.title { display: block; font-weight: 600; font-size: 14px; margin-bottom: 7px; color: #dce4ff; }
    textarea, select { width: 100%; background: #0c1222; color: #eef2ff; border: 1px solid #2e3f6e; border-radius: 10px; padding: 11px 13px; font-size: 14px; font-family: inherit; }
    textarea { min-height: 92px; resize: vertical; }
    .checks { display: flex; gap: 20px; flex-wrap: wrap; }
    .chk { display: flex; align-items: center; gap: 8px; font-size: 14px; cursor: pointer; }
    .chk.disabled { opacity: 0.45; cursor: not-allowed; }
    .disclosure-box { background: #0e1528; border: 1px solid #2a3a66; border-radius: 12px; padding: 14px 16px; margin-top: 10px; }
    .warn { color: #ffb86c; font-size: 13px; margin-top: 6px; }
    .err { background: #3b1422; border: 1px solid #fe2c55; color: #ffd4dc; padding: 12px 16px; border-radius: 10px; margin-bottom: 16px; font-size: 14px; }
    .ok-banner { background: #103326; border: 1px solid #26a269; color: #c7f9df; padding: 14px 16px; border-radius: 10px; margin-top: 14px; font-size: 14px; }
    .legal { font-size: 13px; color: #b4c0e4; background: #0e1528; padding: 12px 14px; border-radius: 10px; border-left: 3px solid #25f4ee; margin-bottom: 16px; }
    .legal a { color: #6eb5ff; }
    .footer-links { font-size: 12px; color: #7f8db8; text-align: center; margin-top: 24px; }
    .footer-links a { color: #9db4ff; margin: 0 10px; }
  </style>
</head>
<body>
  <div class="container">
    <div class="topbar">
      <div class="brand">
        <div class="logo">GM</div>
        <div>
          <h1>GeoMystery Studio</h1>
          <div class="sub">Documentary Creator Workspace &amp; Official TikTok Direct Publisher</div>
        </div>
      </div>
      <div id="authHeaderRight"></div>
    </div>

    <div id="errorBox" class="err" style="display:none;"></div>

    <div id="loginCard" class="card" style="display:none; text-align:center; padding:48px 24px;">
      <h2>Connect Your TikTok Creator Account</h2>
      <p class="sub" style="max-width:520px; margin:0 auto 24px;">
        Sign in with TikTok Login Kit to preview your rendered geography &amp; history documentary,
        customize audience &amp; interaction settings, and publish directly to TikTok.
      </p>
      <a class="btn-tiktok" href="/oauth/start">Continue with TikTok</a>
    </div>

    <div id="publishCard" class="card" style="display:none;">
      <div class="creator-bar">
        <div class="creator-left">
          <img id="creatorAvatar" class="avatar" src="" alt="Creator Avatar" />
          <div>
            <div style="font-weight:700;" id="creatorName">Creator</div>
            <div class="sub" id="creatorHandle">@tiktok_creator</div>
          </div>
        </div>
        <a class="btn-outline" href="/oauth/logout">Disconnect</a>
      </div>

      <div class="grid">
        <div>
          <video id="videoPreview" controls preload="metadata" src="/media/preview.mp4"></video>
          <div class="sub" id="videoMeta" style="margin-top:8px; text-align:center;"></div>
        </div>

        <div>
          <div class="field">
            <label class="title" for="captionInput">Title &amp; Caption</label>
            <textarea id="captionInput" maxlength="2200"></textarea>
            <div class="sub" style="text-align:right;"><span id="charCount">0</span> / 2200</div>
          </div>

          <div class="field">
            <label class="title" for="privacySelect">Who can watch this video (Required)</label>
            <select id="privacySelect">
              <option value="">-- Select privacy setting --</option>
            </select>
            <div id="brandedPrivacyNote" class="warn" style="display:none;">
              Note: Branded content visibility cannot be set to Private ("Only me").
            </div>
          </div>

          <div class="field">
            <label class="title">Allow users to</label>
            <div class="checks">
              <label class="chk" id="lblComment"><input type="checkbox" id="chkComment" /> Comment</label>
              <label class="chk" id="lblDuet"><input type="checkbox" id="chkDuet" /> Duet</label>
              <label class="chk" id="lblStitch"><input type="checkbox" id="chkStitch" /> Stitch</label>
            </div>
          </div>

          <div class="field">
            <label class="chk">
              <input type="checkbox" id="chkAigc" />
              <strong>AI-generated content</strong> (Label video as containing AI-assisted narration/media)
            </label>
          </div>

          <div class="field">
            <label class="chk">
              <input type="checkbox" id="chkCommercial" />
              <strong>Disclose video content</strong> (Turn on to indicate this video promotes goods or services in exchange for something of value)
            </label>
            <div id="commercialPanel" class="disclosure-box" style="display:none;">
              <div style="margin-bottom:10px;">
                <label class="chk">
                  <input type="checkbox" id="chkYourBrand" />
                  <span><strong>Your brand</strong> — You are promoting yourself or your own business. (Labeled as "Promotional content")</span>
                </label>
              </div>
              <div>
                <label class="chk">
                  <input type="checkbox" id="chkBrandedContent" />
                  <span><strong>Branded content</strong> — You are promoting another brand or a third party. (Labeled as "Paid partnership")</span>
                </label>
              </div>
              <div id="commercialWarn" class="warn" style="display:none;">
                Please select at least one disclosure option ("Your brand" or "Branded content") to continue.
              </div>
            </div>
          </div>

          <div id="legalNotice" class="legal">
            By posting, you agree to TikTok's <a href="https://www.tiktok.com/legal/page/global/music-usage-confirmation/en" target="_blank" rel="noopener">Music Usage Confirmation</a>.
          </div>

          <button id="publishBtn" class="btn-tiktok" disabled onclick="submitPublish()">Publish to TikTok</button>
          <div class="sub" style="margin-top:10px;">
            Note: After publishing, it may take a few minutes for your video to finish processing and appear on your TikTok profile.
          </div>

          <div id="statusBanner" class="ok-banner" style="display:none;"></div>
        </div>
      </div>
    </div>

    <div class="footer-links">
      <a href="https://satsumanian.github.io/tom-history-pipeline/terms.html" target="_blank">Terms of Service</a> |
      <a href="https://satsumanian.github.io/tom-history-pipeline/privacy.html" target="_blank">Privacy Policy</a>
    </div>
  </div>

  <script>
    let STATE = null;
    let videoDurationSec = 0;

    const PRIVACY_LABELS = {
      "PUBLIC_TO_EVERYONE": "Public to everyone",
      "MUTUAL_FOLLOW_FRIENDS": "Friends (Mutual followers)",
      "FOLLOWER_OF_CREATOR": "Followers",
      "SELF_ONLY": "Only me (Private)"
    };

    async function loadState() {
      const res = await fetch("/api/state");
      STATE = await res.json();

      const errBox = document.getElementById("errorBox");
      if (STATE.last_error) {
        errBox.textContent = STATE.last_error;
        errBox.style.display = "block";
      } else {
        errBox.style.display = "none";
      }

      if (!STATE.authenticated) {
        document.getElementById("loginCard").style.display = "block";
        document.getElementById("publishCard").style.display = "none";
        return;
      }

      document.getElementById("loginCard").style.display = "none";
      document.getElementById("publishCard").style.display = "block";

      const ci = STATE.creator_info || {};
      document.getElementById("creatorName").textContent = ci.creator_nickname || "TikTok Creator";
      document.getElementById("creatorHandle").textContent = ci.creator_username ? ("@" + ci.creator_username) : "Connected via TikTok OAuth 2.0";
      if (ci.creator_avatar_url) {
        document.getElementById("creatorAvatar").src = ci.creator_avatar_url;
      }

      const cap = document.getElementById("captionInput");
      cap.value = STATE.default_caption || "";
      document.getElementById("charCount").textContent = cap.value.length;
      cap.addEventListener("input", () => {
        document.getElementById("charCount").textContent = cap.value.length;
        validateForm();
      });

      const sel = document.getElementById("privacySelect");
      sel.innerHTML = '<option value="">-- Select privacy setting --</option>';
      const opts = ci.privacy_level_options || ["SELF_ONLY"];
      opts.forEach(opt => {
        const o = document.createElement("option");
        o.value = opt;
        o.textContent = PRIVACY_LABELS[opt] || opt;
        sel.appendChild(o);
      });

      // Interaction toggles MUST default to unchecked (OFF), and disable if blocked in creator account settings
      setupInteraction("chkComment", "lblComment", !!ci.comment_disabled);
      setupInteraction("chkDuet", "lblDuet", !!ci.duet_disabled);
      setupInteraction("chkStitch", "lblStitch", !!ci.stitch_disabled);

      sel.addEventListener("change", validateForm);
      document.getElementById("chkCommercial").addEventListener("change", updateCommercialUI);
      document.getElementById("chkYourBrand").addEventListener("change", updateCommercialUI);
      document.getElementById("chkBrandedContent").addEventListener("change", updateCommercialUI);

      const vid = document.getElementById("videoPreview");
      vid.addEventListener("loadedmetadata", () => {
        videoDurationSec = Math.round(vid.duration || 0);
        const maxDur = ci.max_video_post_duration_sec || 600;
        document.getElementById("videoMeta").textContent = `Duration: ${videoDurationSec}s (Max allowed: ${maxDur}s)`;
        validateForm();
      });

      validateForm();
    }

    function setupInteraction(chkId, lblId, isDisabledByAccount) {
      const chk = document.getElementById(chkId);
      const lbl = document.getElementById(lblId);
      chk.checked = false;
      if (isDisabledByAccount) {
        chk.disabled = true;
        lbl.classList.add("disabled");
        lbl.title = "Disabled in your TikTok account privacy settings";
      }
    }

    function updateCommercialUI() {
      const on = document.getElementById("chkCommercial").checked;
      const panel = document.getElementById("commercialPanel");
      const yourB = document.getElementById("chkYourBrand").checked;
      const branded = document.getElementById("chkBrandedContent").checked;
      panel.style.display = on ? "block" : "none";

      // Branded content cannot be posted with SELF_ONLY visibility
      const sel = document.getElementById("privacySelect");
      const privOpt = Array.from(sel.options).find(o => o.value === "SELF_ONLY");
      const bNote = document.getElementById("brandedPrivacyNote");
      if (on && branded) {
        if (privOpt) {
          privOpt.disabled = true;
          if (sel.value === "SELF_ONLY") sel.value = "";
        }
        bNote.style.display = "block";
      } else {
        if (privOpt) privOpt.disabled = false;
        bNote.style.display = "none";
      }

      // Dynamic legal declaration text per TikTok UX Guidelines
      const legal = document.getElementById("legalNotice");
      if (on && branded) {
        legal.innerHTML = 'By posting, you agree to TikTok\\'s <a href="https://www.tiktok.com/legal/page/global/bc-policy/en" target="_blank" rel="noopener">Branded Content Policy</a> and <a href="https://www.tiktok.com/legal/page/global/music-usage-confirmation/en" target="_blank" rel="noopener">Music Usage Confirmation</a>.';
      } else {
        legal.innerHTML = 'By posting, you agree to TikTok\\'s <a href="https://www.tiktok.com/legal/page/global/music-usage-confirmation/en" target="_blank" rel="noopener">Music Usage Confirmation</a>.';
      }

      document.getElementById("commercialWarn").style.display = (on && !yourB && !branded) ? "block" : "none";
      validateForm();
    }

    function validateForm() {
      if (!STATE || !STATE.authenticated) return;
      const ci = STATE.creator_info || {};
      const privacy = document.getElementById("privacySelect").value;
      const commOn = document.getElementById("chkCommercial").checked;
      const yourB = document.getElementById("chkYourBrand").checked;
      const branded = document.getElementById("chkBrandedContent").checked;

      let ok = Boolean(privacy) && STATE.has_video;
      if (commOn && !yourB && !branded) ok = false;
      if (commOn && branded && privacy === "SELF_ONLY") ok = false;
      if (ci.max_video_post_duration_sec && videoDurationSec > ci.max_video_post_duration_sec) ok = false;

      document.getElementById("publishBtn").disabled = !ok;
    }

    async function submitPublish() {
      const btn = document.getElementById("publishBtn");
      const banner = document.getElementById("statusBanner");
      btn.disabled = true;
      banner.style.display = "block";
      banner.textContent = "Uploading video to TikTok Content Posting API v2... Please wait.";

      const payload = {
        title: document.getElementById("captionInput").value,
        privacy_level: document.getElementById("privacySelect").value,
        allow_comment: document.getElementById("chkComment").checked,
        allow_duet: document.getElementById("chkDuet").checked,
        allow_stitch: document.getElementById("chkStitch").checked,
        is_aigc: document.getElementById("chkAigc").checked,
        commercial_on: document.getElementById("chkCommercial").checked,
        your_brand: document.getElementById("chkYourBrand").checked,
        branded_content: document.getElementById("chkBrandedContent").checked
      };

      const res = await fetch("/api/publish", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(payload)
      });
      const out = await res.json();
      if (!res.ok || out.error) {
        banner.textContent = "Publish Error: " + (out.error || "Unknown error");
        btn.disabled = false;
        return;
      }

      banner.textContent = `Upload accepted (publish_id: ${out.publish_id}). Checking processing status...`;
      pollPublishStatus(out.publish_id);
    }

    async function pollPublishStatus(publishId) {
      const banner = document.getElementById("statusBanner");
      for (let i = 0; i < 10; i++) {
        await new Promise(r => setTimeout(r, 3000));
        const res = await fetch("/api/status?publish_id=" + encodeURIComponent(publishId));
        const st = await res.json();
        banner.textContent = `TikTok Status: ${st.status} (publish_id: ${publishId})`;
        if (st.status === "PUBLISH_COMPLETE" || st.status === "SEND_TO_USER_INBOX") {
          banner.textContent = `Success! Video published to TikTok (${st.status}). It will appear on your profile shortly.`;
          document.getElementById("publishBtn").disabled = false;
          return;
        }
        if (st.status === "FAILED") {
          banner.textContent = `TikTok reported FAILED (${st.fail_reason || "unknown"}).`;
          document.getElementById("publishBtn").disabled = false;
          return;
        }
      }
      document.getElementById("publishBtn").disabled = false;
    }

    loadState();
  </script>
</body>
</html>
"""


class TikTokPortalHandler(BaseHTTPRequestHandler):
    """TikTok UX審査＆OAuthコールバック受け取り用ローカルHTTPハンドラ"""

    def log_message(self, fmt: str, *args) -> None:
        print(f"  [Portal] {fmt % args}", flush=True)

    def _send_json(self, data: dict, status: int = 200) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _redirect(self, location: str) -> None:
        self.send_response(302)
        self.send_header("Location", location)
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/":
            raw = PORTAL_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return

        if path == "/api/state":
            vid = _get_sample_video_path()
            self._send_json(
                {
                    "authenticated": bool(SESSION["access_token"]),
                    "creator_info": SESSION["creator_info"],
                    "has_video": vid is not None,
                    "video_name": vid.name if vid else None,
                    "default_caption": _get_default_caption(),
                    "last_error": SESSION["last_error"],
                }
            )
            return

        if path == "/media/preview.mp4":
            vid = _get_sample_video_path()
            if not vid:
                self.send_error(404, "No MP4 found in output/")
                return
            data = vid.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if path == "/oauth/start":
            client_key = os.environ.get("TIKTOK_CLIENT_KEY", "").strip()
            if not client_key:
                SESSION["last_error"] = ".env に TIKTOK_CLIENT_KEY が設定されていません。"
                self._redirect("/")
                return
            verifier, challenge = _generate_pkce()
            state_tok = secrets.token_hex(12)
            SESSION["code_verifier"] = verifier
            SESSION["oauth_state"] = state_tok
            SESSION["last_error"] = ""

            params = {
                "client_key": client_key,
                "response_type": "code",
                "scope": "user.info.basic,video.upload,video.publish",
                "redirect_uri": SESSION["redirect_uri"],
                "state": state_tok,
                "code_challenge": challenge,
                "code_challenge_method": "S256",
            }
            self._redirect(f"https://www.tiktok.com/v2/auth/authorize/?{urllib.parse.urlencode(params)}")
            return

        if path == "/oauth/callback":
            qs = urllib.parse.parse_qs(parsed.query)
            if "error" in qs:
                SESSION["last_error"] = f"TikTok OAuth Error: {qs.get('error_description', qs['error'])[0]}"
                self._redirect("/")
                return

            code = urllib.parse.unquote(qs.get("code", [""])[0])
            client_key = os.environ.get("TIKTOK_CLIENT_KEY", "").strip()
            client_secret = os.environ.get("TIKTOK_CLIENT_SECRET", "").strip()

            try:
                res = requests.post(
                    "https://open.tiktokapis.com/v2/oauth/token/",
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                    data={
                        "client_key": client_key,
                        "client_secret": client_secret,
                        "code": code,
                        "grant_type": "authorization_code",
                        "redirect_uri": SESSION["redirect_uri"],
                        "code_verifier": SESSION["code_verifier"],
                    },
                    timeout=30,
                )
                res.raise_for_status()
                tok = res.json()
                if "access_token" not in tok:
                    raise RuntimeError(f"Token response error: {tok}")

                SESSION["access_token"] = tok["access_token"]
                SESSION["refresh_token"] = tok.get("refresh_token", "")
                SESSION["open_id"] = tok.get("open_id", "")
                SESSION["creator_info"] = _fetch_creator_info(SESSION["access_token"])
                SESSION["last_error"] = ""

                if SESSION["refresh_token"]:
                    upsert_env_vars(
                        {
                            "TIKTOK_REFRESH_TOKEN": SESSION["refresh_token"],
                            "TIKTOK_POST_MODE": "auto_direct",
                            "TIKTOK_DEFER_TO_US_PRIME": "true",
                        }
                    )
                    save_rotated_tiktok_token(client_key, client_secret, SESSION["refresh_token"])
                    print("\n============================================================", flush=True)
                    print("[TikTok OAuth 保存完了] .env と暗号化ストア (tiktok_token_state.enc) を更新しました！", flush=True)
                    print("GitHub へ `git add tiktok_token_state.enc && git commit && git push` するだけでクラウド側も自動連携されます。", flush=True)
                    print(f"（任意）GitHub Secrets 用 TIKTOK_REFRESH_TOKEN = {SESSION['refresh_token']}", flush=True)
                    print("============================================================\n", flush=True)
            except Exception as e:
                SESSION["last_error"] = str(e)
            self._redirect("/")
            return

        if path == "/oauth/logout":
            SESSION["access_token"] = ""
            SESSION["creator_info"] = None
            self._redirect("/")
            return

        if path == "/api/status":
            qs = urllib.parse.parse_qs(parsed.query)
            pub_id = qs.get("publish_id", [""])[0]
            try:
                st_res = requests.post(
                    "https://open.tiktokapis.com/v2/post/publish/status/fetch/",
                    headers={
                        "Authorization": f"Bearer {SESSION['access_token']}",
                        "Content-Type": "application/json; charset=UTF-8",
                    },
                    json={"publish_id": pub_id},
                    timeout=20,
                )
                d = st_res.json().get("data", {})
                self._send_json({"status": d.get("status", "PROCESSING_UPLOAD"), "fail_reason": d.get("fail_reason", "")})
            except Exception as e:
                self._send_json({"status": "ERROR", "fail_reason": str(e)}, status=500)
            return

        self.send_error(404)

    def do_POST(self) -> None:
        if self.path != "/api/publish":
            self.send_error(404)
            return

        if not SESSION["access_token"]:
            self._send_json({"error": "Not authenticated"}, status=401)
            return

        vid = _get_sample_video_path()
        if not vid:
            self._send_json({"error": "output/final_tiktok.mp4 が見つかりません"}, status=400)
            return

        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length).decode("utf-8"))

        file_size = vid.stat().st_size
        # TikTok FILE_UPLOAD 仕様: 64MB以下は1チャンク一括、64MB超は floor(file_size / chunk_size) で最終チャンクに端数を合算する
        if file_size <= 64 * 1024 * 1024:
            chunk_size = file_size
            total_chunks = 1
        else:
            chunk_size = 32 * 1024 * 1024
            total_chunks = max(1, file_size // chunk_size)

        post_info = {
            "title": payload.get("title", "")[:2200],
            "privacy_level": payload["privacy_level"],
            "disable_comment": not bool(payload.get("allow_comment")),
            "disable_duet": not bool(payload.get("allow_duet")),
            "disable_stitch": not bool(payload.get("allow_stitch")),
            "is_aigc": bool(payload.get("is_aigc")),
        }
        if payload.get("commercial_on"):
            post_info["brand_content_toggle"] = bool(payload.get("branded_content"))
            post_info["brand_organic_toggle"] = bool(payload.get("your_brand"))

        try:
            init_res = requests.post(
                "https://open.tiktokapis.com/v2/post/publish/video/init/",
                headers={
                    "Authorization": f"Bearer {SESSION['access_token']}",
                    "Content-Type": "application/json; charset=UTF-8",
                },
                json={
                    "post_info": post_info,
                    "source_info": {
                        "source": "FILE_UPLOAD",
                        "video_size": file_size,
                        "chunk_size": chunk_size,
                        "total_chunk_count": total_chunks,
                    },
                },
                timeout=30,
            )
            body = init_res.json()
            if init_res.status_code != 200 or "upload_url" not in body.get("data", {}):
                self._send_json({"error": json.dumps(body, ensure_ascii=False)}, status=400)
                return

            upload_url = body["data"]["upload_url"]
            publish_id = body["data"].get("publish_id", "")

            with open(vid, "rb") as f:
                offset = 0
                for idx in range(total_chunks):
                    read_len = (file_size - offset) if idx == total_chunks - 1 else chunk_size
                    chunk = f.read(read_len)
                    start_b = offset
                    end_b = offset + len(chunk) - 1
                    offset += len(chunk)
                    up = requests.put(
                        upload_url,
                        headers={
                            "Content-Type": "video/mp4",
                            "Content-Length": str(len(chunk)),
                            "Content-Range": f"bytes {start_b}-{end_b}/{file_size}",
                        },
                        data=chunk,
                        timeout=120,
                    )
                    up.raise_for_status()

            self._send_json({"publish_id": publish_id})
        except Exception as e:
            self._send_json({"error": str(e)}, status=500)


def main():
    parser = argparse.ArgumentParser(description="TikTok Direct Post 審査通過用 Webポータル & 初回OAuth取得サーバー")
    parser.add_argument("--port", type=int, default=8080, help="ローカル待ち受けポート（デフォルト: 8080）")
    parser.add_argument(
        "--redirect-uri",
        type=str,
        default=DEFAULT_REDIRECT_URI,
        help="TikTok Login Kit に登録した HTTPS Redirect URI",
    )
    parser.add_argument("--no-browser", action="store_true", help="起動時に自動でブラウザを開かない")
    args = parser.parse_args()

    SESSION["redirect_uri"] = args.redirect_uri
    url = f"http://localhost:{args.port}"
    server = ThreadingHTTPServer(("127.0.0.1", args.port), TikTokPortalHandler)

    print("============================================================", flush=True)
    print(f"GeoMystery Studio — TikTok Direct Post Portal 起動完了: {url}", flush=True)
    print(f"Redirect URI : {SESSION['redirect_uri']}", flush=True)
    print("終了するには Ctrl+C を押してください。", flush=True)
    print("============================================================", flush=True)

    if not args.no_browser:
        webbrowser.open(url)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[Portal] サーバーを終了しました。", flush=True)
        server.server_close()


if __name__ == "__main__":
    main()
