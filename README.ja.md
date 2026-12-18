# TOAI-elegant-lang（Project Telepath v5.5.0）

> 🌐 [English](./README.md) | [日本語](./README.ja.md) · 🎮 [Live Web Playground](./docs/playground/index.html) · 📑 [最新論文 v5.5.0 (PDF)](./paper/TOAI-elegant-lang_v5.5.0_Paper.pdf) · 📐 [RFC 2119 正規仕様書](./spec/SPEC_v5.5_CANONICAL.md) · 📄 [技術白書](./WHITEPAPER.ja.md) · 🌱 [背景と思想](./PHILOSOPHY.md)

**AIエージェント間（A2A / MCP）メッセージ向けの、辞書ベースの短縮通信プロトコル**です。100%型保持ロスレス・コーデック、LL(1) ASTコンパイラ、HMAC-SHA256 起源証明、および人間監査・コールドスタート用の対訳辞書（Rosetta / JITマイクロ辞書）を備えています。

`§SYS_RESOURCE_ARBITER` のような長いシンボル名を、共有辞書を使って `§S01` のような短いワイヤIDに置き換えます。構造化引数（`[key:val]`）は `bool`・`null`・ネスト配列／辞書・先頭ゼロ文字列 `"007"` まで厳密に型を保持し、復号すると元の文字列に完全に戻ります。

> [!NOTE]
> 本リポジトリはオープンソースの研究プロトコル（`v5.5.0`）です。以下の数値はすべてリポジトリ内の再現スクリプトで実測したものです。利用前に、各指標の定義と「**限界と2モード推論分析**」の節をご確認ください。

---

## できること

```text
冗長形  : @VER:5.5 @CTX:FINANCIAL_TRADING :: §SYS_RESOURCE_ARBITER [target:"USD/JPY", limit:150.5, ack:true] -[p:0.98, c:0.0622]-> §DATA_CAUSAL_TENSOR_MAP
ワイヤ  : @VER:5.5 @CTX:FINANCIAL_TRADING :: §S01 [target:"USD/JPY", limit:150.5, ack:true] -[p:0.98, c:0.0622]-> §D01
対訳辞書: §S01 = リソース調停, §D01 = 因果テンソルマップ（lexicon/rosetta_layer.json）
```

- **辞書**: 基本シンボル `256` 個（`lexicon/core_lexicon.json`）＋稼働中の複合マクロ `256` 個（`lexicon/macro_lexicon.json`。厳密な256枠LRU上限＋後方互換復号用に `2603` 個をアーカイブ保持）。
- **コーデック・LL(1)構文木・起源証明**（`src/codec.py`, `src/parser.py`, `src/attestation.py`）: 決定論的なエンコード／デコード、型保持 `[key:val]` 往復変換（`bool`, `null`, ネスト配列・辞書, `"007"` 文字列保護）、$\mathcal{O}(L)$ LL(1) 再帰下降ASTパーサー、および論文 Section 3 準拠 HMAC-SHA256 内部カウンタ起源証明（盲目改ざん受容確率 $<10^{-4}$/ターン）。
- **非対称アダプティブ・ブリッジ**（`src/adaptive_bridge.py`）: 受信モデル特性に応じ CPU 0ms で自動変換（キャッシュ済ワーカーには短縮ワイヤ、推論フラッグシップや未キャッシュ初回通信には Sacred展開＋使用語のみの **JITマイクロ辞書 [Cond F: 30〜60 tok]** を供給し、1,084 tok の辞書税と過思考クラッシュを解消）。
- **国際標準準拠・多言語SDK**: MCP `2025-11-25` stdio ＆ Streamable HTTP サーバー（`src/mcp_server.py`: `/mcp` JSON/SSE + `202 Accepted`）、Linux Foundation A2A `v1.0` アダプター（`src/a2a_adapter.py`, `/.well-known/agent-card.json`, [A2A拡張提案書](./spec/A2A_EXTENSION_PROPOSAL_v5.5.md)）、正規 `toai_elegant_lang` Pythonパッケージ、JSON Schema（`schemas/`）、ゼロ依存 TypeScript SDK（`sdk/typescript/`）。

