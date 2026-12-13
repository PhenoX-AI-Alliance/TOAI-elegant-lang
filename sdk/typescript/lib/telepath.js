/**
 * TOAI-elegant-lang (Project Telepath v5.5.0) Zero-Dependency ESM JavaScript SDK
 * ==============================================================================
 * Compiled ESM module compatible with Node.js (>=18), Deno, Bun, Cloudflare Workers,
 * Vite/Webpack bundlers, and modern browsers without experimental flags.
 */

export class UnknownSymbolError extends Error {
  constructor(symbol) {
    super(`Unknown symbol '${symbol}' is not registered in core_lexicon or macro_lexicon.`);
    this.name = "UnknownSymbolError";
  }
}

export class ElegantCodec {
  constructor(coreData, macroData) {
    this.verboseToCompact = new Map();
    this.compactToVerbose = new Map();
    this.definitions = new Map();
    this.macros = new Map();
    this.allMacros = new Map();
    this.macroNameToId = new Map();

    for (const [sym, item] of Object.entries((coreData && coreData.lexicon) || {})) {
      if (item && item.compact_id) {
        this.verboseToCompact.set(sym, item.compact_id);
        this.compactToVerbose.set(item.compact_id, sym);
        for (const alias of item.aliases || []) {
          if (!this.verboseToCompact.has(alias)) {
            this.verboseToCompact.set(alias, item.compact_id);
          }
        }
      }
      this.definitions.set(sym, item);
    }

    if (macroData) {
      for (const [mid, m] of Object.entries(macroData.archived_macros || {})) {
        this.allMacros.set(mid, m);
      }
      for (const [mid, m] of Object.entries(macroData.macros || {})) {
        this.macros.set(mid, m);
        this.allMacros.set(mid, m);
      }
      for (const [mid, m] of this.allMacros.entries()) {
        const rawName = ((m && m.name) || "").trim();
        if (rawName && /^§?[A-Z0-9_]+$/.test(rawName)) {
          const norm = rawName.startsWith("§") ? rawName : `§${rawName}`;
          if (!this.verboseToCompact.has(norm)) {
            this.macroNameToId.set(norm, mid);
          }
        }
      }
    }
  }

  static transformOutsideQuotes(text, fn) {
    if (!text) return text;
    const out = [];
    let buf = "";
    let inQuote = null;
    let escape = false;

    for (const ch of text) {
      if (inQuote !== null) {
        buf += ch;
        if (escape) {
          escape = false;
        } else if (ch === "\\") {
          escape = true;
        } else if (ch === inQuote) {
          out.push(buf);
          buf = "";
          inQuote = null;
        }
      } else {
        if (ch === '"' || ch === "'") {
          if (buf) {
            out.push(fn(buf));
            buf = "";
          }
          inQuote = ch;
          buf += ch;
        } else {
          buf += ch;
        }
      }
    }
    if (buf) {
      out.push(inQuote !== null ? buf : fn(buf));
    }
    return out.join("");
  }

  encode(text, onOov = "error") {
    return ElegantCodec.transformOutsideQuotes(text, (seg) =>
      seg.replace(/§[A-Za-z0-9_]+/g, (sym) => {
        if (/^§[A-Z][0-9]{2,4}$/.test(sym)) {
          if (this.compactToVerbose.has(sym) || this.allMacros.has(sym)) {
            return sym;
          }
        }
        const cid = this.verboseToCompact.get(sym);
        if (cid) return cid;
        const mid = this.macroNameToId.get(sym);
        if (mid) return mid;
        if (onOov === "keep") return sym;
        throw new UnknownSymbolError(sym);
      }),
    );
  }

  resolveMacro(macroId) {
    const m = this.allMacros.get(macroId);
    if (!m || !m.expansion) return macroId;
    return m.expansion.replace(/§[LSCDHG][0-9]{2,4}/g, (cid) => this.compactToVerbose.get(cid) || cid);
  }

  decode(text, expandMacros = false) {
    return ElegantCodec.transformOutsideQuotes(text, (seg) =>
      seg.replace(/§[A-Z][0-9]{2,4}(?![A-Za-z0-9_])/g, (cid) => {
        if (expandMacros && cid.startsWith("§X") && this.allMacros.has(cid)) {
          return `(${this.resolveMacro(cid)})`;
        }
        return this.compactToVerbose.get(cid) || cid;
      }),
    );
  }

