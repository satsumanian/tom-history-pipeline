"""AtlasCast Studio — TikTok Content Posting API (Direct Post) 審査通過＆3チャンネルOAuth取得用 Webポータル

起動コマンド:
    python tiktok_audit_portal.py --channel geo_mystery
    python tiktok_audit_portal.py --channel money_loopholes
    python tiktok_audit_portal.py --channel extreme_science

機能:
1. TikTok Content Sharing UX Guidelines に100%準拠したクリエイター投稿画面を起動。
2. 3チャンネル切替に対応し、認証完了時に各チャンネル専用の環境変数キーと暗号化ストアへ自動保存。
3. 独自ドメイン取得後は `.env` に `APP_PUBLIC_BASE_URL=https://yourdomain.com` または `TIKTOK_REDIRECT_URI` を
   設定するだけでコード無改造のまま即座に審査URLへ切り替え可能。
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
from channels import CHANNELS, get_channel, list_channel_ids
from tiktok_token_store import save_rotated_tiktok_token

load_dotenv()

ROOT = Path(__file__).parent


def _resolve_public_base_url() -> str:
    base = (os.environ.get("APP_PUBLIC_BASE_URL") or "").strip().rstrip("/")
    if base:
        return base
    return "https://satsumanian.github.io/tom-history-pipeline"


def _resolve_redirect_uri() -> str:
    env_uri = (os.environ.get("TIKTOK_REDIRECT_URI") or "").strip()
    if env_uri:
        return env_uri
    return f"{_resolve_public_base_url()}/callback.html"


SESSION: dict = {
    "channel_id": "geo_mystery",
    "code_verifier": "",
    "oauth_state": "",
    "redirect_uri": _resolve_redirect_uri(),
    "public_base_url": _resolve_public_base_url(),
    "access_token": "",
    "refresh_token": "",
    "open_id": "",
    "creator_info": None,
    "last_error": "",
}


def _generate_pkce() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    return verifier, challenge


def _get_sample_video_path(channel_id: str) -> Path | None:
    ch = get_channel(channel_id)
    for name in ("final_tiktok.mp4", "final_youtube.mp4", "final.mp4"):
        p = ch.output_dir / name
        if p.exists():
            return p
    # 新規チャンネルにまだ動画がない場合はCh.1のテスト動画にフォールバック（審査録画用）
    for name in ("final_tiktok.mp4", "final_youtube.mp4", "final.mp4"):
        p = ROOT / "output" / name
        if p.exists():
            return p
    return None


def _get_default_caption(channel_id: str) -> str:
    ch = get_channel(channel_id)
    sp = ch.output_dir / "script.json"
    if sp.exists():
        try:
            sc = json.loads(sp.read_text(encoding="utf-8"))
            beats = sc.get("beats", [])
            hook = beats[0]["line"].strip() if beats else sc.get("title", "")
            return f"{hook} {ch.default_tiktok_hashtags}"
        except Exception:
            pass
    return f"Original short-form documentary from {ch.brand_name}. {ch.default_tiktok_hashtags}"


def _fetch_creator_info(access_token: str) -> dict:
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


def _render_portal_html() -> str:
    base = SESSION["public_base_url"]
    ch_options = "".join(
        f'<option value="{cid}">{CHANNELS[cid].display_name} ({cid})</option>' for cid in list_channel_ids()
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>AtlasCast Studio — Official TikTok Direct Post Publisher</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #070c18; color: #eef2ff; margin: 0; padding: 24px 20px; }}
    .container {{ max-width: 980px; margin: 0 auto; }}
    .topbar {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 22px; padding-bottom: 16px; border-bottom: 1px solid #223057; flex-wrap: wrap; gap: 14px; }}
    .brand {{ display: flex; align-items: center; gap: 12px; }}
    .logo {{ width: 38px; height: 38px; border-radius: 10px; background: linear-gradient(135deg, #22d3ee, #3b82f6); display: flex; align-items: center; justify-content: center; font-weight: 900; color: #050a14; }}
    .brand h1 {{ font-size: 20px; margin: 0; }}
    .sub {{ font-size: 13px; color: #9aa8d1; }}
    .card {{ background: #10182d; border: 1px solid #223057; border-radius: 16px; padding: 26px; margin-bottom: 20px; }}
    .grid {{ display: grid; grid-template-columns: 300px 1fr; gap: 28px; align-items: start; }}
    @media (max-width: 780px) {{ .grid {{ grid-template-columns: 1fr; }} }}
    video {{ width: 100%; border-radius: 12px; background: #050811; border: 1px solid #2b3b68; aspect-ratio: 9 / 16; }}
    .btn-tiktok {{ display: inline-flex; align-items: center; gap: 10px; background: #fe2c55; color: #fff; font-weight: 700; font-size: 15px; border: none; border-radius: 10px; padding: 13px 22px; cursor: pointer; text-decoration: none; }}
    .btn-tiktok:hover {{ background: #e62249; }}
    .btn-tiktok:disabled {{ background: #47506e; cursor: not-allowed; opacity: 0.65; }}
    .btn-outline {{ background: transparent; color: #9db4ff; border: 1px solid #35487d; padding: 8px 14px; border-radius: 8px; cursor: pointer; font-size: 13px; text-decoration: none; }}
    .creator-bar {{ display: flex; align-items: center; justify-content: space-between; background: #0b1222; border: 1px solid #283863; padding: 12px 16px; border-radius: 12px; margin-bottom: 18px; }}
    .creator-left {{ display: flex; align-items: center; gap: 12px; }}
    .avatar {{ width: 42px; height: 42px; border-radius: 50%; object-fit: cover; background: #26345c; }}
    .field {{ margin-bottom: 18px; }}
    .field label.title {{ display: block; font-weight: 600; font-size: 14px; margin-bottom: 7px; color: #dce4ff; }}
    textarea, select, input[type="number"] {{ width: 100%; background: #0a101f; color: #eef2ff; border: 1px solid #2e3f6e; border-radius: 10px; padding: 11px 13px; font-size: 14px; font-family: inherit; }}
    textarea {{ min-height: 92px; resize: vertical; }}
    .checks {{ display: flex; gap: 20px; flex-wrap: wrap; }}
    .chk {{ display: flex; align-items: center; gap: 8px; font-size: 14px; cursor: pointer; }}
    .chk.disabled {{ opacity: 0.45; cursor: not-allowed; }}
    .disclosure-box {{ background: #0b1222; border: 1px solid #2a3a66; border-radius: 12px; padding: 14px 16px; margin-top: 10px; }}
    .warn {{ color: #ffb86c; font-size: 13px; margin-top: 6px; }}
    .err {{ background: #3b1422; border: 1px solid #fe2c55; color: #ffd4dc; padding: 12px 16px; border-radius: 10px; margin-bottom: 16px; font-size: 14px; }}
    .ok-banner {{ background: #103326; border: 1px solid #26a269; color: #c7f9df; padding: 14px 16px; border-radius: 10px; margin-top: 14px; font-size: 14px; }}
    .legal {{ font-size: 13px; color: #b4c0e4; background: #0b1222; padding: 12px 14px; border-radius: 10px; border-left: 3px solid #25f4ee; margin-bottom: 16px; }}
    .legal a {{ color: #6eb5ff; }}
    .footer-links {{ font-size: 12px; color: #7f8db8; text-align: center; margin-top: 24px; }}
    .footer-links a {{ color: #9db4ff; margin: 0 10px; }}
  </style>
</head>
<body>
  <div class="container">
    <div class="topbar">
      <div class="brand">
        <div class="logo">AC</div>
        <div>
          <h1>AtlasCast Studio</h1>
          <div class="sub">Multi-Channel Documentary Publisher &amp; TikTok Direct Post Workspace</div>
        </div>
      </div>
      <div style="display:flex; align-items:center; gap:10px;">
        <span class="sub">Channel Profile:</span>
        <select id="channelSelect" style="width:auto; padding:8px 12px;" onchange="switchChannel(this.value)">
          {ch_options}
        </select>
      </div>
    </div>

    <div id="errorBox" class="err" style="display:none;"></div>
    <div id="durationErrorBox" class="err" style="display:none;"></div>

    <div id="loginCard" class="card" style="display:none; text-align:center; padding:48px 24px;">
      <h2>Connect Your TikTok Creator Account</h2>
      <p class="sub" style="max-width:540px; margin:0 auto 24px;">
        Sign in with TikTok Login Kit to preview your rendered documentary master, configure privacy visibility,
        interaction permissions, and commercial disclosures, and publish directly to TikTok.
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
          <div class="field" style="margin-top:14px;">
            <label class="title" for="coverSecInput">Cover Frame Timestamp (seconds)</label>
            <input type="number" id="coverSecInput" min="0" step="0.5" value="0.5" />
          </div>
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
              Branded content visibility cannot be set to private ("Only me"). Please select Public or Friends.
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
              <strong>AI-generated content</strong> (Disclose AI-assisted voiceover or graphics)
            </label>
          </div>

          <div class="field">
            <label class="chk">
              <input type="checkbox" id="chkCommercial" />
              <strong>Content disclosure</strong> (Turn on to indicate this video promotes yourself, a brand, product, or service)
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
                You need to indicate if your content promotes yourself, a third party, or both before posting.
              </div>
            </div>
          </div>

          <div id="legalNotice" class="legal">
            By posting, you agree to TikTok's <a href="https://www.tiktok.com/legal/page/global/music-usage-confirmation/en" target="_blank" rel="noopener">Music Usage Confirmation</a>.
          </div>

          <button id="publishBtn" class="btn-tiktok" disabled onclick="submitPublish()" title="Complete required fields to publish">Publish to TikTok</button>
          <div class="sub" style="margin-top:10px;">
            Note: After publishing, it may take a few minutes for your video to process and appear on your TikTok profile.
          </div>

          <div id="statusBanner" class="ok-banner" style="display:none;"></div>
        </div>
      </div>
    </div>

    <div class="footer-links">
      <a href="{base}/index.html" target="_blank">Official Website</a> |
      <a href="{base}/terms.html" target="_blank">Terms of Service</a> |
      <a href="{base}/privacy.html" target="_blank">Privacy Policy</a>
    </div>
  </div>

  <script>
    let STATE = null;
    let videoDurationSec = 0;

    const PRIVACY_LABELS = {{
      "PUBLIC_TO_EVERYONE": "Public to everyone",
      "MUTUAL_FOLLOW_FRIENDS": "Friends (Mutual followers)",
      "FOLLOWER_OF_CREATOR": "Followers",
      "SELF_ONLY": "Only me (Private)"
    }};

    async function switchChannel(cid) {{
      await fetch("/api/channel?id=" + encodeURIComponent(cid), {{ method: "POST" }});
      window.location.reload();
    }}

    async function loadState() {{
      const res = await fetch("/api/state");
      STATE = await res.json();
      document.getElementById("channelSelect").value = STATE.channel_id;

      const errBox = document.getElementById("errorBox");
      if (STATE.last_error) {{
        errBox.textContent = STATE.last_error;
        errBox.style.display = "block";
      }} else {{
        errBox.style.display = "none";
      }}

      if (!STATE.authenticated) {{
        document.getElementById("loginCard").style.display = "block";
        document.getElementById("publishCard").style.display = "none";
        return;
      }}

      document.getElementById("loginCard").style.display = "none";
      document.getElementById("publishCard").style.display = "block";

      const ci = STATE.creator_info || {{}};
      document.getElementById("creatorName").textContent = ci.creator_nickname || "TikTok Creator";
      document.getElementById("creatorHandle").textContent = ci.creator_username ? ("@" + ci.creator_username) : "Connected via TikTok OAuth 2.0";
      if (ci.creator_avatar_url) {{
        document.getElementById("creatorAvatar").src = ci.creator_avatar_url;
      }}

      const cap = document.getElementById("captionInput");
      cap.value = STATE.default_caption || "";
      document.getElementById("charCount").textContent = cap.value.length;
      cap.addEventListener("input", () => {{
        document.getElementById("charCount").textContent = cap.value.length;
        validateForm();
      }});

      const sel = document.getElementById("privacySelect");
      sel.innerHTML = '<option value="">-- Select privacy setting --</option>';
      const opts = ci.privacy_level_options || ["SELF_ONLY"];
      opts.forEach(opt => {{
        const o = document.createElement("option");
        o.value = opt;
        o.textContent = PRIVACY_LABELS[opt] || opt;
        sel.appendChild(o);
      }});

      setupInteraction("chkComment", "lblComment", !!ci.comment_disabled);
      setupInteraction("chkDuet", "lblDuet", !!ci.duet_disabled);
      setupInteraction("chkStitch", "lblStitch", !!ci.stitch_disabled);

      sel.addEventListener("change", validateForm);
      document.getElementById("chkCommercial").addEventListener("change", updateCommercialUI);
      document.getElementById("chkYourBrand").addEventListener("change", updateCommercialUI);
      document.getElementById("chkBrandedContent").addEventListener("change", updateCommercialUI);

      const vid = document.getElementById("videoPreview");
      vid.addEventListener("loadedmetadata", () => {{
        videoDurationSec = Math.round(vid.duration || 0);
        const maxDur = ci.max_video_post_duration_sec || 600;
        document.getElementById("videoMeta").textContent = `Duration: ${{videoDurationSec}}s (Max allowed by creator account: ${{maxDur}}s)`;
        const durErr = document.getElementById("durationErrorBox");
        if (videoDurationSec > maxDur) {{
          durErr.textContent = `Video duration (${{videoDurationSec}}s) exceeds your TikTok account maximum limit (${{maxDur}}s). Publishing is disabled.`;
          durErr.style.display = "block";
        }} else {{
          durErr.style.display = "none";
        }}
        validateForm();
      }});

      validateForm();
    }}

    function setupInteraction(chkId, lblId, isDisabledByAccount) {{
      const chk = document.getElementById(chkId);
      const lbl = document.getElementById(lblId);
      chk.checked = false;
      if (isDisabledByAccount) {{
        chk.disabled = true;
        lbl.classList.add("disabled");
        lbl.title = "Disabled in your TikTok account privacy settings";
      }}
    }}

    function updateCommercialUI() {{
      const on = document.getElementById("chkCommercial").checked;
      const panel = document.getElementById("commercialPanel");
      const yourB = document.getElementById("chkYourBrand").checked;
      const branded = document.getElementById("chkBrandedContent").checked;
      panel.style.display = on ? "block" : "none";

      const sel = document.getElementById("privacySelect");
      const privOpt = Array.from(sel.options).find(o => o.value === "SELF_ONLY");
      const bNote = document.getElementById("brandedPrivacyNote");
      if (on && branded) {{
        if (privOpt) {{
          privOpt.disabled = true;
          privOpt.title = "Branded content visibility cannot be set to private.";
          if (sel.value === "SELF_ONLY") sel.value = "";
        }}
        bNote.style.display = "block";
      }} else {{
        if (privOpt) {{
          privOpt.disabled = false;
          privOpt.title = "";
        }}
        bNote.style.display = "none";
      }}

      const legal = document.getElementById("legalNotice");
      if (on && branded) {{
        legal.innerHTML = 'By posting, you agree to TikTok\\'s <a href="https://www.tiktok.com/legal/page/global/bc-policy/en" target="_blank" rel="noopener">Branded Content Policy</a> and <a href="https://www.tiktok.com/legal/page/global/music-usage-confirmation/en" target="_blank" rel="noopener">Music Usage Confirmation</a>.';
      }} else {{
        legal.innerHTML = 'By posting, you agree to TikTok\\'s <a href="https://www.tiktok.com/legal/page/global/music-usage-confirmation/en" target="_blank" rel="noopener">Music Usage Confirmation</a>.';
      }}

      document.getElementById("commercialWarn").style.display = (on && !yourB && !branded) ? "block" : "none";
      validateForm();
    }}

    function validateForm() {{
      if (!STATE || !STATE.authenticated) return;
      const ci = STATE.creator_info || {{}};
      const privacy = document.getElementById("privacySelect").value;
      const commOn = document.getElementById("chkCommercial").checked;
      const yourB = document.getElementById("chkYourBrand").checked;
      const branded = document.getElementById("chkBrandedContent").checked;

      let ok = Boolean(privacy) && STATE.has_video;
      let reason = "";
      if (!privacy) reason = "Select a privacy setting first.";
      if (commOn && !yourB && !branded) {{ ok = false; reason = "Select 'Your brand' or 'Branded content'."; }}
      if (commOn && branded && privacy === "SELF_ONLY") {{ ok = false; reason = "Branded content cannot be Private."; }}
      if (ci.max_video_post_duration_sec && videoDurationSec > ci.max_video_post_duration_sec) {{ ok = false; reason = "Video exceeds maximum allowed duration."; }}

      const btn = document.getElementById("publishBtn");
      btn.disabled = !ok;
      btn.title = ok ? "Publish directly to TikTok" : reason;
    }}

    async function submitPublish() {{
      const btn = document.getElementById("publishBtn");
      const banner = document.getElementById("statusBanner");
      btn.disabled = true;
      banner.style.display = "block";
      banner.textContent = "Uploading video to TikTok Content Posting API v2... Please wait.";

      const coverSec = parseFloat(document.getElementById("coverSecInput").value || "0.5");
      const payload = {{
        title: document.getElementById("captionInput").value,
        privacy_level: document.getElementById("privacySelect").value,
        allow_comment: document.getElementById("chkComment").checked,
        allow_duet: document.getElementById("chkDuet").checked,
        allow_stitch: document.getElementById("chkStitch").checked,
        is_aigc: document.getElementById("chkAigc").checked,
        commercial_on: document.getElementById("chkCommercial").checked,
        your_brand: document.getElementById("chkYourBrand").checked,
        branded_content: document.getElementById("chkBrandedContent").checked,
        video_cover_timestamp_ms: Math.max(0, Math.round(coverSec * 1000))
      }};

      const res = await fetch("/api/publish", {{
        method: "POST",
        headers: {{"Content-Type": "application/json"}},
        body: JSON.stringify(payload)
      }});
      const out = await res.json();
      if (!res.ok || out.error) {{
        banner.textContent = "Publish Error: " + (out.error || "Unknown error");
        btn.disabled = false;
        return;
      }}

      banner.textContent = `Upload accepted (publish_id: ${{out.publish_id}}). Checking processing status...`;
      pollPublishStatus(out.publish_id);
    }}

    async function pollPublishStatus(publishId) {{
      const banner = document.getElementById("statusBanner");
      for (let i = 0; i < 10; i++) {{
        await new Promise(r => setTimeout(r, 3000));
        const res = await fetch("/api/status?publish_id=" + encodeURIComponent(publishId));
        const st = await res.json();
        banner.textContent = `TikTok Status: ${{st.status}} (publish_id: ${{publishId}})`;
        if (st.status === "PUBLISH_COMPLETE" || st.status === "SEND_TO_USER_INBOX") {{
          banner.textContent = `Success! Video published to TikTok (${{st.status}}). It will appear on your profile shortly.`;
          document.getElementById("publishBtn").disabled = false;
          return;
        }}
        if (st.status === "FAILED") {{
          banner.textContent = `TikTok reported FAILED (${{st.fail_reason || "unknown"}}).`;
          document.getElementById("publishBtn").disabled = false;
          return;
        }}
      }}
      document.getElementById("publishBtn").disabled = false;
    }}

    loadState();
  </script>
</body>
</html>
"""