## 計測結果

### 1. トークン削減（o200k_base トークナイザー、コーパス `4,538` 件）

| 比較 | 平均削減率 | 意味 |
|---|---|---|
| **ワイヤ vs 冗長形**（主指標） | **トークン `-40.4%`** | 同じメッセージの長い名前をワイヤIDに置き換えた場合 |
| 文字数（ワイヤ vs 冗長形） | 文字 `-48.8%` | |
| 「E2E」自然言語JSON比（副指標） | `-83.3%` | 比較対象は、人間向けの意図文に**全シンボルの日英辞書定義をすべて展開して加えたJSON**です。意図的に冗長な比較対象のため、典型的な削減率ではなく上限値として扱ってください。 |

### ホールドアウト比較（`python3 benchmarks/fair_bench.py`, N = 112）

| 形式 | 平均トークン（o200k） | 下流タスク正答率 | ロスレス |
|---|---|---|---|
| 冗長A2A（文章＋JSON） | 349.8 | 100.0% | ○ |
| 構造化ツールJSON | 165.2 | 100.0% | ○ |
| キー短縮JSON | 124.2 | 100.0% | ○ |
| LLMLingua型プルーニング（$\rho=0.35$） | 122.4 | 61.6% | ×（JSON構文・数値閾値が破損） |
| 単純なフラットテンプレート | **34.5** | 0.0% | ×（因果構造が失われる） |
| **TOAI ワイヤ** | **73.2** | **100.0%** | **○** |

### 外部標準エンタープライズ・ベンチマーク（`python3 benchmarks/external_domain_bench.py`, N = 20）

自己生成ドメインを一切含まない外部実務4領域（$\tau$-bench Retail、$\tau$-bench Airline、BFCL Kubernetes/Cloud、SWE-CI）の20タスクにおける比較：

| 形式 | 平均トークン（o200k） | 対 冗長A2A | 対 構造化JSON | 型付きAST往復完全性 |
|---|---|---|---|---|
| 標準 冗長A2A JSON-RPC | 172.1 | 0.0% | +51.9% | 100.0% |
| TOON（表形式／YAML短縮記法） | 125.5 | -27.1% | +10.8% | 一部のみ |
| 構造化ツール JSON-RPC | 113.2 | -34.2% | 0.0% | 100.0% |
| **TOAI v5.5 Wire + JIT（未キャッシュ1通目）** | **150.2** | **-12.7%** | +32.7% | **100.0%** |
| **TOAI v5.5 Demotic Wire（キャッシュ済）** | **69.4** | **-59.7%** | **-38.7%** | **100.0%** |

### 2. 受信側は理解できるか（4択ブラインドテスト、偶然の正答率 = 25%）

ホールドアウト `N = 112` 問（`corpus/holdout_comprehension.jsonl`）。`@CTX` ヘッダと `[k:v]` 引数は除去しています。

| 条件 | 受信側に見せるもの | 1問あたりトークン |
|---|---|---|
| A | ワイヤのみ | 約275 |
| B | 冗長シンボル名 | 約315 |
| C | 冗長名＋完全対訳辞書 | 約595 |
| **F (v5.5)** | **冗長名＋コンパクトJITマイクロ辞書（条件C比 `-29.9%`）** | **約417** |
| D | シンボルをシャッフル（対照） | 約315 |
| E | シンボル定義の連結（本当の上限ではない） | 約666 |

**実LLM受信者による結果**（`benchmarks/eval_comprehension.py --backend ollama|gemini|openai`、temperature 0）:

