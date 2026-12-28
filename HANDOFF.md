# HANDOFF.md — GⅠ予想新聞アプリ 引き継ぎ正本

新しいチャット（Gemini / Claude どちらでも可）へ引っ越すときは、最初にこのファイルの内容を貼る（または添付する）だけで前提が揃います。

## 1. プロジェクトの目的と方針
- 読者：競馬好きの友人（スマホ縦画面・LINE経由でのURL共有が最優先）
- ゴール：読みやすく楽しい「競馬新聞＋動く展開シミュ＋馬券診断アプリ」を低負荷で継続公開する
- 旧v2.2の10レース凍結検証ルールは廃止済み。以下の一本化ルールで運用する。
- 対象レース：GⅠ限定は解除（2026-12-27決定）。年明けは金杯を予定。

## 2. 確定仕様（v3.3。テンプレのファイル名は race_v3_2.html のまま）
- 確率ブレンド：市場勝率 q = (1/単勝)/Σ(1/単勝) と展開モデル勝率 m = wA*sA + wB*sB を幾何平均 `k=0.3`、キャップ `[0.5, 1.5]` で調整し正規化。
- 連系確率：Benter (1994) 型べき乗補正（2着 λ=0.81、3着 γ=0.65）。Python（`scripts/build.py`）で 3状態（`A` 100:0 / `std` wA:wB / `B` 0:100）＋市場 `q` を事前計算してJSON埋め込み（JS側でBenter計算しない）。
- 仮オッズ廃止：未取得の馬連・ワイド・3連複は理論オッズで補完せず、「買い目安オッズ（1 ÷ AI確率）」と「AI見立て差（市場比）」を表示。ユーザーが手元実オッズを入力したらEV判定。
- 公式検証対象：**AI標準モード（5,000円・厳選5点）** のみ。`A`/`B`モードは読者のシミュレーション用。
- **AI標準5点の選び方（2026-12-21決定）**：`build.py` の固定ルール（`auto_portfolio`：単勝2点1,500円・1,200円／ワイド2点1,000円・800円／3連複1点500円）で自動選定する。AIチャットは買い目・金額を手で決めず、`input.json` に `portfolios` を書かない。AIが書くのは見出し・解説文（`modes` の文章、各買い目の `note`）のみ。朝日杯FS（LLM手書き5点）の方式は踏襲しない。このルールはEV基準ではなく「AI確率÷市場確率」の上位から毎週必ず5点を買う設計で、ユーザーが検討のうえ意図して採用している（EV基準化・見送りルールへの変更提案は不要）。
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

## 4. 現在の状態（更新日：2026-12-27）
- 最新テンプレ：`template/race_v3_2.html`
- 収録済みサンプル：`data/2026/2026-12-20_asahi-hai-fs/`（旧v2.2実戦期のため `officialCounted: false`）
- 本番用DRプロンプト：`docs/prompts/` のレース別ファイル（1ファイル丸ごとコピーで完結。v3.3からDRはオッズを扱わない。説明は `docs/prompt_v3_dr.md`）
- 参考アーカイブ（`result.json` のみ・予想HTMLなし）：ジャパンカップ／チャンピオンズC／阪神JF。`build.py` は `result.json` だけのフォルダも一覧に載せる（2026-12-21修正。以前は手編集した `index.html` が次回ビルドで消える状態だった）
- 12/26 ホープフルS・中山大障害、12/27 有馬記念は予想公開・結果記録とも完了（v3.3公式3戦）。次は 12/29（火）15:40 東京大賞典（大井ダ2000m・地方競馬）。DRプロンプトは `docs/prompts/2026-12-29_tokyo-daishoten.md`。暫定版は12/28 19:40（日本時間）のオッズで作成。当日朝のオッズで `input.json` を上書きし、`provisional` を消して完全版にする。
- 公開まわりのメモ：
  - 土曜の2レースはリヤドの土曜朝に発走するため、公開は金曜中に済ませる。
  - トップページは「発走前」のレースを全部カードで並べる（3レース同時に公開中でも可）。