class TikTokPortalHandler(BaseHTTPRequestHandler):
    """TikTok UX審査＆3チャンネルOAuthコールバック受け取り用ローカルHTTPハンドラ"""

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
            raw = _render_portal_html().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return

        if path == "/api/state":
            cid = SESSION["channel_id"]
            vid = _get_sample_video_path(cid)
            self._send_json(
                {
                    "channel_id": cid,
                    "authenticated": bool(SESSION["access_token"]),
                    "creator_info": SESSION["creator_info"],
                    "has_video": vid is not None,
                    "video_name": vid.name if vid else None,
                    "default_caption": _get_default_caption(cid),
                    "last_error": SESSION["last_error"],
                }
            )
            return

        if path == "/media/preview.mp4":
            vid = _get_sample_video_path(SESSION["channel_id"])
            if not vid:
                self.send_error(404, "No preview MP4 found")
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
            ch = get_channel(SESSION["channel_id"])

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
                    env_key = ch.env_key("TIKTOK_REFRESH_TOKEN")
                    upsert_env_vars({env_key: SESSION["refresh_token"], "TIKTOK_POST_MODE": "auto_direct"})
                    save_rotated_tiktok_token(client_key, client_secret, SESSION["refresh_token"], channel=ch)
                    print(
                        f"\n[TikTok OAuth 保存完了/{ch.display_name}] .env ({env_key}) & {ch.enc_tiktok_token_path.name} を更新しました！\n",
                        flush=True,
                    )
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
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/channel":
            qs = urllib.parse.parse_qs(parsed.query)
            cid = qs.get("id", ["geo_mystery"])[0]
            if cid in CHANNELS:
                SESSION["channel_id"] = cid
                SESSION["access_token"] = ""
                SESSION["creator_info"] = None
            self._send_json({"channel_id": SESSION["channel_id"]})
            return

        if parsed.path != "/api/publish":
            self.send_error(404)
            return

        if not SESSION["access_token"]:
            self._send_json({"error": "Not authenticated"}, status=401)
            return

        vid = _get_sample_video_path(SESSION["channel_id"])
        if not vid:
            self._send_json({"error": "Preview MP4 not found"}, status=400)
            return

        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length).decode("utf-8"))
        file_size = vid.stat().st_size
        chunk_size = file_size if file_size <= 64 * 1024 * 1024 else 32 * 1024 * 1024
        total_chunks = 1 if file_size <= 64 * 1024 * 1024 else max(1, file_size // chunk_size)

        post_info = {
            "title": payload.get("title", "")[:2200],
            "privacy_level": payload["privacy_level"],
            "disable_comment": not bool(payload.get("allow_comment")),
            "disable_duet": not bool(payload.get("allow_duet")),
            "disable_stitch": not bool(payload.get("allow_stitch")),
            "is_aigc": bool(payload.get("is_aigc")),
            "video_cover_timestamp_ms": int(payload.get("video_cover_timestamp_ms", 500)),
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
    parser = argparse.ArgumentParser(description="AtlasCast Studio — TikTok 審査＆3チャンネルOAuth取得ポータル")
    parser.add_argument("--channel", type=str, default="geo_mystery", choices=list_channel_ids())
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--redirect-uri", type=str, default=_resolve_redirect_uri())
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    SESSION["channel_id"] = args.channel
    SESSION["redirect_uri"] = args.redirect_uri
    url = f"http://127.0.0.1:{args.port}"
    server = ThreadingHTTPServer(("127.0.0.1", args.port), TikTokPortalHandler)

    print("============================================================", flush=True)
    print(f"AtlasCast Studio — TikTok Publisher Portal: {url}", flush=True)
    print(f"Active Channel : {args.channel} | Redirect URI: {SESSION['redirect_uri']}", flush=True)
    print("終了するには Ctrl+C を押してください。", flush=True)
    print("============================================================", flush=True)

    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


if __name__ == "__main__":
    main()
