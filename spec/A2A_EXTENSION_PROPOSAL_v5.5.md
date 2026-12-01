# Linux Foundation A2A Profile Extension Proposal: `urn:toai:telepath:v5.5`

- **Extension URI:** `urn:toai:telepath:v5.5`
- **Extension Type:** Profile & Payload Serialization Extension
- **Target Base Specification:** Agent2Agent (A2A) Protocol `v1.0` (compatible with `v0.3`)
- **Media Type:** `application/vnd.toai.telepath+text`
- **Reference Implementations:** Python (`toai_elegant_lang`) & TypeScript (`@phenox/toai-elegant-lang`)

---

## 1. Motivation

Multi-agent topologies using A2A `SendMessage` (`message/send`) accumulate 10x–15x token overhead when exchanging multi-hop tool parameters, confidence weights, and fallback instructions in verbose prose or repetitive JSON keys. Binary serializers (Protobuf/CBOR) cannot be reasoned over directly inside LLM text contexts, while statistical token pruners (LLMLingua) corrupt numeric thresholds and JSON syntax.

`urn:toai:telepath:v5.5` defines an opt-in, lossless text wire extension for A2A that achieves:
1. **55.7%–79.1% BPE token reduction** on cached worker links with **100.0% AST and typed-parameter fidelity**.
2. **Single-message cold-start break-even (`1 msg`)** via Just-In-Time (JIT) Micro-Glossaries.
3. **Zero overthinking penalty on reasoning LLMs** via Asymmetric Receiver Profile Adaptation.

---

## 2. AgentCard Capability Declaration

An A2A server supporting this extension advertises it in `/.well-known/agent-card.json`:

```json
{
  "protocolVersion": "1.0.0",
  "name": "Example Telepath-Enabled Agent",
  "url": "https://agent.example.com/a2a",
  "version": "5.5.0",
  "capabilities": {
    "streaming": false,
    "pushNotifications": false,
    "extensions": [
      {
        "uri": "urn:toai:telepath:v5.5",
        "description": "Lossless Demotic Wire + Asymmetric JIT Micro-Glossary extension",
        "required": false,
        "params": {
          "lexiconVersion": "5.5.0",
          "lexiconFingerprint": "92513546",
          "receiverProfile": "fast_cached_worker",
          "wireMimeType": "application/vnd.toai.telepath+text"
        }
      }
    ]
  },
  "defaultInputModes": ["text/plain", "application/json", "application/vnd.toai.telepath+text"],
  "defaultOutputModes": ["text/plain", "application/json", "application/vnd.toai.telepath+text"]
}
```

### `params.receiverProfile` Values
- `"fast_cached_worker"`: Peer caches the 256-primitive codebook; send bare `Demotic Wire`.
- `"deliberative_reasoner"`: Peer uses extended thinking; send `sacred_jit` (`Sacred` + 30–60 tok JIT Micro-Glossary) or let the peer's `AsymmetricAdaptiveBridge` expand on ingress.
- `"deterministic_ast"`: Peer executes compiled LL(1) AST directly without LLM inference.

---

## 3. JSON-RPC `SendMessage` Binding

Clients activate the extension by setting HTTP header `A2A-Extensions: urn:toai:telepath:v5.5` and tagging `message.metadata.extension`:

```json
{
  "jsonrpc": "2.0",
  "id": "req-01",
  "method": "SendMessage",
  "params": {
    "message": {
      "role": "user",
      "messageId": "8f14e45fceea167a5a36dedd4bea2543",
      "parts": [
        {
          "kind": "text",
          "text": "@VER:5.5 @LEX:92513546 @CTX:RETAIL_ORDER :: §G01 [zip:\"00482\", verified:true] -[p:0.9900, c:0.0622]-> §G05 [refund_usd:49.95]"
        }
      ],
      "metadata": {
        "extension": "urn:toai:telepath:v5.5",
        "lexiconFingerprint": "92513546",
        "mode": "wire"
      }
    }
  }
}
```

---

## 4. Lexicon Drift & Graceful Fallback Procedure

1. If a receiver observes `metadata.lexiconFingerprint != local_fingerprint` and encounters an unknown macro `§X..`, it **SHOULD** resolve only the missing symbol(s) via the peer's MCP `lookup_symbols` tool, or reply with A2A error/metadata requesting `mode: "sacred_jit"`.
2. Peers that do not recognize `urn:toai:telepath:v5.5` ignore optional extensions per core A2A rules; senders **MUST** only send `mode="wire"` to peers advertising `urn:toai:telepath:v5.5` in their `AgentCard`.
