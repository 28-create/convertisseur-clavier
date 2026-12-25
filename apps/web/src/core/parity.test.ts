import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import {
  AZ_TO_QW,
  CAPS_SWAP,
  EN_TO_HE,
  FR_TO_HE,
  HE_TO_EN,
  HE_TO_FR,
  QW_TO_AZ,
  convertSmart,
  detectDir,
} from './generated';

type ConvertSmart = (
  text: string,
  fullMap: Record<string, string>,
  swapCaps: Record<string, string> | null,
  toFrench: boolean,
) => string;

const HTML = readFileSync(
  fileURLToPath(new URL('../../../../convertisseur.html', import.meta.url)),
  'utf8',
);

const GENERATED_MAPS = {
  FR_TO_HE,
  HE_TO_FR,
  EN_TO_HE,
  HE_TO_EN,
  QW_TO_AZ,
  AZ_TO_QW,
  CAPS_SWAP,
} as const;

function extractObject(source: string, name: string): Record<string, string> {
  const marker = `const ${name} = `;
  const start = source.indexOf(marker);
  if (start < 0) throw new Error(`const ${name} introuvable`);
  const begin = source.indexOf('{', start + marker.length);
  let depth = 0;
  let quote: string | null = null;
  let escaped = false;
  for (let index = begin; index < source.length; index += 1) {
    const char = source[index];
    if (quote) {
      if (escaped) escaped = false;
      else if (char === '\\') escaped = true;
      else if (char === quote) quote = null;
      continue;
    }
    if (char === "'" || char === '"' || char === '`') {
      quote = char;
    } else if (char === '{') {
      depth += 1;
    } else if (char === '}') {
      depth -= 1;
      if (depth === 0) {
        return new Function(`return (${source.slice(begin, index + 1)})`)() as Record<
          string,
          string
        >;
      }
    }
  }
  throw new Error(`objet ${name} non termine`);
}

function extractFunction(source: string, name: string): Function {
  const match = source.match(
    new RegExp(`function ${name}\\([^)]*\\) \\{.*?^\\}`, 'ms'),
  );
  if (!match) throw new Error(`function ${name} introuvable`);
  return new Function(`return (${match[0]})`)() as Function;
}

function rng(seed: number) {
  let state = seed >>> 0;
  return () => {
    state += 0x6d2b79f5;
    let value = state;
    value = Math.imul(value ^ (value >>> 15), value | 1);
    value ^= value + Math.imul(value ^ (value >>> 7), value | 61);
    return ((value ^ (value >>> 14)) >>> 0) / 4294967296;
  };
}

const LATIN = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 éèêëàâäçîïôöùûüÉÈÀÇ';
const HEBREW = 'אבגדהוזחטיכלמנסעפצקרשתםןףךץ';
const PUNCTUATION = " .,;:!?'\"-()[]{}";

describe('parite avec convertisseur.html', () => {
  it('extrait exactement les six tables et CAPS_SWAP', () => {
    for (const [name, expected] of Object.entries(GENERATED_MAPS)) {
      expect(extractObject(HTML, name), name).toEqual(expected);
    }
  });

  it('garde convertSmart et detectDir identiques sur des cas aleatoires', () => {
    const htmlConvert = extractFunction(HTML, 'convertSmart') as ConvertSmart;
    const htmlDetect = extractFunction(HTML, 'detectDir') as (
      text: string,
    ) => string;
    const random = rng(0x5eed1234);
    let mismatch: unknown = null;

    for (let caseIndex = 0; caseIndex < 3000; caseIndex += 1) {
      const length = Math.floor(random() * 70);
      let text = '';
      for (let index = 0; index < length; index += 1) {
        const bucket = random();
        const pool =
          bucket < 0.25 ? HEBREW : bucket < 0.8 ? LATIN : PUNCTUATION;
        text += pool[Math.floor(random() * pool.length)];
      }
      const layout = random() < 0.5 ? 'azerty' : 'qwerty';
      const toFrench = random() < 0.5;
      const map =
        layout === 'azerty'
          ? toFrench
            ? HE_TO_FR
            : FR_TO_HE
          : toFrench
            ? HE_TO_EN
            : EN_TO_HE;
      const swapCaps = layout === 'azerty' ? CAPS_SWAP : null;
      const actual = convertSmart(text, map, swapCaps, toFrench);
      const expected = htmlConvert(text, { ...map }, swapCaps, toFrench);
      if (actual !== expected) {
        mismatch = { caseIndex, text, layout, toFrench, actual, expected };
        break;
      }
      if (detectDir(text) !== htmlDetect(text)) {
        mismatch = {
          caseIndex,
          text,
          detectDir: detectDir(text),
          expected: htmlDetect(text),
        };
        break;
      }
    }

    expect(mismatch).toBeNull();
  });
});