  extractPayloads(text) {
    const payloads = [];
    for (const inner of ElegantCodec.iterBracketContents(text)) {
      const trimmed = inner.trim();
      if (!trimmed) continue;
      const obj = {};
      for (const seg of ElegantCodec.splitTopLevelComma(trimmed)) {
        const kv = ElegantCodec.parseKvItem(seg);
        if (kv) obj[kv[0]] = kv[1];
      }
      if (Object.keys(obj).length > 0) payloads.push(obj);
    }
    return payloads;
  }

  formatPayload(payload) {
    const parts = Object.entries(payload).map(([k, v]) => `${k}:${ElegantCodec.formatValue(v)}`);
    return `[${parts.join(", ")}]`;
  }

  buildJitMicroHeader(statement, lang = "en") {
    const unquoted = ElegantCodec.transformOutsideQuotes(statement, (s) => s);
    const matches = unquoted.match(/§[A-Za-z0-9_]+/g) || [];
    const unique = Array.from(new Set(matches));
    const lines = ["// TELEPATH JIT MICRO-GLOSSARY (TS-SDK v5.5)"];
    const emitted = new Set();

    const appendPrim = (cid, vSym) => {
      if (emitted.has(cid)) return;
      emitted.add(cid);
      const item = this.definitions.get(vSym);
      if (!item) return;
      const desc =
        lang === "ja"
          ? (item.japanese || "").split("。")[0].slice(0, 36)
          : (item.definition || "").split(".")[0].slice(0, 48);
      lines.push(`${cid}:${vSym}|${desc}`);
    };

    for (const tok of unique) {
      if (this.compactToVerbose.has(tok)) {
        appendPrim(tok, this.compactToVerbose.get(tok));
      } else if (this.verboseToCompact.has(tok)) {
        const cid = this.verboseToCompact.get(tok);
        appendPrim(cid, this.compactToVerbose.get(cid) || tok);
      } else if (this.allMacros.has(tok) || this.macroNameToId.has(tok)) {
        const mid = this.allMacros.has(tok) ? tok : this.macroNameToId.get(tok);
        const m = this.allMacros.get(mid);
        const expCompact = m.expansion ? this.encode(m.expansion, "keep") : "";
        lines.push(`${mid}:${m.name}=>${expCompact}`);
        for (const sub of expCompact.match(/§[A-Za-z0-9_]+/g) || []) {
          if (this.compactToVerbose.has(sub)) {
            appendPrim(sub, this.compactToVerbose.get(sub));
          }
        }
      }
    }
    return lines.join("\n");
  }

  static *iterBracketContents(text) {
    let inQuote = null;
    let escape = false;
    let depth = 0;
    let startIdx = -1;

    for (let i = 0; i < text.length; i++) {
      const ch = text[i];
      if (depth === 0) {
        if (ch === "[") {
          depth = 1;
          startIdx = i + 1;
          inQuote = null;
          escape = false;
        }
      } else {
        if (escape) {
          escape = false;
        } else if (ch === "\\") {
          escape = true;
        } else if (inQuote !== null) {
          if (ch === inQuote) inQuote = null;
        } else {
          if (ch === '"' || ch === "'") inQuote = ch;
          else if (ch === "[") depth++;
          else if (ch === "]") {
            depth--;
            if (depth === 0 && startIdx >= 0) {
              yield text.slice(startIdx, i);
              startIdx = -1;
            }
          }
        }
      }
    }
  }

  static splitTopLevelComma(inner) {
    const items = [];
    let buf = "";
    let inQuote = null;
    let escape = false;
    let nested = 0;

    for (const ch of inner) {
      if (escape) {
        buf += ch;
        escape = false;
      } else if (ch === "\\") {
        buf += ch;
        escape = true;
      } else if (inQuote !== null) {
        buf += ch;
        if (ch === inQuote) inQuote = null;
      } else {
        if (ch === '"' || ch === "'") {
          inQuote = ch;
          buf += ch;
        } else if (ch === "[" || ch === "{" || ch === "(") {
          nested++;
          buf += ch;
        } else if (ch === "]" || ch === "}" || ch === ")") {
          if (nested > 0) nested--;
          buf += ch;
        } else if (ch === "," && nested === 0) {
          if (buf.trim()) items.push(buf.trim());
          buf = "";
        } else {
          buf += ch;
        }
      }
    }
    if (buf.trim()) items.push(buf.trim());
    return items;
  }

