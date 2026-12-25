import {
  AZ_TO_QW,
  CAPS_SWAP,
  EN_TO_HE,
  FR_TO_HE,
  HE_TO_EN,
  HE_TO_FR,
  QW_TO_AZ,
} from './generated';

export type Layout = 'azerty' | 'qwerty';
export type LatinDirection = 'toAz' | 'toQw';
export type Mode = 'hebrew' | 'latin';
export type Direction = 'auto' | 'toHe' | 'toFr';

export const MAPS = {
  azerty: {
    label: 'AZERTY',
    toHe: FR_TO_HE,
    toFr: HE_TO_FR,
    capsSwap: CAPS_SWAP,
  },
  qwerty: {
    label: 'QWERTY',
    toHe: EN_TO_HE,
    toFr: HE_TO_EN,
    capsSwap: null,
  },
} as const;

export const LATIN_MAPS = {
  toAz: QW_TO_AZ,
  toQw: AZ_TO_QW,
} as const;