| 受信モデル | A | B | C | F（JIT辞書） | D（シャッフル） | E（平文） |
|---|---|---|---|---|---|---|
| `anthropic/claude-haiku-5.5` | 25/112 (22.3%) | 92/112 (82.1%) | 90/112 (80.4%) | 92/112 (82.1%) | 29/112 (25.9%) | 83/112 (74.1%) |
| `anthropic/claude-sonnet-5.5` | 33/112 (29.5%) | 60/112 (53.6%) | 72/112 (64.3%) | 67/112 (59.8%) | 25/112 (22.3%) | 53/112 (47.3%) |
| `deepseek-v4.1-flash-512k:latest` | 24/112 (21.4%) | 90/112 (80.4%) | 90/112 (80.4%) | - | 32/112 (28.6%) | 78/112 (69.6%) |
| `deepseek/deepseek-v4-pro` | 11/112 (9.8%) | 90/112 (80.4%) | 80/112 (71.4%) | - | 23/112 (20.5%) | 73/112 (65.2%) |
| `gemini-3.5-flash-lite` | 24/112 (21.4%) | 84/112 (75.0%) | 85/112 (75.9%) | 84/112 (75.0%) | 23/112 (20.5%) | 75/112 (67.0%) |
| `Gemma4-26B-PhenoX:latest (local Ollama)` | 30/112 (26.8%) | 93/112 (83.0%) | 87/112 (77.7%) | 89/112 (79.5%) | 27/112 (24.1%) | 80/112 (71.4%) |
| `openai/gpt-6-luna` | 31/112 (27.7%) | 94/112 (83.9%) | 91/112 (81.2%) | 93/112 (83.0%) | 28/112 (25.0%) | 82/112 (73.2%) |
| `MiMo-V2.6-9B-PhenoX:latest` | 30/112 (26.8%) | 93/112 (83.0%) | 87/112 (77.7%) | - | 29/112 (25.9%) | 77/112 (68.8%) |
| `orcarouter/Qwen3.8-Flash-Next-Uncensored:q3_K_M (Dedicated GPU via Ollama)` | 25/112 (22.3%) | 94/112 (83.9%) | 91/112 (81.2%) | - | 28/112 (25.0%) | 79/112 (70.5%) |

所見（Gemma4-26B、ローカル）: 条件Aは**シャッフル対照と有意差がありませんでした**（McNemar A vs D、p = 0.74）。つまり辞書なしのワイヤ単体では意味が伝わりません。一方、新設の **条件F（JITマイクロ辞書）** は条件Cからプロンプトトークンを **29.9%削減** しつつ同等の正答率を維持します。平文（E）がB・C・Fを下回るのは、Eが約100文字で切られた辞書定義の単純連結であり自然な文章ではないためです。

<details><summary>以前掲載していた、ルールベースのヒューリスティック受信者（LLMではない）の数値</summary>

旧版のREADMEでは A 44.6% / B 84.8% / C 93.8% / D 24.1% / E 98.2% と記載していました。これは `--backend blind_semantic`、つまり重みを手で調整した**ヒューリスティック**による数値で、言語モデルによる評価ではありません。透明性のためにのみ残しています。

</details>

## 限界と2モード推論分析

- **辞書なしではワイヤは理解されない。** 実LLMテストでは、評価したすべての主要モデルで条件A（ワイヤ単体）の正答率は偶然値（25%前後）と同程度でした。
- **完全辞書はキャッシュ前提・単発通信にはJITマイクロ辞書（`Cond F`）を推奨。** 完全辞書を含めると（条件C、約595 tok）平文（約666 tok）に近づきます。キャッシュなしの単発・初回通信では、使用シンボルのみを抽出する `codec.build_jit_micro_header()`（条件F、約417 tok）を使うことで1通目から冗長A2A比でトークン削減が成立します。
- **推論フラッグシップモデルにおける「2つの異なる劣化モード」（フラッグシップの逆説の解明）:**
  1. *可視CoTスピルオーバーによる厳格RPCスキーマ破壊（Claude Sonnet 5.5）*: 先頭1文字のみを許容する厳格パーサー下では Sonnet 5.5 は B: 53.6% / C: 64.3% に留まりましたが、生ログ監査（`parse_choice_letter_cot_aware`）の結果、27〜35問で複数段落のCoT推論を出力した末尾に最終回答（例: `**C**`）を記しており、**本来の意味理解度は B: 83.9%・C: 84.8% と全9モデル中最高**であることが判明しました。すなわち意味理解不足ではなく、出力トークン膨張とスキーマ逸脱が課題であり、構造化出力制約またはCoTクレンジングが必要です。
  2. *未接地ワイヤでの内部思考トークン枯渇（DeepSeek V4 Pro）*: 辞書なしの裸ワイヤ（条件A）では、内部推論トークンを使い果たして67/112問で空応答となり **9.8%** に急落しましたが、受信側 `AsymmetricAdaptiveBridge`（CPU 0ms）で Sacred名へ展開（条件B）するだけで空応答はゼロとなり **80.4%** へ完全回復しました。
