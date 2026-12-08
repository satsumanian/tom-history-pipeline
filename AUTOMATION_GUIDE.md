# Muse司令塔・米国ゴールデンタイム完全自動投稿システム（ルートA 公式無料版）導入手引き

詳細なステップバイステップ手順（アカウント作成・GitHub Pages公開・Google Cloud設定・TikTok公式API審査一発通過用のWebポータル録画と英語申請文テンプレート・GitHub Secrets登録）をまとめたガイドです。

## 主要ツールコマンド一覧（`c:\projects\tom-history-pipeline`）

```powershell
# 1. Google (YouTube Shorts & Google Drive) 初回OAuth認証 (.envへ自動保存)
.\.venv\Scripts\python.exe auth_setup.py

# 2. TikTok 公式API (ルートA) 初回OAuth認証 ＆ Direct Post審査デモ録画用Webポータル起動 (http://localhost:8080)
.\.venv\Scripts\python.exe tiktok_audit_portal.py

# 3. スマホの Muse (@muse.ai) へのブリーフィング通知テスト
.\.venv\Scripts\python.exe notifier.py --test

# 4. 配信予約時刻（米国東部時間 EST/EDT ⇔ 日本時間 JST）のドライラン確認
.\.venv\Scripts\python.exe publish_episode.py --dry-run
```

## TikTok 公式API 申請時に使用する公開URL一覧（GitHub Pages `/docs` 有効化後）
- **App Icon (1024x1024 PNG):** `docs/app_icon_1024.png`
- **Web/Desktop URL:** `https://satsumanian.github.io/tom-history-pipeline/`
- **Terms of Service URL:** `https://satsumanian.github.io/tom-history-pipeline/terms.html`
- **Privacy Policy URL:** `https://satsumanian.github.io/tom-history-pipeline/privacy.html`
- **Login Kit Redirect URI:** `https://satsumanian.github.io/tom-history-pipeline/callback.html`
