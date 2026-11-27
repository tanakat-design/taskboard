# タスクボード / TaskBoard

画面の端に常駐する細いバーで「いま何をやるか」を1件ずつ見せる、Windows用の小さなタスク管理アプリです。
1日の終わりには、**そのままコピーして送れる日報テキスト**が自動で出来上がります。

![ミニバー](docs/mini-bar.png)

バーをクリックすると、画面の約1/8サイズの本体ウィンドウが開きます。

![本体ウィンドウ](docs/main-window.png)

---

## 特徴

- **常に最前面のミニバー** … タスクを1件ずつ表示。丸ボタンでその場で完了、`‹ ›`（またはホイール）で送り、ドラッグでどこへでも移動。枠なしのネイティブウィンドウなので、タスクバーのすぐ上に貼り付けておけます
- **日報の自動生成** … 「当日の結果」＋「翌日の予定」の2ブロックをワンクリックでクリップボードへ
- **未来日のタスク予約** … 先の日付で登録したタスクは、その日が来るまで今日の一覧にも日報にも出てきません
- **日付が変わると自動整理** … 前日分の日報を履歴に保存 → 完了タスクをアーカイブへ退避 → 未完了はそのまま翌日へ繰り越し
- **履歴** … 過去の日報を日付ごとに保管。ワンクリックで再コピー
- **ローカル完結** … データは同じフォルダの JSON ファイルだけ。外部との通信は一切ありません

## 日報の形式

```
<11/27>
・企画書のたたき台作成→構成まで完成
・見積もり依頼メール送信→完了
・会場レイアウト図の修正→寸法を確認中
・備品リストの最終確認

<11/28>
・会場レイアウト図の修正
・備品リストの最終確認
・定例ミーティング資料
```

当日ブロックは `・タスク名→進捗`（進捗が空のまま完了したものは自動で `→完了`）。
翌日ブロックは**完了したタスクを除いた残り**と、翌日に予約したタスクが並びます。

## 必要なもの

| | |
|---|---|
| OS | Windows 10 / 11 |
| Python | 3.8 以上（標準ライブラリのみ。`tkinter` を含む通常のインストールでOK） |
| ブラウザ | Microsoft Edge または Google Chrome（本体ウィンドウの表示に使用） |

