import { convertSmart, detectDir, type ConversionDirection } from './generated';
import {
  LATIN_MAPS,
  MAPS,
  type Direction,
  type LatinDirection,
  type Layout,
  type Mode,
} from './maps';

export interface ConvertOptions {
  mode: Mode;
  layout: Layout;
  latinDir: LatinDirection;
  direction?: Direction;
}

export interface ConversionResult {
  output: string;
  direction: 'ltr' | 'rtl';
  detectedDirection: ConversionDirection | null;
}

const HEBREW = /[\u0590-\u05FF]/;

export function convertText(
  input: string,
  options: ConvertOptions,
): ConversionResult {
  if (!input) {
    return { output: '', direction: 'ltr', detectedDirection: null };
  }

  if (options.mode === 'latin') {
    const map = LATIN_MAPS[options.latinDir];
    const output = [...input]
      .map((ch) => (ch in map ? map[ch] : ch))
      .join('');
    return { output, direction: 'ltr', detectedDirection: null };
  }

  const direction =
    options.direction && options.direction !== 'auto'
      ? options.direction
      : detectDir(input);
  const toFrench = direction === 'toFr';
  const map = toFrench ? MAPS[options.layout].toFr : MAPS[options.layout].toHe;
  const output = convertSmart(
    input,
    map,
    MAPS[options.layout].capsSwap,
    toFrench,
  );

  return {
    output,
    direction: HEBREW.test(output) ? 'rtl' : 'ltr',
    detectedDirection: direction,
  };
}