- 芝2500mなど最初のハロンが100mの距離では、JRAのラップから1000m通過がそのまま出ない（900mと1100mの通過になる）。有馬記念は2点の按分で「約58.9秒」と記録した。
- テンプレの任意項目（2026-12-21追加・省略時は従来表示）：`meta.oddsLabel`（オッズの見出し。既定「前日」）、`meta.sameDayLabel` / `meta.sameDayShort`（騎手の当日成績欄。既定「前日(土)」「土曜」→土曜レースは「前週」）、`meta.zones`（コース上の強調区間を複数指定。障害の位置表示用。無ければ従来の `hillZone`）
- 地方競馬のレース用の任意項目（2026-12-27追加・省略時は従来のJRA表示）：`meta.oddsSite`（「手元の○○画面」の○○。例「地方競馬」）、`meta.takeoutLabel`（控除率の文言。例「地方競馬の控除率」）。`meta.surface` が「ダ」で始まると展開アニメのコースが砂色になる。東京大賞典の騎手成績欄は `sameDayLabel` / `sameDayShort` を「今開催」にする。
- 南関東4競馬場公式（nankankeiba.com）のオッズは、日本国外からはVPNがないと見られないことがある（2026-12-28）。
- 運用注意：Publicリポジトリ（GitHub Pages無料利用）のため、個人情報・認証情報・非公開スプレッドシートURLはコミットしない。

## 4.5 現在の役割分担（2026-12-26決定）
- **Gemini**：Deep Research（`docs/prompts/<レース>.md`）だけ。
- **Claude**：DRの判断JSON＋オッズのスクショ → input.json作成・検証・Commit。レース後の結果スクショ → result.json・Commit。Claudeの使用量を抑えるため、渡すのはDRの判断JSON（レポート本文は不要）とスクショだけ。
- **日曜レースは2段階公開（2026-12-26決定）**：①DR完了時点のオッズで暫定版を公開（`meta.provisional` に理由文を書くと「暫定版」と表示）→ ②リヤド20時すぎのオッズで `input.json` を上書きし、`provisional` を消して完全版にする。URLは同じ。成績の記録には完全版の買い目を使う。
- GⅠのオッズの動き（JRA公式の発売時間）：前日発売は土曜17:30（リヤド11:30）でいったん締切＝「前日最終オッズ」。土曜19:30（リヤド13:30）に日曜分の発売が再開し、そこからまた動く。
- 下の「Geminiだけで回す場合」は予備ルートとして残す。

## 5. Geminiだけで回す場合（予備ルート）
1. `docs/prompts/<レース>.md` を丸ごとコピーして Deep Research を実行（オッズ不要）。
2. 単勝・複勝オッズのスクリーンショットを撮る（取得時刻が写るように）。土曜レースはリヤド金曜20時以降が目安。
3. 新しいGeminiチャットに `docs/prompts/gemini_assemble.md` を貼り、DR結果とスクショを付けて送信 → input.json が出る。
4. GitHubのWeb画面で Add file → Create new file、名前欄に `data/2026/<slug>/input.json` と入力して貼り付け、Commit。
5. GitHub Actions が自動でビルド（1〜2分、Actionsタブが緑ならOK）。ページは `https://soichistk-pixel.github.io/keiba-g1-news/races/2026/<slug>.html`。
- `modes`（見出し部品）は `build.py` が自動生成する。Geminiは `modesText`（title/lead）だけ書く。数字を書かせないため。
6. レース後：新しいGeminiチャットに `docs/prompts/gemini_result.md` を貼り、JRAの「レース結果」「払戻金」のスクショを付けて送信 → result.json を `data/2026/<slug>/result.json` として同じ手順でCommit。
- 精算は自動（2026-12-25追加）：result.json に `finishOrder`（1〜3着の馬番）と `payouts`（100円あたり払戻：win／wide／trio）があれば、`build.py` が input.json の AI標準5点（固定ルール）から投資・払戻・本命の着順・勝ち馬のAI/市場比を計算してトップの成績に反映する。result.json に手書きした値があればそちらが優先。

## 6. 新規チャットでの依頼テンプレート（そのまま貼る）
- **予想の公開：** 「`HANDOFF.md` を前提に、［レース名］のDR結果（レポート＋判断JSON）と前日オッズ（単勝・複勝のコピペ）を貼ります。オッズをはめ込んで `input.json` を作成・検証し、AI標準5点は固定ルールで自動選定、見出し・解説文だけ書いて、ビルドしてGitHubに反映してください。」
- **結果記帳（レース当日の夜）：** 「`YYYY-MM-DD_slug` の確定結果・確定ラップ・払戻を調べて `result.json` を作成してください（`officialCounted: true`）。」
