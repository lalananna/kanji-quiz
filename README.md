# 漢字クイズ 自動投稿システム

毎日 **10時に動画を自動で作成** → **19時に YouTube ショート・Instagram リール（・TikTok）へ自動公開** します。
費用は 0 円（GitHub 無料枠 ＋ Buffer 無料プラン）。

```
問題ストック(quizzes.json) → 動画作成(GitHub Actions) → 動画置き場(GitHub Pages)
    → Buffer に予約 → 19:00 に YouTube / Instagram / TikTok へ公開
```

公開前に確認したいときは、Buffer のアプリで予約を見て、気になる動画を削除すれば止められます。

---

## 初回設定（約30分・プログラミング不要）

### A. Buffer（投稿の予約サービス）… 約10分

1. https://buffer.com で無料登録する
2. 「チャンネルを接続」から次の2つ（必要なら TikTok も）をつなぐ
   - **YouTube**：先に YouTube チャンネルを作っておく
   - **Instagram**：先にプロアカウントに切り替えておく
     （Instagram アプリ → 設定 → アカウントの種類とツール → プロアカウントに切り替える → クリエイター）
3. https://publish.buffer.com/settings/api を開いて **API キーを作成** し、コピーしておく
   ※ API キーはパスワードと同じです。人に見せたり、チャットに貼ったりしないでください

### B. GitHub（動画を作るサーバー）… 約15分

1. https://github.com で無料登録する
2. 右上の「＋」→「New repository」
   - Repository name：`kanji-quiz`（好きな名前で OK）
   - **Public** を選ぶ（動画を Buffer に渡すために必要）
   - 「Create repository」を押す
3. 「uploading an existing file」を押し、ZIP を解凍した **中身を全部** ドラッグ＆ドロップ →「Commit changes」
4. **自動実行の設定ファイルを作る**（Mac ではこのファイルが見えないことがあるので手で作ります）
   - 「Add file」→「Create new file」
   - ファイル名の欄に `.github/workflows/daily.yml` と入力する
   - ZIP 内の `daily.yml（コピー用）.txt` の中身を全部コピーして貼り付け →「Commit changes」
5. 「Settings」→ 左の「Pages」
   - Source：**Deploy from a branch**
   - Branch：**main**、フォルダ：**/docs** →「Save」
6. 「Settings」→「Secrets and variables」→「Actions」→「New repository secret」
   - Name：`BUFFER_API_KEY`
   - Secret：A-3 でコピーした API キー →「Add secret」
7. （任意）同じ画面の「Variables」タブ →「New repository variable」
   - `POST_TIME` = `19:00`（公開時刻。例：`12:00`、`20:30`）
   - `POST_MODE` = `draft` にすると、毎回下書き保存になり、自分で承認したものだけ公開されます

### C. テスト実行 … 約5分

1. 「Actions」タブ →（緑のボタンが出たら有効化）→ 左の「毎日の漢字クイズ投稿」
2. 「Run workflow」→ mode は **draft** のまま →「Run workflow」
3. 5分ほどで ✅ が付けば成功。Buffer の「下書き（Drafts）」に動画が入っています
4. 確認したら、その下書きは削除して OK（同じ問題は翌日から本番で投稿されます）

これで設定は終わりです。翌日から毎日自動で動きます。

---

## ふだんの使い方

| やりたいこと | 方法 |
|---|---|
| 公開前にチェック | Buffer アプリで予約を見る。ダメなら削除 |
| 1日だけ止める | Buffer で予約を削除 |
| 全部止める | GitHub の Actions →「毎日の漢字クイズ投稿」→ 右上「…」→ Disable workflow |
| 公開時刻を変える | Variables の `POST_TIME` を変える |
| 作った動画を手元に保存 | Actions の実行結果ページ下の「Artifacts」からダウンロード |
| 問題を追加 | **不要**。毎週日曜の深夜に Claude が自動で補充します（手順は `REFILL.md`） |

残りが少なくなると Actions の画面に警告が出ますが、毎週の自動補充で常に2〜3週間分を保つようになっています。

## ファイルの説明

- `quizzes.json` … 問題ストック（1本＝3問）
- `posted.json` … 投稿済みの記録（自動更新）
- `make_video.py` … 動画を作るプログラム
- `run_daily.py` … 毎日の処理（作成・予約・記録）
- `zatsugaku.json` … 雑学クイズの問題ストック
- `config.json` … シリーズごとの公開時刻・タイトル・ハッシュタグ
- `tools/validate.py` … 問題のチェック（重複・形式・読み・はみ出し）
- `REFILL.md` … 毎週の自動補充の手順
- `docs/videos/` … 作った動画の置き場（GitHub Pages で公開）

## 注意

- 音声は Open JTalk（HTS 音声）です。動画内にクレジットを表示しています
- 無料の Buffer では、1チャンネルにつき予約は10件までです（1日1本なら問題ありません）
- リポジトリは公開設定なので、問題と動画は誰でも見られます（API キーは Secrets に入れるので見えません）
