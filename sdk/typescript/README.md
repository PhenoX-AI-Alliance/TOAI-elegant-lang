# `@phenox/toai-elegant-lang` — TypeScript / JavaScript SDK (v5.5)

Zero-dependency cross-runtime reference implementation of **TOAI-elegant-lang (Project Telepath v5.5)** for Node.js, Deno, Bun, Cloudflare Workers, and browsers.

## Usage

```ts
import fs from "node:fs";
import { ElegantCodec } from "./telepath.ts";

const core = JSON.parse(fs.readFileSync("../../lexicon/core_lexicon.json", "utf8"));
const macros = JSON.parse(fs.readFileSync("../../lexicon/macro_lexicon.json", "utf8"));

const codec = new ElegantCodec(core, macros);
const sacred = '@CTX:FX :: §SYS_RESOURCE_ARBITER [code:"007", ack:true, limit:150.5] -> §DATA_CAUSAL_TENSOR_MAP';
const wire = codec.encode(sacred);
console.log(wire);               // @CTX:FX :: §S01 [code:"007", ack:true, limit:150.5] -> §D01
console.log(codec.decode(wire)); // exact 100% lossless round-trip
console.log(codec.extractPayloads(wire));
console.log(codec.buildJitMicroHeader(wire));
```
