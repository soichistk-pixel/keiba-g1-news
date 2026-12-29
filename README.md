# 競馬予想新聞＆馬券診断（keiba-g1-news）

スマホ閲覧・LINE共有向けに設計した競馬予想新聞アーカイブです。  
**GitHub Pages** で公開し、友人には `https://<ユーザー名>.github.io/<リポジトリ名>/` のURLを1本送るだけで全レース・最新レースが動きます。

## フォルダ構成

```text
keiba-g1-news/
├── index.html                  # 自動生成：最新レース案内＋過去レースのアーカイブ＋成績表
├── HANDOFF.md                  # 別チャット（Gemini/Claude）へ引っ越す時の引き継ぎ正本
├── docs/prompts/               # レース別 Deep Research プロンプト（丸ごとコピーで使う）
├── template/race_v3_2.html     # 固定HTMLテンプレート（普段は編集しない）
├── scripts/build.py            # Python標準ライブラリのみで動くビルドスクリプト
├── data/race_info.json         # 表紙に載せるレース紹介（コース・条件・ひとこと）
├── data/YYYY/YYYY-MM-DD_slug/  # 1レース1フォルダ（input.json / report.md / result.json）
└── races/YYYY/                 # 自動生成される公開用HTML（直接編集しない）
```

## 初回セットアップ（1回だけ）

1. GitHubで **Publicリポジトリ** を作成（GitHub FreeでGitHub Pagesを使うためPublicが必要です）。
2. このフォルダの中身をリポジトリにアップロード／push。
3. GitHubの **Settings → Pages → Build and deployment** で、Source を `Deploy from a branch`、Branch を `main` / `/ (root)` にして **Save**。
4. 数分後に表示される `https://<ユーザー名>.github.io/<リポジトリ名>/` を開けば完了です。

## 毎週末のルーティン（3ステップ）

### 予想公開（土曜レースは金曜、日曜レースは土曜）
1. `docs/prompts/` のレース別ファイルを丸ごとコピーして Deep Research を実行（オッズは貼らない）。
2. 前日発売の単勝・複勝オッズ画面（JRA または Yahoo!スポーツ競馬）をコピー。
3. AIチャット（Claude）に、DRの結果とオッズのコピペを貼って「公開まで進めて」と頼む。→ `input.json` 作成・ビルド・GitHub反映までAI側で行う。

### レース後（結果・振り返り）
AIチャットに「［レース名］の結果を入れて」と頼む。→ 確定結果・ラップ・払戻を調べて `result.json`（`officialCounted: true`）を作り、GitHubに反映。トップのアーカイブ＆回収率・勝馬AI/市場比が自動更新されます。

## GitHub Actions 自動ビルド（任意）
`.github/workflows/build.yml` を同梱しています。GitHub Web画面から `input.json` や `result.json` を直接アップロード／編集してコミットしても、GitHub側が自動で `build.py` を走らせてHTMLと `index.html` を更新します（Macを開けない外出先からも更新可能）。

## 注意事項
Publicリポジトリのため、**本名・メールアドレス・非公開スプレッドシートURL・APIキーなどの個人情報は一切保存しない**でください。
