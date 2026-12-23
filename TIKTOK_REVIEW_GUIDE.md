# TikTok 公式API（Direct Post）再審査突破 ＆ 将来の3アカウント自動投稿ガイド

前回の審査却下理由：
> **ウェブサイトのURL**: 第三者のホスティングサブドメイン（`github.io`）ではなく、ご自身の独自ドメインでホストされている恒久的な公式ウェブサイトである必要があります。

本リポジトリの `docs/` サイトと [tiktok_audit_portal.py](tiktok_audit_portal.py) は、**独自ドメインを取得した瞬間に再審査一発通過を狙える構成へ全面刷新済み**です（個人ツール表記・`.env`・`GitHub Actions`・GitHubリンクは完全撤去済み）。

---

## 最安・最速ルート：独自ドメイン（年$1〜$10）＋ GitHub Pages 無料ホスティング

サーバー代は **$0のまま**、独自ドメインを1つ取得して今の GitHub Pages へ紐づけるだけで要件を100%満たせます。1アプリが審査を通れば **3アカウントすべて同じアプリで自動投稿可能** です。

### Step 1. 独自ドメインを1つ取得
* Cloudflare Registrar / Porkbun / Namecheap 等で取得（例：`atlascaststudio.com` 等、`.com` 年約$10、`.xyz` 等は初年度$1〜$3）。

### Step 2. DNS設定 ＋ GitHub Pages カスタムドメイン設定
1. ドメイン管理画面のDNS設定で、Apexドメインの **Aレコード** 4本を GitHub Pages に向ける：
   * `185.199.108.153`
   * `185.199.109.153`
   * `185.199.110.153`
   * `185.199.111.153`
2. GitHub リポジトリの **Settings → Pages → Custom domain** に取得したドメイン（例：`atlascaststudio.com`）を入力して保存し、**Enforce HTTPS** にチェックを入れる（自動で `docs/CNAME` が作成され、無料SSL証明書が発行されます）。
3. `.env` に以下2行を追加する（コードの書き換え不要）：
   ```env
   APP_PUBLIC_BASE_URL=https://yourdomain.com
   TIKTOK_REDIRECT_URI=https://yourdomain.com/callback.html
   ```

### Step 3. TikTok Developer Portal のURL差し替え＆再申請
* **Web/Desktop URL**: `https://yourdomain.com/`
* **Terms of Service URL**: `https://yourdomain.com/terms.html`
* **Privacy Policy URL**: `https://yourdomain.com/privacy.html`
* **Login Kit Redirect URI**: `https://yourdomain.com/callback.html`
* **URL Property Verification**: TikTok Developer Portal から新しいドメイン用の認証テキストファイルを `docs/` へ配置して `git push`。

### Step 4. 英語アプリ説明テンプレート（再提出用）
```text
AtlasCast Studio is a multi-channel desktop publishing workspace for independent short-form documentary creators covering geography, business history, and science. Creators connect their authorized TikTok accounts via Login Kit, preview 9:16 video masters with custom captions and cover frame selection, explicitly choose privacy visibility (no pre-selected default), configure interaction settings synced with /creator_info/query/, apply commercial/AI disclosures when applicable, and submit videos directly via Content Posting API v2.
```

### Step 5. 45秒デモ録画チェックリスト（`python tiktok_audit_portal.py`）
1. 「Continue with TikTok」をクリックし、OAuth承認画面からポータルへ戻る流れを録画。
2. 認証後にクリエイター名・アイコン・最大動画長が表示され、動画プレビュー再生とキャプション編集を見せる。
3. 公開範囲（初期値未選択）を手動で選択し、Comment/Duet/Stitchチェックボックスと商用コンテンツ開示トグル（ON→Your brand / Branded content 選択・Private禁止連動）を操作する。
4. 動的同意文言（Music Usage Confirmation）を確認して「Publish to TikTok」を押し、処理完了ステータス＆実際のTikTokプロフィール反映まで映す。

---

## 独自ドメインを取得せず、審査待ちゼロで3アカウントTikTokを動かす代替ルート

将来 TikTok を再開する際、独自ドメインの代わりに審査済みブリッジ（`Upload-Post API`）を使うことも可能です。
GitHub Variables / Secrets に以下を設定するだけで、そのまま3アカウントのTikTok自動公開が稼働します。

* GitHub Variables: `RENDER_TARGET=all`, `ENABLE_TIKTOK_PUBLISH=true`
* GitHub Secrets:
  * `UPLOAD_POST_API_KEY`
  * `UPLOAD_POST_USER`（Ch.1）
  * `UPLOAD_POST_USER_MONEY_LOOPHOLES`（Ch.2）
  * `UPLOAD_POST_USER_EXTREME_SCIENCE`（Ch.3）
