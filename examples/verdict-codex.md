**Q1：design-directions — 票：修正して可**

秘情報・個人文脈の残存は見つかりませんでした。frontmatter は正常に解析でき、配置先も[Claude Code公式仕様](https://code.claude.com/docs/en/skills)と一致します（2026-12-09確認）。差分チェックは pass、比較ページはメモリ内で再生成し、同梱HTMLと完全一致しました。

**公開前に必須**

- **インストール後のツール参照を修正。** [SKILL.md:94](design-directions/SKILL.md:94)・114行の `python3 tools/...` は、作業プロジェクトを基準に解決されます。同梱ツールには `"${CLAUDE_SKILL_DIR}/tools/..."` など、配置場所を明示してください。
- **サンプルを手順・実物に一致させる。** [cards.json:1](design-directions/examples/cards.json:1)では、固定すべき5尺度の調性が方向ごとに異なります。また、Aが主視覚として宣言する葉の線画は [page-a.html:14](design-directions/examples/pages/page-a.html:14)にありません。[README.md:121](design-directions/README.md:121)で「complete … worked example」と紹介するなら、調性とカード・描画を整合させる必要があります。

**公開後でよい**

- [check_difference.py:38](design-directions/tools/check_difference.py:38)の入力型検証。不正なカードや `reference_shared` で、案内付き exit 2 ではなく例外になるケースを確認しました。

**Q2：memory-patterns — 票：修正して可**

公開候補のコード・評価素材から、実在個人を識別する情報や個人用の絶対パスは見つかりませんでした。numpy・Ollama・bge-m3 はすべてREADMEに明記されています。

評価は「6チェーン＋OFF比較2件＋controls 2件＋unrelated比較2件＝12判定」で、報告書の12/12と整合します。実ファイルの `config_hash=5df95744825e` も一致しました。ただし、以下の訂正・ログ障害はその12判定に含まれません。

**公開前に必須**

- **同一本文への訂正で、現行記録が検索から消える。** [mp.py:191](memory-patterns/mp.py:191)の重複処理が既存IDを返し、[mp.py:312](memory-patterns/mp.py:312)以降で、そのID自身を `superseded_by` に設定します。同一本文で `supersede --apply` を行うと、有効な検索結果が0件になることを再現しました。自己参照を拒否し、既存・無効化済み記録への重複も扱えるようにしてください。
- **正本ログへの記録失敗後も、DBだけに操作が確定する。** [mp.py:205](memory-patterns/mp.py:205)ではDBをcommitしてからイベントを追記します。追記失敗を注入すると、正本に存在しない記録がDBに残りました。訂正・pruneにも同じ順序があります。[README.md:8](memory-patterns/README.md:8)の「ログが正本・再構築可能」という約束を守れるよう、書込み順序と復旧処理を修正してください。

**公開後でよい**

- `config_hash` は環境変数による上書きを反映しないため、評価出力に実際のモデル・設定も記録する。
- [mp.py:185](memory-patterns/mp.py:185)では、除外された本文も先頭120文字が `filter.log` に保存される旨をREADMEに明記する。

不具合の再現はメモリ内SQLiteと埋め込みスタブで行いました。書込みを伴う実Ollamaでの12/12評価は、今回再実行していません。

**Q3：名前 — 票：可**

両方とも現在の名前で問題ありません。GitHub description案：

| リポジトリ | Description |
|---|---|
| design-directions | A Claude Code skill for comparing three design directions and refining the chosen one without drift. |
| memory-patterns | A small Python kit for verbatim agent memory, hybrid retrieval, and explicit fact supersession with Ollama. |

レビュー対象は現時点の全17ファイルです。変更・公開は行っていません。両ディレクトリともGit未初期化のため、公開コミットの作者名・メールと公開対象履歴は、作成後の確認事項です。
