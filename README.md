# GⅠ予想新聞＆馬券診断（keiba-g1-news）

スマホ閲覧・LINE共有向けに設計したGⅠ予想新聞アーカイブです。  
**GitHub Pages** で公開し、友人には `https://<ユーザー名>.github.io/<リポジトリ名>/` のURLを1本送るだけで全レース・最新レースが動きます。

## フォルダ構成

```text
keiba-g1-news/
├── index.html                  # 自動生成：最新レース案内＋過去GⅠアーカイブ＋成績表
├── HANDOFF.md                  # 別チャット（Gemini/Claude）へ引っ越す時の引き継ぎ正本
├── docs/prompt_v3_dr.md        # 本番用 Deep Research プロンプト v3.0
├── template/race_v3_2.html     # 固定HTMLテンプレート（普段は編集しない）
├── scripts/build.py            # Python標準ライブラリのみで動くビルドスクリプト
├── data/YYYY/YYYY-MM-DD_slug/  # 1レース1フォルダ（input.json / report.md / result.json）
└── races/YYYY/                 # 自動生成される公開用HTML（直接編集しない）
```

## 初回セットアップ（1回だけ）

1. GitHubで **Publicリポジトリ** を作成（GitHub FreeでGitHub Pagesを使うためPublicが必要です）。
2. このフォルダの中身をリポジトリにアップロード／push。
3. GitHubの **Settings → Pages → Build and deployment** で、Source を `Deploy from a branch`、Branch を `main` / `/ (root)` にして **Save**。
4. 数分後に表示される `https://<ユーザー名>.github.io/<リポジトリ名>/` を開けば完了です。

## 毎週末のルーティン（3ステップ）

### 土曜日（予想公開）
1. `docs/prompt_v3_dr.md` の末尾に確定出馬表＋単複オッズを貼って Deep Research を実行。
2. 返ってきたJSONをAI（Gemini/Claude）で検証し、`data/2026/2026-12-26_hopeful-stakes/input.json` に保存（`YYYY-MM-DD_英語スラッグ` 形式）。
3. Macのターミナルで以下を実行：
   ```bash
   python3 scripts/build.py
   git add .
   git commit -m "Add 2026-12-26 Hopeful Stakes"
   git push
   ```
   → 1〜2分でGitHub Pagesが更新されます。

### 日曜日（結果・振り返り）
1. 同じフォルダに `result.json` を追加（`officialCounted: true`）。
2. 上と同じ3行（`python3 scripts/build.py` → `git add/commit/push`）を実行すると、トップのアーカイブ＆回収率・勝馬AI/市場比が自動更新されます。

## GitHub Actions 自動ビルド（任意）
`.github/workflows/build.yml` を同梱しています。GitHub Web画面から `input.json` や `result.json` を直接アップロード／編集してコミットしても、GitHub側が自動で `build.py` を走らせてHTMLと `index.html` を更新します（Macを開けない外出先からも更新可能）。

## 注意事項
Publicリポジトリのため、**本名・メールアドレス・非公開スプレッドシートURL・APIキーなどの個人情報は一切保存しない**でください。
