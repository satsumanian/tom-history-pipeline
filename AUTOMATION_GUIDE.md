# 3チャンネル米国YouTube Shorts全自動運用ガイド（自動コメント・指紋分離・TikTok再審査対応）

## 1. 3チャンネル構成一覧（YouTubeクロスチャンネルAI検知回避の指紋分離済み）

| チャンネルID | ブランド名 | ジャンル | 声質 / 話速 | 米国投稿時間（ET） | GitHub Secret名（Refresh Token） |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `geo_mystery` | **Hidden Borders**（既存Ch.1） | 地理・国境・地政学ミステリー | `Orus` (男性) / 1.14x | 平日 17:15 / 週末 15:15 | `GOOGLE_REFRESH_TOKEN` |
| `money_loopholes` | **Vault & Loophole**（新規Ch.2） | 企業崩壊・マネーの罠＆合法ループホール | `Charon` (男性低音) / 1.12x | 平日 12:15 / 週末 11:30 (+揺らぎ) | `GOOGLE_REFRESH_TOKEN_MONEY_LOOPHOLES` |
| `extreme_science` | **Edge of Failure**（新規Ch.3） | 極限サバイバル・科学＆巨大設計ミス事故 | `Kore` (女性クリア) / 1.13x | 平日 19:35 / 週末 18:10 (+揺らぎ) | `GOOGLE_REFRESH_TOKEN_EXTREME_SCIENCE` |

---

## 2. 新規2チャンネルのYouTube連携手順（既存の `client_secret.json` をそのまま共用可能）

Google Cloud プロジェクトを作り直す必要はありません。YouTubeで新規チャンネル（またはブランドアカウント）を2つ作成したら、手元のPCで以下を実行してブラウザ承認するだけです。

```powershell
# Ch.1（既存）に「自動コメント投稿権限 (youtube.force-ssl)」を追加したい場合は1回だけ再認証
.\.venv\Scripts\python.exe auth_setup.py --channel geo_mystery

# Ch.2 (Vault & Loophole) の初回認証 -> .env に GOOGLE_REFRESH_TOKEN_MONEY_LOOPHOLES を保存
.\.venv\Scripts\python.exe auth_setup.py --channel money_loopholes

# Ch.3 (Edge of Failure) の初回認証 -> .env に GOOGLE_REFRESH_TOKEN_EXTREME_SCIENCE を保存
.\.venv\Scripts\python.exe auth_setup.py --channel extreme_science
```

コンソールに表示されたトークンを GitHub リポジトリの **Settings → Secrets and variables → Actions → Secrets** に登録すると、翌日の定時実行（毎日 17:15 JST）から自動的に稼働開始します（※未登録のチャンネルは定時実行時に安全スキップされます）。

---

## 3. 新規2チャンネルのYouTubeアイコン＆バナー一括書き出し

Remotion に新規2チャンネル専用の公式サイズ（アイコン `1024x1024` / バナー `2560x1440`）を組み込み済みです。

```powershell
Set-Location c:\projects\tom-history-pipeline\video
npx remotion still src/index.ts VaultLoopholeIcon ../output/branding/ch2_icon.png
npx remotion still src/index.ts VaultLoopholeBanner ../output/branding/ch2_banner.png
npx remotion still src/index.ts EdgeFailureIcon ../output/branding/ch3_icon.png
npx remotion still src/index.ts EdgeFailureBanner ../output/branding/ch3_banner.png
```

---

## 4. よく使う実行・テストコマンド

```powershell
# 特定チャンネルのドライラン（アップロードせず予約時刻・自動コメント・Museカードを確認）
.\.venv\Scripts\python.exe publish_episode.py --channel money_loopholes --dry-run

# 特定チャンネルの1本テスト生成（YouTube優先モード・アップロードなし）
.\.venv\Scripts\python.exe run_pipeline.py --channel money_loopholes --target youtube --no-publish

# 全3チャンネルの本番一括実行
.\.venv\Scripts\python.exe run_pipeline.py --channel all --target youtube --advance

# 特定チャンネルのRemotion Studioプレビュー
.\.venv\Scripts\python.exe render_video.py --channel extreme_science --studio

# トピック在庫の手動補充テスト
.\.venv\Scripts\python.exe topic_replenisher.py --channel money_loopholes --count 3 --force
```

---

## 5. 将来 TikTok（3アカウント）を再開する場合
独自ドメイン取得＋GitHub Pages カスタムドメイン設定による TikTok 公式API審査突破ガイドは [TIKTOK_REVIEW_GUIDE.md](TIKTOK_REVIEW_GUIDE.md) を参照してください。