- **ベンチマーク範囲。** 自己生成コーパス（`4,538` 件）および完全非重複ホールドアウト（`N = 112`）に加え、`v5.5.0` では非TOAI実務4領域の `benchmarks/external_domain_bench.py`（`N = 20`）を追加しました。より大規模な第三者マルチターン実環境での評価は今後の継続課題です。

## クイックスタート

```bash
pip install -e .
python3 -m pytest tests/ -q
```

```python
from toai_elegant_lang import ElegantCodec, AsymmetricAdaptiveBridge, parse_telepath_ast

codec = ElegantCodec()
wire = codec.encode('@CTX:FX :: §SYS_RESOURCE_ARBITER [code:"007", limit:150.5, ack:true] -> §DATA_CAUSAL_TENSOR_MAP')
print(wire)                       # @CTX:FX :: §S01 [code:"007", limit:150.5, ack:true] -> §D01
print(codec.decode(wire))         # 型保持のまま元の文字列に完全復元
ast = parse_telepath_ast(wire)    # O(L) LL(1) 再帰下降AST
```

MCP（stdio ＆ Streamable HTTP）＋ A2A v1.0 サーバー起動:

```bash
# Streamable HTTP MCP (/mcp) + A2A AgentCard (/.well-known/agent-card.json) + A2A RPC (/a2a) を起動
python3 -m toai_elegant_lang.cli serve --host 127.0.0.1 --port 8765

# 任意のMCP tools/list または OpenAPI スキーマを256枠RISC辞書へコンパイル（ツール定義トークン -86.7%〜-98.7% 削減）
python3 -m toai_elegant_lang.cli compile-mcp --demo-bench --show-index
```

```json
{"mcpServers": {"toai-elegant-lang": {"command": "python3", "args": ["-m", "toai_elegant_lang.mcp_server"]}}}
```

TypeScript / Node.js ゼロ依存 SDK（`sdk/typescript/telepath.ts`）:

```bash
node --experimental-strip-types -e 'import fs from "node:fs"; import {ElegantCodec} from "./sdk/typescript/telepath.ts"; const c=new ElegantCodec(JSON.parse(fs.readFileSync("./lexicon/core_lexicon.json","utf8"))); console.log(c.encode("@CTX:FX :: §SYS_RESOURCE_ARBITER [code:\"007\", ack:true] -> §DATA_CAUSAL_TENSOR_MAP"));'
```

## 数値の再現方法

```bash
python3 src/audit_corpus_alignment.py --verify-holdout corpus/holdout_comprehension.jsonl
python3 benchmarks/fair_bench.py && python3 benchmarks/external_domain_bench.py
python3 benchmarks/rate_distortion_phase_bench.py
python3 benchmarks/eval_comprehension.py run --cond ALL -n 112 --seed 7 --holdout \
    --backend ollama --model <model> --sleep 1 --out eval_prompts/holdout_112_llm
```

## 支援

コアはMITライセンスです。プロジェクトを支援していただける場合は [SPONSORS.md](./SPONSORS.md) をご覧ください。

---
*数値は `sync_whitepaper_metrics.py` により 2026-12-18 12:27 JST に自動生成されました。*
