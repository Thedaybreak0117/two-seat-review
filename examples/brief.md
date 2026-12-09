# 公開前レビュー ブリーフ: design-directions / memory-patterns（2026-12-09）

## 目的
2つの公開パッケージについて、公開（GitHub public リポジトリ作成＋push）の可否をレビューする。レビュー自体は読み取りのみ。

## 対象
1. design-directions/
   - SKILL.md（Claude Code スキル。先頭に frontmatter name/description を統合側で追加済み）、tools/check_difference.py、tools/build_comparison.py、examples/（cards.json、pages 3枚、生成済み comparison.html）、README.md、LICENSE（MIT, daybreak0117）
   - 元は作者の手元で使っていたスキル。一般化: SKILL.md のローカル参照パス・採用経歴を汎用記述へ、build_comparison.py の日本語テンプレートを中立な英語へ。
   - 検証済み: check_difference.py はサンプルで pass、build_comparison.py は comparison.html 生成成功。個人名・ローカルパスの grep は無検出（統合側で確認）。
2. memory-patterns/
   - mp.py、eval.py、eval_cases.json、config.json、README.md、LICENSE（MIT）、.gitignore
   - 元は作者の私蔵ツール。監査で eval 素材に公開に適さない実在の個人事実が含まれていたため、eval_cases.json を全て架空データに置換し、外部ファイル依存（絶対パス）を除去済み。ollama_url / embed_model は環境変数で上書き可能に。Ollama 不在時は案内メッセージで終了。
   - 検証済み: 架空データで eval.py 12/12 全合格（2回）、config_hash=5df95744825e。個人識別語の grep は無検出（作業側で確認）。
   - 組み立て報告: 両パッケージとも組み立て時の作業記録あり（いずれも未公開の作業記録）

## 前提
- 公開名義は daybreak0117（本名は出さない）。ライセンスは両方 MIT。
- 先行例 subagent-model-guard は同じ手順（Claude＋Codex レビュー→修正→公開）で公開済み。
- 作者からは包括的な承認済み。ただし公開前レビューを通すのがこのラインの既定手順。

## 問い
- Q1: design-directions パッケージは公開可か。秘情報・個人文脈の残り、README の記述と実物の不一致、スキルとしての成立（frontmatter、配置手順）、サンプルの妥当性を実物で確認し、指摘は「公開前に必須」と「公開後でよい」に分けること。
- Q2: memory-patterns パッケージは公開可か。架空化した eval 素材に実在の事実の残りがないか、mp.py / eval.py のコードに個人情報・ローカル前提が残っていないか、README の主張（12/12 等）と実物の一致、依存（numpy / Ollama / bge-m3）の明記漏れを確認し、同様に分けること。
- Q3: リポジトリ名は design-directions / memory-patterns のままでよいか。GitHub の説明文（description）として各1行を提案すること。

## 出力形式
各問いごとに「票: 可 / 修正して可 / 否」と、必須指摘には file と該当箇所を挙げること。
