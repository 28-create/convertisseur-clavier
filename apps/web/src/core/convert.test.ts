import { describe, expect, it } from 'vitest';
import { convertText } from './convert';
import { detectDir } from './generated';

const base = { mode: 'hebrew' as const, latinDir: 'toAz' as const };

describe('detectDir', () => {
  it('detecte du latin tape en AZERTY', () => {
    expect(detectDir('qkuo')).toBe('toHe');
  });

  it('detecte de l hebreu a reconvertir', () => {
    expect(detectDir('שלום')).toBe('toFr');
  });

  it('laisse un texte francais normal en toHe', () => {
    expect(detectDir('bonjour')).toBe('toHe');
  });
});

describe('convertText', () => {
  it('convertit qkuo en hebreu avec AZERTY', () => {
    expect(
      convertText('qkuo', { ...base, layout: 'azerty' }),
    ).toEqual({
      output: 'שלום',
      direction: 'rtl',
      detectedDirection: 'toHe',
    });
  });

  it('convertit akuo en hebreu avec QWERTY', () => {
    expect(
      convertText('akuo', { ...base, layout: 'qwerty' }),
    ).toMatchObject({ output: 'שלום', direction: 'rtl' });
  });

  it('convertit l hebreu vers AZERTY', () => {
    expect(
      convertText('שלום', { ...base, layout: 'azerty' }),
    ).toMatchObject({ output: 'qkuo', direction: 'ltr' });
  });

  it('convertit l hebreu vers QWERTY', () => {
    expect(
      convertText('שלום', { ...base, layout: 'qwerty' }),
    ).toMatchObject({ output: 'akuo', direction: 'ltr' });
  });

  it('preserve le latin dans un texte mixte hebreu', () => {
    expect(
      convertText('Salut, נםמחםור !', { ...base, layout: 'azerty' }),
    ).toMatchObject({ output: 'Salut, bonjour !', direction: 'ltr' });
  });

  it('convertit les majuscules isolees Q/A/W/Z', () => {
    expect(
      convertText('AQ', { ...base, layout: 'azerty', direction: 'toFr' }),
    ).toMatchObject({ output: 'QA' });
  });

  it('convertit QWERTY vers AZERTY en mode latin', () => {
    expect(
      convertText('qwerty', {
        mode: 'latin',
        layout: 'azerty',
        latinDir: 'toAz',
      }),
    ).toMatchObject({ output: 'azerty', direction: 'ltr' });
  });

  it('respecte une direction forcee', () => {
    expect(
      convertText('bonjour', { ...base, layout: 'azerty', direction: 'toFr' }),
    ).toMatchObject({ output: 'bonjour', detectedDirection: 'toFr' });
  });
});
