# AION2 ポータル

AION2 Global版のAsia向け非公式ポータル。公開情報をAIで整理し、やることと参照先を短く案内します。

公開先：https://aion2-personal-wiki.hashimo326.workers.dev/

## ページ構成

主ナビは5項目（装備・ビルド・種族理解度・交換優先・日課・イベント）です。

- `/`：チャンター育成ガイド（用途別ビルド・装備/アルカナ厳選・種族理解度）の入口と、運営・日課のクイックアクセス、攻略資料を整理。
- `/gear/chanter/`・`/gear/transfer/`：チャンターの部位別必須2枠・妥協候補・アルカナ厳選と、強化・継承の判断表。
- `/builds/`（および `/builds/healing/`・`/builds/pvp/`）：DPS・回復寄り・PvPの3プリセット切替。`/stigma/`・`/skills/`・`/titles/` の個別早見表とも連動。
- `/pet-insight/`：全5種族の種族理解度・ロック優先順と用途別の判断基準（旧 `/pets/` は別アプリ移管に伴い `/pet-insight/` へ302転送）。
- `/exchanges/`：悪夢・シューゴフェスタ・アビスの交換優先順位。
- `/daily/`・`/events/`・`/updates/`・`/duty/`：日課・週課、イベント・受取期限、パッチ要点、任務と指令書の進め方。
- `/progression/`・`/links/`：IL700〜3,000の育成ロードマップと外部攻略・計算機リンク集。

`/sources/`はフッターから開くサイト方針です。参照先と重複する旧記事や移管済みの `/pets/` は `_redirects` で関連ページへ302案内し、Git履歴を維持します。

## デザインと情報選択

ui-ux-pro-maxを読み込み、情報階層・最小限のナビ・読みやすい文字・タッチ領域を見直しました。判断の記録は`docs/design-decisions.md`。

大きなヒーロー、二重ナビ、独自ビルド表を置かず、まず行動リストを表示。増え続ける更新履歴は本文ごと消さずに折りたたみ、日々の掲載更新にも追従します。終了済みイベントも折りたたみます。細かな攻略・スキル回し・素材情報は外部ガイドへ任せ、出典は各ページ下部から確認できます。

## 生成・検証

Python3.9以上。

```bash
python3 -m pip install -r requirements.txt
python3 -m unittest discover -s tests -v
python3 build.py
python3 checks/check_site.py dist
```

開閉にはHTML標準の `details` を使います。日課とイベントページは期限判定にページ専用のJavaScript（`assets/events.js`）を使います。

## Workers向けの配信最適化

- サイト内リンクは `/events/` のような公開URLに統一し、`index.html` からの転送を省きます。生成HTMLはHTTP配信向けです。
- CSSは内容ハッシュ付きのファイル名で出力し、生成する `dist/_headers` で1年間のimmutableキャッシュを指定。CSS変更時はURLも変わります。旧 `assets/style.css` は既存ページとの互換用に残します。
- HTMLは毎回再検証し、イベントや週課の更新が古いキャッシュに固定されないようにします。
- 背景色をhead内に指定し、スクロールバーの領域を確保します。
- Workers Static Assetsで直接配信します。

Astroは将来の静的生成・コンポーネント管理の候補です。現状は少数ページの静的出力で、移行自体による速度改善は保証されないため今回は維持しています。Svelteは操作が複雑になった部分、HonoはAPI等のリクエスト処理が必要になった場合に検討します。

仕様の参照先：[Workers HTML handling](https://developers.cloudflare.com/workers/static-assets/routing/advanced/html-handling/)、[Workers Headers](https://developers.cloudflare.com/workers/static-assets/headers/)、[View Transition](https://developer.mozilla.org/en-US/docs/Web/API/View_Transition_API/Using)。

## 更新する場所

`data/portal.json`：日課・週課・イベント・外部リンク。`data/updates.json`：チャンター各ガイドの最新セクション更新。`content/progression.md`：IL解放と進行のロードマップ。`content/`：見出しと補足。`data/sources.json`：出典のURL・対象版・確認日。

個人装備を更新するときは、NotMeterの表示時刻で `data/portal.json` の `character.history` にCPとILを追記し、同じ時刻の `gear_review` を更新します。装備・アルカナごとに装着品、維持する効果、変更候補を確認し、採用例や代替案はTipsに記録します。採用率の根拠はAsiaの実装着データだけとし、韓国由来の推奨率・調律推奨を混ぜず、集計対象・枠数・用途の確認状況を明記します。共有スキルは `skills_at` で時刻を記録し、主力のLvや特化が変わる場合は装備の判断も見直します。

イベントの `starts_on` と `ends_on` はJSTの日付です。正確な時刻が確認できた場合は、オフセット付きISO 8601の `starts_at` と `ends_at` を指定します。日付だけの場合、当日は「公式で確認」と表示します。各イベントの `coverage` は、Asia向けは `asia`、Asiaを含む全リージョン共通は `global-all` を指定します。Asiaに適用される告知と時刻を出典で照合できたものを掲載します。

## 公開設定

Cloudflare Workers Static Assetsで`dist`を配信。Git連携は`main`、ルートはリポジトリ直下。

- ビルド：`python3 -m pip install -r requirements.txt && python3 build.py`
- デプロイ：`npx wrangler deploy`

`wrangler.json`の公開先を維持しています。`_redirects`はビルド時に`dist`へコピーされます。

Cloudflare公式：https://developers.cloudflare.com/workers/static-assets/redirects/

## 確認範囲

ユニットテストと全生成ページの内部リンクを検証しています。2026年11月19日の更新では、Chromiumで画面幅320〜1,366pxの表示、期限切り替え、週課への移動、ペットの絞り込みと保存を確認しました。公開環境のCore Web Vitalsは未計測です。

ゲーム情報はページごとに確認日を記録しています。公式ガイドには9月30日時点の説明を含み、現行の残り回数・条件はゲーム内を優先します。最適DPSや全ビルドを実測したサイトではありません。
