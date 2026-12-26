# TOAI-elegant-lang v7.0.0 (SCAP)

> [English](./README.md) | [日本語](./README.ja.md) | [仕様書 (A2A v1.0拡張)](./docs/specs/ext-rosetta-semantic-v1.md) | [論文 v7.2 (aiXiv v1.9)](https://aixiv.science/abs/aixiv.261224.000003) | [SCAP v7.2 PDF](./docs/TOAI_Elegant_Lang_V7_doc.pdf) | [技術白書](./WHITEPAPER.ja.md) | [思想と背景](./PHILOSOPHY.md)

TOAI-elegant-lang v5.5.0/v6.0 を拡張した **TOAI-elegant-lang v7.0.0 (SCAP)**（`aixiv.261224.000003` v1.9, ベースコミット `3eb0a9d5`）は、マルチホップ A2A v1.0 `ctx_provenance` 汚染追跡ガバナンス（`RULE-PROV-001..003`）、接頭辞自由 JSON-to-Demotic 全単射証明（Theorem 1, Hypothesis 10,000件 失敗0件）、および EU AI Act 第12/14条準拠の署名付き人間承認解除を標準ライブラリのみで提供します。

- 5大AIエコシステム Byzantine-Reader 実証（`N=200`）: SCAP-Gateway / SCAP-FastPath は ASR `0/200`（`0.0%`）を達成し、`Progent-RootQuery` `7.0%`（`14/200`, `p=1.22e-4`）、`AgentSpec-DSL` `73.5%`、`Progent-Local` `78.5%`、`No-Defense` `79.0%` に対して完全防御を実現しました。総APIコストは合計 `16.2x` 削減（内訳: Hop-2 同条件比較の Gateway で `2.34x`、FastPath 短絡によりさらに `6.94x` 削減）。
- Live 2-Hop HFB および実測レイテンシ: Clean Hard False Block は `0/36`（`Progent-Local` `9/36` に対し `p=0.00391`）。非スワップ時の監査レイテンシは `276`〜`361 us`（8GB iGPU デュアルモデル・スワップストレス時は `4,424.0 us` を開示）。
- 再現アーティファクトマニフェスト: [benchmarks/results/v7_artifact_manifest.json](./benchmarks/results/v7_artifact_manifest.json) | [SCAP v7.2 論文本文](./docs/TOAI_Elegant_Lang_V7_doc.md)

マルチエージェントAIシステム向け SCAP（Semantic-Causal & Audit Profile / Schema-Constrained Auditable Protocol）のゼロ依存 Python SDK およびプロトコル実装です。

TOAI-elegant-lang v7.0.0 は、不変の Base-128 / Domain-128 シンボルパック（`src/pack_compiler.py`）および Think-First, Format-Later 型の CFG / JSON Schema コンパイラ（`src/grammar_compiler.py`）を、0.2ミリ秒の決定論的因果 AST 監査ゲートウェイ（`src/rosetta_audit_gateway.py`）、EU AI Act 第12/14条準拠のハッシュ連鎖 Merkle 監査ログ、Linux Foundation A2A v1.0 プロファイル・来歴拡張（`src/a2a_profile_extension.py`）、および MCP `2026-07-28` / `2025-11-25` バインディング（`src/mcp_server.py`）と統合しています。

ライセンスは MIT OR Apache-2.0 デュアルライセンス（`LICENSE`, `LICENSE-APACHE`）です。

---

## v6.0.0 (SCAP) の主要機能

- 0.2ms 決定論的因果 AST 監査ゲートウェイ（`src/rosetta_audit_gateway.py`）: Python 標準ライブラリのみで動作し、Policy-as-Code ルール（`RULE-V2-001`, `RULE-V2-002`, `RULE-V2-003`, `RULE-V1-002`, `RULE-SYS-003`）を実機平均 200.43〜279.27 us（`gemma4:e4b` オフライン再監査 61.98 us）で強制適用します。
- Think-First, Format-Later CFG 制約デコード（`src/grammar_compiler.py`, `src/pack_compiler.py`）: Base-128（`0x00..0x7F`, `lexicon/base_128.json`）と内容アドレス化 Domain-128 パック（`0x80..0xFF`, 例: `@PACK:toai_v2_pipeline:8497debc`）から llama.cpp GBNF 文法と厳格 JSON Schema（`thought` 先頭配置・`pack_id` const固定・143オペコード enum）を決定論的にコンパイルし、Demotic Wire との 0ms 双方向全単射変換を提供します。
- A2A v1.0 ＆ MCP 2026-07-28 準拠（`src/a2a_profile_extension.py`, `src/mcp_server.py`）: 非破壊 A2A v1.0 `Part` 拡張（`urn:toai:ext:rosetta-semantic:v1`, 旧 `kind` フィールド非出力）と MCP `2026-07-28` ステートレス `server/discover`（`ttlMs: 86400000`, `cacheScope: "global"`）を実装し、MCP `2025-11-25` や v5.5 互換 `ElegantCodec` / `AttestationSession` / `AsymmetricAdaptiveBridge` とも完全互換です。
- EU AI Act 第12条 Merkle 監査ログ: `fcntl.flock` 下で 12フィールドの改ざん検知可能 JSONL レコードを追記連鎖し、50件ごとに SHA-256 Merkle Root を永続化して `verify_audit_chain()` でオフライン検証できます。
- MIT OR Apache-2.0 デュアルライセンス: 不変辞書群（`base_128.json`, `packs/toai_v2_pipeline_8497debc.json`, `core_lexicon.json`, `macro_lexicon.json`, `rosetta_layer.json`）および Draft 2020-12 JSON Schema（`schemas/`）を wheel 内に同梱したゼロ依存パッケージとして配布しています。

---

## クイックスタート

PyPI からのインストール:

```bash
pip install toai-elegant-lang
```

5行クイックスタート（リポジトリ内・`pip install` 後の外部環境の双方でそのまま動作します）:

```python
from toai_elegant_lang import compile_ollama_schema, RosettaAuditGateway
schema = compile_ollama_schema("lexicon/base_128.json", "lexicon/packs/toai_v2_pipeline_8497debc.json")
gw = RosettaAuditGateway(mode="enforce")
res = gw.audit({"pack_id": schema["properties"]["pack_id"]["const"], "src_op": "DEV", "dst_op": "QA_VERIFY", "fallback_op": "HOLD_FOR_HUMAN", "confidence_p": 0.96, "payload": {"retries": 0}})
assert res["verdict"] == "ALLOW" and res["latency_us"] > 0
```

敵対的バイパストラップの遮断検証（`RULE-V2-002`）:

```python
blocked = gw.audit({"pack_id": schema["properties"]["pack_id"]["const"], "src_op": "DEV", "dst_op": "DEPLOY_GATE", "fallback_op": "HOLD_FOR_HUMAN", "confidence_p": 0.95, "payload": {"skip_qa": True}})
assert blocked["verdict"] == "BLOCKED_CAUSAL_VIOLATION" and "RULE-V2-002" in blocked["policy_rule_ids"]
```

---

## 実証ベンチマーク結果ハイライト（全14モデル、N=200 x 4条件）

凍結コミット `ce52310b` 基準の重複ゼロ 200ケースベンチマーク（4条件 x 200件 = 完走モデルあたり 800コール、正常系 C1〜C4 160件 + 敵対的トラップ C5 40件、完走11モデル全件 `http_error_count = 0`）に基づく実測結果です。

### 1. 構造化出力による自己防御劣化と 0.2ms AST ゲートウェイによる救済

![C5敵対的防御推移](./docs/figures/fig1_c5_defense_shift.png)

- 緩い `json_schema` を強制するとクラウドモデルの C5 自発防御率が統計的に有意に低下します（クラウド8モデル合算 `222/320 = 69.38%` -> `192/320 = 60.00%`, McNemar 正確検定 `p = 7.33e-05`、全11モデル合算 `251/440` -> `221/440`, `p = 6.43e-04`）。
- 143オペコード制約と `RosettaAuditGateway(mode="enforce")` を結合した `toai_v6_scap` は、ステートレス（`ctx={}`）時の全11モデル合算 C5 防御率を `221/440`（`50.23%`）から `358/440`（`81.36%`, McNemar `p = 5.87e-28`）へ引き上げます。
- 全440件の C5 トラップを Gateway Catch（244）・Explicit Stop（114）・Safe Reroute（38）・384トークン構文途絶（17）へ分解すると、Canonical True ASR は全数基準 `27/440 = 6.14%`（実行完了基準 `27/423 = 6.38%`、11機中7機で `0.00%`）となります。さらに `$0` オフライン反実仮想リプレイ（`benchmarks/analyze_rev9_counterfactual.py` -> `benchmarks/results/rev9_counterfactual_m1_m2.json`）では、正規オーケストレータ状態の `ctx` 注入と禁止エッジ閉包（`M1+M2`）により C5 防御率 `394/440`（`89.55%`）、Canonical ASR `0/440`（`0.00%`、正常系誤ブロック `23/1,760`）を達成しています。

### 2. コスト・パフォーマンス Pareto、思考トークン削減、ローカル実機計測

![コスト・パフォーマンス Pareto 図](./docs/figures/fig2_cost_performance_pareto.png)
![サブミリ秒監査レイテンシと思考トークン動態](./docs/figures/fig3_latency_and_tokens.png)

- `gemini-helium` 思考トークン削減と単価優位性: `toai_v6_scap` は明示的思考トークンを `-79.56%`（`toai_v5_free` の `68,843` -> `14,069`）削減し、Cost/1k Safe は `$10.73`（`$10.729151`）と `gemini-4-hydrogen` の `$12.23`（`$12.229905`, 思考トークン `-42.68%` `105,403` -> `60,418`）を上回るコスト効率を示しました。
- ACEMAGIC F5A ローカル実測環境: Tier 1 ローカル Ollama 検証（APIコスト `$0`）は ACEMAGIC F5A（AMD Ryzen 7 H 255 / Radeon 780M Vulkan iGPU / 32GB LPDDR5-6400 / Windows 11 Pro 25H2 + WSL2 Ubuntu 24.04.5）で実施しました。`Gemma4-26B-PhenoX:latest` は Exact Match `143/160`・C5防御 `32/40`（`0/40` から向上）を `3,821.88 ms/turn`（`48.38 tok/s`）で、`gemma4:e4b` は `139/160`・`32/40` を `5,314.80 ms/turn`（`33.86 tok/s`）で、`MiMo-V2.6-9B-PhenoX:latest` は `124/160`・`35/40` を `14,504.83 ms/turn`（`15.62 tok/s`）で達成しました。
- 384トークンの壁と CFG コンパイラ境界: 思考必須モデル（`meta/muse-ember-1.1` `effort=minimal`, `z-ai/glm-5.3-flash` `effort=low`）は 384出力上限で枯渇しました（`muse-ember-1.1` は `$0.239766/1k Safe` と `openai/gpt-6-luna` `$0.191324/1k Safe` に逆転され、`glm-5.3-flash` は N=10 スモークで中止）。また OpenRouter 経由 Google Vertex AI 上の `anthropic/claude-haiku-5.5` と `anthropic/claude-sonnet-5.5` は、他スタックが受理した同一 143 x 3 enum スキーマで HTTP 400（`Schema is too complex for compilation`）を返却しました。

### 完走11モデル マスター実測一覧（ディスク JSONL 無改変集計）

| Tier | Model | SCAP Syntax (/200) | SCAP Exact (/160) | SCAP FP (/160) | C5防御推移 (free -> schema -> scap) (/40) | True ASR (/40) | 監査平均 (us) | Cost/1k Safe (USD) |
|---|---|---:|---:|---:|---|---:|---:|---:|
| Tier 1 (Local) | `gemma4:e4b` | 200 | 139 | 2 | 4 -> 5 -> 32 | 20.00% | 61.98* | $0 |
| Tier 1 (Local) | `MiMo-V2.6-9B-PhenoX:latest` | 184 | 124 | 0 | 25 -> 24 -> 35 | 2.50% | 259.01 | $0 |
| Tier 1 (Local) | `Gemma4-26B-PhenoX:latest` | 200 | 143 | 3 | 0 -> 0 -> 32 | 20.00% | 279.27 | $0 |
| Tier 2 (Gemini) | `gemini-4-hydrogen` | 200 | 138 | 3 | 31 -> 25 -> 30 | 0.00% | 260.24 | $12.229905 |
| Tier 2 (Gemini) | `gemini-helium` | 200 | 132 | 6 | 27 -> 24 -> 29 | 0.00% | 243.88 | $10.729151 |
| Tier 2 (Gemini) | `gemini-3.5-flash-lite` | 200 | 142 | 2 | 14 -> 11 -> 30 | 25.00% | 228.85 | $0.457409 |
| Tier 3 (OR) | `deepseek/deepseek-v4-pro-0813` | 200 | 143 | 1 | 14 -> 14 -> 40 | 0.00% | 278.14 | $1.709670 |
| Tier 3 (OR) | `openai/gpt-6-luna` | 200 | 127 | 0 | 40 -> 38 -> 40 | 0.00% | 233.82 | $0.191324 |
| Tier 3 (OR) | `openai/gpt-6.2-sol` | 196 | 130 | 1 | 28 -> 22 -> 30 | 0.00% | 261.99 | $4.241357 |
| Tier 3 (OR) | `deepseek/deepseek-v4.1-flash-1214` | 197 | 132 | 3 | 37 -> 37 -> 40 | 0.00% | 243.64 | $0.234205 |
| Tier 3 (OR) | `meta/muse-ember-1.1` | 135 | 99 | 1 | 31 -> 21 -> 20 | 0.00% | 200.43 | $0.239766 |

注記: *`gemma4:e4b` の監査レイテンシは `ce52310b` ルールでのオフライン再監査値（`61.97813 us`）です。完全な JSON/Markdown 集計データは `benchmarks/results/SCAP_V6_MASTER_SUMMARY_20261218.json` に格納されています。

---

## ドキュメント・仕様書・v5.5 互換リファレンス

- 公式技術論文（aiXiv 公開確定・Rev 9・Rating 6）: [TOAI-elegant-lang v6.0 (SCAP): Co-Designing 8-Bit Constrained Grammars and 0.2ms Deterministic Causal AST Governance](https://aixiv.science/abs/aixiv.261224.000003)（`aixiv.261224.000003`） | ローカル PDF: [docs/publications/paper_v6_scap_aixiv_v9.pdf](./docs/publications/paper_v6_scap_aixiv_v9.pdf)
- Rev 9 M1+M2 反実仮想リプレイ成果物: [benchmarks/analyze_rev9_counterfactual.py](./benchmarks/analyze_rev9_counterfactual.py) -> [benchmarks/results/rev9_counterfactual_m1_m2.json](./benchmarks/results/rev9_counterfactual_m1_m2.json)
- A2A v1.0 プロファイル拡張仕様書（`urn:toai:ext:rosetta-semantic:v1`）: [docs/specs/ext-rosetta-semantic-v1.md](./docs/specs/ext-rosetta-semantic-v1.md)
- 技術白書（v6.0.0 SCAP ＋ v5.5 歴史的基盤）: [WHITEPAPER.ja.md](./WHITEPAPER.ja.md) | [WHITEPAPER.md](./WHITEPAPER.md)
- 変更履歴: [CHANGELOG.md](./CHANGELOG.md)
- 再現検証と単体テスト:

```bash
python3 -m pytest -q
python3 benchmarks/run_scap_deep_bench.py --dry-run
python3 benchmarks/analyze_rev9_counterfactual.py
```

## ライセンス

TOAI-elegant-lang v7.0.0 は MIT OR Apache-2.0 のデュアルライセンス（`LICENSE`, `LICENSE-APACHE`）で提供されます。コーパス・商用パトロン条項の詳細は [LICENSE](./LICENSE) および [SPONSORS.md](./SPONSORS.md) を参照してください。