  static isSingleQuoted(s) {
    if (s.length < 2 || (s[0] !== '"' && s[0] !== "'") || s[s.length - 1] !== s[0]) return false;
    const q = s[0];
    let esc = false;
    for (let i = 1; i < s.length - 1; i++) {
      const ch = s[i];
      if (esc) esc = false;
      else if (ch === "\\") esc = true;
      else if (ch === q) return false;
    }
    return !esc;
  }

  static unescapeQuoted(quoted) {
    const inner = quoted.slice(1, -1);
    let out = "";
    for (let i = 0; i < inner.length; i++) {
      const ch = inner[i];
      if (ch === "\\" && i + 1 < inner.length) {
        const nxt = inner[i + 1];
        if (nxt === "n") out += "\n";
        else if (nxt === "t") out += "\t";
        else if (nxt === "r") out += "\r";
        else out += nxt;
        i++;
      } else {
        out += ch;
      }
    }
    return out;
  }

  static parseValue(raw) {
    const s = raw.trim();
    if (ElegantCodec.isSingleQuoted(s)) return ElegantCodec.unescapeQuoted(s);
    if (s === "true" || s === "True") return true;
    if (s === "false" || s === "False") return false;
    if (s === "null" || s === "None") return null;
    if (s.startsWith("[") && s.endsWith("]")) {
      const inner = s.slice(1, -1).trim();
      if (!inner) return [];
      return ElegantCodec.splitTopLevelComma(inner).map((el) => ElegantCodec.parseValue(el));
    }
    if (s.startsWith("{") && s.endsWith("}")) {
      const inner = s.slice(1, -1).trim();
      const obj = {};
      if (!inner) return obj;
      for (const seg of ElegantCodec.splitTopLevelComma(inner)) {
        const kv = ElegantCodec.parseKvItem(seg);
        if (kv) obj[kv[0]] = kv[1];
      }
      return obj;
    }
    if (/^[+-]?[0-9]+$/.test(s)) return parseInt(s, 10);
    if (/^[+-]?(?:[0-9]+\.[0-9]*|\.[0-9]+|[0-9]+)(?:[eE][+-]?[0-9]+)?$/.test(s)) return parseFloat(s);
    return s;
  }

  static parseKvItem(item) {
    let inQuote = null;
    let escape = false;
    let nested = 0;
    let colonIdx = -1;

    for (let i = 0; i < item.length; i++) {
      const ch = item[i];
      if (escape) escape = false;
      else if (ch === "\\") escape = true;
      else if (inQuote !== null) {
        if (ch === inQuote) inQuote = null;
      } else {
        if (ch === '"' || ch === "'") inQuote = ch;
        else if (ch === "[" || ch === "{" || ch === "(") nested++;
        else if (ch === "]" || ch === "}" || ch === ")") {
          if (nested > 0) nested--;
        } else if (ch === ":" && nested === 0) {
          colonIdx = i;
          break;
        }
      }
    }
    if (colonIdx === -1) return null;
    const rawKey = item.slice(0, colonIdx).trim();
    const key = ElegantCodec.isSingleQuoted(rawKey) ? ElegantCodec.unescapeQuoted(rawKey) : rawKey;
    const val = ElegantCodec.parseValue(item.slice(colonIdx + 1));
    return [key, val];
  }

  static formatValue(v) {
    if (typeof v === "boolean") return v ? "true" : "false";
    if (v === null || v === undefined) return "null";
    if (typeof v === "number") return String(v);
    if (Array.isArray(v)) return `[${v.map((el) => ElegantCodec.formatValue(el)).join(", ")}]`;
    if (typeof v === "object") {
      const entries = Object.entries(v).map(
        ([k, val]) => `${k}:${ElegantCodec.formatValue(val)}`,
      );
      return `{${entries.join(", ")}}`;
    }
    const escaped = String(v).replace(/\\/g, "\\\\").replace(/"/g, '\\"');
    return `"${escaped}"`;
  }
}