Python は [python.org](https://www.python.org/downloads/) からインストールしてください。
インストール時に **"Add python.exe to PATH"** にチェックを入れておくと確実です。

## インストール

1. このページの **Code → Download ZIP**（または `git clone`）
2. 好きな場所に展開（例：`C:\Users\<名前>\Desktop\TaskBoard`）
3. **`Install.vbs`** をダブルクリック → セットアップ画面が開きます
   - 「デスクトップにショートカットを作成」
   - 「Windows 起動時に自動起動する」（いつでもオフにできます）
   - 「タスクボードを起動して閉じる」

以降は、デスクトップのショートカットから起動します。
設定を変えたくなったら、いつでも `Install.vbs` を開き直してください。

## 使い方

### ミニバー

| 操作 | 動作 |
|---|---|
| 左の丸ボタン | そのタスクを完了／未完了（完了すると自動で次の未完了タスクへ） |
| 中央のテキストをクリック | 本体ウィンドウを開く（開いていれば前面へ） |
| `‹` `›` / ホイール | 前後のタスクへ |
| `▣` | 本体ウィンドウを開く |
| `✕` | アプリを終了 |
| ドラッグ | ウィンドウを移動（位置は記憶されます） |
| ダブルクリック | 画面右下（タスクバーのすぐ上）へ戻す |
| 右クリック | メニュー（自動送り／ミニバーを隠す／終了 など） |

### 本体ウィンドウ

- **タスク** … 追加（下部の入力欄＋Enter）、完了、進捗メモ、`⋮` から並べ替え・複製・削除・日付変更
- **報告** … 日報テキストを自動生成。`コピー` でクリップボードへ、`履歴へ` で保存。生成前にテキストを直接編集してもOK
- **履歴** … 過去の日報を日付ごとに表示・再コピー

### 日付の扱い

- ヘッダの `‹` `›` で表示日を移動できます。**新しいタスクは「表示中の日付」に登録されます** ＝ 先の日付に送ってから追加すれば予約になります
- 予約されたタスクは一覧の下に「予定」としてまとめて表示され、その日が来ると自動で通常のタスクに繰り上がります
- 日付をクリックすると今日に戻ります

### 自動整理（日付が変わったとき）

1. 前日分の日報を自動生成して **履歴** に保存
2. 完了したタスクを **アーカイブ**（`data.json` 内）へ退避して一覧から削除
3. 未完了のタスクはそのまま残る ＝ 翌日に繰り越し

初回起動時は何も削除しません。また、未来日のタスクは対象外です。

## データ

| ファイル | 内容 |
|---|---|
| `data.json` | タスク・履歴・アーカイブ・設定（アプリと同じフォルダ） |
| `data.backup.json` | 保存のたびに書き出される1世代前のバックアップ |

アンインストールはフォルダごと削除してください（デスクトップとスタートアップのショートカットも削除）。
自動起動のオン／オフは `Install.vbs` のセットアップ画面からいつでも切り替えられます。

## 仕組み

```
TaskBoard.vbs  →  pythonw server.py        （Install.vbs → setup.py はセットアップ画面）
                   ├ ローカルHTTPサーバ  127.0.0.1:51793（埋まっていれば51794〜）
                   │   └ index.html と /api/* を配信、data.json に保存
                   └ tkinter のミニバー（枠なし・常に最前面）

本体ウィンドウ  =  Edge / Chrome を --app で起動して index.html を表示
                  （専用プロファイル .browser／ブックマークや履歴とは独立）
```

- サーバは `127.0.0.1` のみを待ち受けます（外部からは接続できません）
- ミニバーを隠した状態で3分間アクセスが無いと自動終了するので、プロセスが残りません
- 起動時に「同じポートで応答しているのが本当にこのアプリか」を確認し、他のアプリとポートを奪い合いません

## トラブルシューティング

**「Python 3 が見つかりません」と出る**
Python をインストールし、インストーラの "Add python.exe to PATH" にチェックを入れてやり直してください。
Microsoft Store 版の Python でも動きますが、通常のインストーラ版を推奨します。

**本体ウィンドウに「Error response / 404」などが出る**
別のアプリが同じポートを使っている可能性があります。ショートカットから起動し直すと、空いているポートを選び直します。

**ミニバーが消えた**
`✕` で終了したか、右クリックメニューで隠した状態です。デスクトップのショートカットをもう一度実行してください。

**文字やアイコンが小さい／大きい**
画面のDPI倍率に合わせて自動調整しています（高DPI環境で検証済み）。サイズは `server.py` の `MiniBar.W` / `MiniBar.HGT` で変更できます。

## 開発メモ

Windows ならではの落とし穴をいくつか踏んでいるので、改造する方のために残しておきます。

- **`.vbs` は ASCII のみ**。Windows Script Host は `.vbs` を ANSI として読むため、UTF-8 の日本語を書くとコンパイルエラーになります（Shift_JIS 誤読で `\` を含む文字が文字列を壊す）。日本語 UI は Python 側（`setup.py` / `server.py`）に置いています
- **Edge / Chrome の `--app` ウィンドウからは細いバーを作れない**。`WS_CAPTION` を外しても独自のタイトルバーを描くため、ミニバーは tkinter のネイティブウィンドウ（`overrideredirect`）にしています
- **Tk のフォントはピクセル指定（負値）で**。ポイント指定だと高DPI環境で2倍の大きさになります。座標も `GetDpiForSystem()/96` を掛けています
- **Windows 11 に "Segoe UI Symbol" は無い**。アイコン文字が空白で描画されるため、ミニバーのアイコンは Canvas に線と矩形で描いています
- **ポートは占有を前提にしない**。`allow_reuse_address` が有効だと、後から同じポートに bind した別プロセスに横取りされます。応答が自分のものかを `/api/ping` の識別印で確認しています

## ライセンス

[MIT License](LICENSE)

---

## English

**TaskBoard** is a small Windows task manager that keeps a slim always-on-top bar at the edge of your screen,
showing one task at a time. Click the bar to open a compact window, and generate a ready-to-paste daily
progress report with one click.

- Always-on-top mini bar (frameless tkinter window): toggle done, cycle tasks, drag anywhere
- Daily report with two blocks — today's results and tomorrow's plan (completed tasks are dropped)
- Schedule tasks for future dates; they stay hidden until that day arrives
- Automatic daily rollover: archive the report, clear finished tasks, carry the rest over
- Fully local — a single JSON file next to the app, no network access

**Requirements:** Windows 10/11, Python 3.8+ (standard library only, including tkinter), Edge or Chrome.
**Install:** download the ZIP, extract it, and run `Install.vbs`.
