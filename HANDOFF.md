# HANDOFF.md — GⅠ予想新聞アプリ 引き継ぎ正本

新しいチャット（Gemini / Claude どちらでも可）へ引っ越すときは、最初にこのファイルの内容を貼る（または添付する）だけで前提が揃います。

## 1. プロジェクトの目的と方針
- 読者：競馬好きの友人（スマホ縦画面・LINE経由でのURL共有が最優先）
- ゴール：読みやすく楽しい「競馬新聞＋動く展開シミュ＋馬券診断アプリ」を低負荷で継続公開する
- 旧v2.2の10レース凍結検証ルールは廃止済み。以下の一本化ルールで運用する。

## 2. 確定仕様（v3.2）
- 確率ブレンド：市場勝率 q = (1/単勝)/Σ(1/単勝) と展開モデル勝率 m = wA*sA + wB*sB を幾何平均 `k=0.3`、キャップ `[0.5, 1.5]` で調整し正規化。
- 連系確率：Benter (1994) 型べき乗補正（2着 λ=0.81、3着 γ=0.65）。Python（`scripts/build.py`）で 3状態（`A` 100:0 / `std` wA:wB / `B` 0:100）＋市場 `q` を事前計算してJSON埋め込み（JS側でBenter計算しない）。
- 仮オッズ廃止：未取得の馬連・ワイド・3連複は理論オッズで補完せず、「買い目安オッズ（1 ÷ AI確率）」と「AI見立て差（市場比）」を表示。ユーザーが手元実オッズを入力したらEV判定。
- 公式検証対象：**AI標準モード（5,000円・厳選5点）** のみ。`A`/`B`モードは読者のシミュレーション用。
- 事後振り返り3項目（`data/YYYY/slug/result.json` に記録）：
  1. AI標準5点の確定収支・回収率
  2. 事前宣言した通過タイム基準（`paceRule`）での機械的展開判定
  3. 裏指標1つ：`winnerRatio`（勝ち馬のAI確率 ÷ 市場確率）
- HTMLテンプレート：`template/race_v3_2.html` は固定。毎週の変更は `data/YYYY/slug/input.json` と `result.json` のみ。

## 3. ディレクトリ規約
- `data/YYYY/YYYY-MM-DD_<slug>/input.json`：レース前の入力（DR＋確定オッズ）
- `data/YYYY/YYYY-MM-DD_<slug>/report.md`：DRの文章レポート・出典URL保存（任意）
- `data/YYYY/YYYY-MM-DD_<slug>/result.json`：レース後の確定結果
- `races/YYYY/YYYY-MM-DD_<slug>.html`：`scripts/build.py` が自動生成する公開用HTML
- `index.html`：`scripts/build.py` が自動生成するポータル＆アーカイブ一覧

## 4. 現在の状態（更新日：2026-12-21）
- 最新テンプレ：`template/race_v3_2.html`
- 収録済みサンプル：`data/2026/2026-12-20_asahi-hai-fs/`（旧v2.2実戦期のため `officialCounted: false`）
- 本番用DRプロンプト：`docs/prompt_v3_dr.md`
- 参考アーカイブ（`result.json` のみ・予想HTMLなし）：ジャパンカップ／チャンピオンズC／阪神JF。`build.py` は `result.json` だけのフォルダも一覧に載せる（2026-12-21修正。以前は手編集した `index.html` が次回ビルドで消える状態だった）
- 次の作業：2026-12-27 有馬記念（`data/2026/2026-12-27_arima-kinen/`）。土曜に DR → `input.json` 作成 → ビルド
- 運用注意：Publicリポジトリ（GitHub Pages無料利用）のため、個人情報・認証情報・非公開スプレッドシートURLはコミットしない。

## 5. 新規チャットでの依頼テンプレート（そのまま貼る）
- **土曜（新作ビルド）：** 「`HANDOFF.md` を前提に、添付のDR結果と確定オッズを `data/YYYY/YYYY-MM-DD_slug/input.json` 形式へ整形・検証し、不足があれば確認してください。」
- **日曜（結果記帳）：** 「`YYYY-MM-DD_slug` の確定結果・確定ラップ・払戻を調べて `result.json` を作成してください（`officialCounted: true`）。」
