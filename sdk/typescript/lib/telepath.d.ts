export interface LexiconEntry {
  definition: string;
  japanese?: string;
  category: string;
  compact_id: string;
  aliases?: string[];
}

export interface MacroEntry {
  name: string;
  expansion: string;
  description?: string;
  pinned?: boolean;
}

export interface CoreLexiconData {
  version: string;
  lexicon: Record<string, LexiconEntry>;
}

export interface MacroLexiconData {
  version?: string;
  macros: Record<string, MacroEntry>;
  archived_macros?: Record<string, MacroEntry>;
}

export type OnOovPolicy = "error" | "keep";

export declare class UnknownSymbolError extends Error {
  constructor(symbol: string);
}

export declare class ElegantCodec {
  readonly verboseToCompact: Map<string, string>;
  readonly compactToVerbose: Map<string, string>;
  readonly definitions: Map<string, LexiconEntry>;
  readonly macros: Map<string, MacroEntry>;
  readonly allMacros: Map<string, MacroEntry>;
  readonly macroNameToId: Map<string, string>;

  constructor(coreData: CoreLexiconData, macroData?: MacroLexiconData);
  static transformOutsideQuotes(text: string, fn: (seg: string) => string): string;
  encode(text: string, onOov?: OnOovPolicy): string;
  resolveMacro(macroId: string): string;
  decode(text: string, expandMacros?: boolean): string;
  extractPayloads(text: string): Array<Record<string, unknown>>;
  formatPayload(payload: Record<string, unknown>): string;
  buildJitMicroHeader(statement: string, lang?: "en" | "ja"): string;
}
