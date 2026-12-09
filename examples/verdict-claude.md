## 総括

両パッケージとも票は「修正して可」です。公開を止める必須修正は memory-patterns の1件だけで、design-directions は現状のまま公開しても問題ありません。

実際に確かめたこと（2026-12-09、読み取りのみ。実行は作業用コピーで行い、後で削除済み）:
- **design-directions**: `check_difference.py` を examples で実行し、pass・exit 0 でした。`build_comparison.py` で比較ページを作り直すと、同梱の `comparison.html` と sha256 が完全に一致しました（ca656aa0…）。
- **memory-patterns**: `eval.py` を作業用コピーで実行し、**EVAL ALL PASS (12/12)**、`config_hash=5df95744825e` で報告と一致しました。
- **個人情報の文字列検索**: 個人名、ローカルパス、アカウント名などを両方のフォルダで検索しました。見つかったのは両 LICENSE の `daybreak0117` だけで、これは意図どおりです。
- **git**: どちらのフォルダにも `.git` はまだありません。新しいリポジトリとして作るので、過去の履歴から漏れる心配はありません。

## Q1 design-directions — 票: 可（公開後でよい指摘のみ）

公開前に必須の指摘はありません。frontmatter の name と description はそろっています。README の配置手順（`~/.claude/skills/` へコピー）と実際のファイル構成も一致しています。例題は架空のアプリ「Fern & Field」で、カードの四つの key・palette・tone が揃っており、サンプルとして妥当です。原本にあった採用経歴やローカルパスの記述は、汎用の「Reference layer」という表現に置き換わっていました。

公開後でよい指摘:
- **`tools/build_comparison.py:138`**: `len(out)` は文字数なのに「bytes」と表示されます。実際のファイルは 8637 バイトですが表示は 8609 で、README の 137 行目も同じ値を写しています。表記を「chars」にするか、`len(out.encode())` に直すと解消します。
- **`tools/check_difference.py:56`**: `reference_shared` が整数でないと `int()` が例外を出し、README が約束する exit 2 になりません。カードが dict でない場合も同様です。`build_comparison.py:83` も、JSON の不正やリストでない入力で例外の表示のまま止まります。
- **`SKILL.md:31-47`**: 英語の文書なのに、五つのトーン軸名（エネルギー／完成度…）と翻訳表の見出し（高級・精緻…）が日本語のままです。例題の cards.json は英語の軸名（energy, polish…）なので、表記が食い違います。英語を併記するとよいです。

## Q2 memory-patterns — 票: 修正して可

**公開前に必須（1件）: `eval_cases.json` に作者の実際の事実の言い回しが残っています**

原本（作者の私蔵版の eval_cases.json）と並べると、6本の訂正チェーンはすべて原本と1対1で対応する置き換えです。固有名詞と日付は消えていますが、テストデータの一部に実在の事実の言い換えが残っていました（詳細は伏せます）。文面自体が実在の経緯をなぞっているため、無関係な架空の話題への置換が必要と判断しました。

どの文も単独で作者を特定できるものではありません。それでも、公開名義と並ぶ以上、作者の状況を推測する材料になります。公開すると取り消せないので、公開前に直すべきと判断しました。直し方は、該当チェーンの文を実在の経緯と無関係な話題に書き換えることです。ただし `same_fact_cos=0.61` は余裕が小さいため、書き換えたら `eval.py` で 12/12 をもう一度確認してください。

公開後でよい指摘:
- **README の数値の出所**: 「correction pairs score 0.62–0.83, different-fact pairs 0.43–0.60」と「0.3 loses some correction chains…」は、原本の日本語の実データで測った値と思われます。同梱の架空データ（英語）では再現できないので、「作者の手元データで測定、同梱データでは未再現」と明記するのが正確です。
- **依存の明記**: README に numpy、Ollama、bge-m3 は書かれていて、漏れはありません。`requirements.txt`（numpy）があればなお親切です。
- **`config.json`**: `negative_list` はコードでも README でも使われていません。消すか「reserved」と書くとよいです。
- **`mp.py:268-275`**: `rebuild` は先に `store.db` を消してから `events.jsonl` を開きます。log がなければ DB を失ったまま例外で止まります（原本から引き継いだ挙動）。log の存在を先に確認する順にすると安全です。

## Q3 リポジトリ名と description — 票: 可

名前はどちらもそのままでよいと考えます。中身をそのまま表していて、`subagent-model-guard` とも命名の流儀が揃っています。説明文の案です。
- **design-directions**: "Claude Code skill: fix the facts, translate vague design words into variables, compare three genuinely different directions offline, then freeze the chosen one."
- **memory-patterns**: "Verbatim memory store for AI agents: hybrid search (bge-m3 via Ollama + BM25 + date tiebreak) with explicit supersede, append-only log."

ご判断いただきたいことが一つあります。eval 素材の書き換えは、作業側（Codex への委任）に回してから公開する流れでよいでしょうか。
