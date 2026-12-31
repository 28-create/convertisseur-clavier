// Fichier GENERE depuis convertisseur.html par tools/gen_web_core.py.
// Ne pas modifier a la main : lancer `python tools/gen_web_core.py`.
// Tant que la parite PWA/HTML n'est pas prouvee, convertisseur.html
// reste la source de verite des tables et de la conversion.

export type ConversionDirection = 'toHe' | 'toFr';

export const FR_TO_HE: Readonly<Record<string, string>> = {
  'a': '/', 'A': '/', 'z': "'", 'Z': "'", 'e': 'ק', 'E': 'ק',
  'r': 'ר', 'R': 'ר', 't': 'א', 'T': 'א', 'y': 'ט', 'Y': 'ט',
  'u': 'ו', 'U': 'ו', 'i': 'ן', 'I': 'ן', 'o': 'ם', 'O': 'ם',
  'p': 'פ', 'P': 'פ', '^': ']', '¨': '}', '$': '[', '£': '{', '¤': '{',
  'q': 'ש', 'Q': 'ש', 's': 'ד', 'S': 'ד', 'd': 'ג', 'D': 'ג',
  'f': 'כ', 'F': 'כ', 'g': 'ע', 'G': 'ע', 'h': 'י', 'H': 'י',
  'j': 'ח', 'J': 'ח', 'k': 'ל', 'K': 'ל', 'l': 'ך', 'L': 'ך',
  'm': 'ף', 'M': 'ף', 'ù': ',', 'Ù': ',', '%': '"',
  '*': '\\', 'w': 'ז', 'W': 'ז', 'x': 'ס', 'X': 'ס',
  'c': 'ב', 'C': 'ב', 'v': 'ה', 'V': 'ה', 'b': 'נ', 'B': 'נ',
  'n': 'מ', 'N': 'מ', ',': 'צ', '?': 'צ', ';': 'ת', '.': 'ת',
  ':': 'ץ', '/': 'ץ', '!': '.', '§': '.', '²': ';',
  '&': '1', '1': '1', 'é': '2', '2': '2', '~': '2',
  '"': '3', '3': '3', '#': '3', "'": '4', '4': '4', '{': '4',
  '(': '5', '5': '5', '[': '5', '-': '6', '6': '6', '|': '6',
  'è': '7', '7': '7', '`': '7', '_': '8', '8': '8', '\\': '8',
  'ç': '9', '9': '9', 'à': '0', '0': '0', '@': '0',
  ')': '-', '°': '_', ']': '-', '=': '=', '+': '+', '}': '=',
};

export const HE_TO_FR: Readonly<Record<string, string>> = {
  '/': 'a', "'": 'z', 'ק': 'e', 'ר': 'r', 'א': 't', 'ט': 'y',
  'ו': 'u', 'ן': 'i', 'ם': 'o', 'פ': 'p', ']': '^', '[': '$',
  'ש': 'q', 'ד': 's', 'ג': 'd', 'כ': 'f', 'ע': 'g', 'י': 'h', 'ח': 'j',
  'ל': 'k', 'ך': 'l', 'ף': 'm', ',': 'ù',
  'ז': 'w', 'ס': 'x', 'ב': 'c', 'ה': 'v', 'נ': 'b', 'מ': 'n',
  'צ': ',', 'ת': ';', 'ץ': ':', '.': '!', ';': '²',
  '1': '&', '2': 'é', '3': '"', '4': "'", '5': '(', '6': '-',
  '7': 'è', '8': '_', '9': 'ç', '0': 'à', '-': ')', '=': '=',
  'Q': 'A', 'W': 'Z', 'E': 'E', 'R': 'R', 'T': 'T', 'Y': 'Y', 'U': 'U',
  'I': 'I', 'O': 'O', 'P': 'P', 'A': 'Q', 'S': 'S', 'D': 'D', 'F': 'F',
  'G': 'G', 'H': 'H', 'J': 'J', 'K': 'K', 'L': 'L', 'Z': 'W', 'X': 'X',
  'C': 'C', 'V': 'V', 'B': 'B', 'N': 'N', 'M': ',',
  ':': 'M', '"': '%', ')': 'ç', '(': 'à',
};

export const EN_TO_HE: Readonly<Record<string, string>> = {
  'q': '/', 'Q': '/', 'w': "'", 'W': "'",
  'e': 'ק', 'E': 'ק', 'r': 'ר', 'R': 'ר', 't': 'א', 'T': 'א',
  'y': 'ט', 'Y': 'ט', 'u': 'ו', 'U': 'ו', 'i': 'ן', 'I': 'ן',
  'o': 'ם', 'O': 'ם', 'p': 'פ', 'P': 'פ', '[': ']', '{': '}',
  ']': '[', '}': '{', '\\': '\\', '|': '|',
  'a': 'ש', 'A': 'ש', 's': 'ד', 'S': 'ד', 'd': 'ג', 'D': 'ג',
  'f': 'כ', 'F': 'כ', 'g': 'ע', 'G': 'ע', 'h': 'י', 'H': 'י',
  'j': 'ח', 'J': 'ח', 'k': 'ל', 'K': 'ל', 'l': 'ך', 'L': 'ך',
  ';': 'ף', ':': 'ף', "'": ',', '"': '"',
  'z': 'ז', 'Z': 'ז', 'x': 'ס', 'X': 'ס', 'c': 'ב', 'C': 'ב',
  'v': 'ה', 'V': 'ה', 'b': 'נ', 'B': 'נ', 'n': 'מ', 'N': 'מ',
  'm': 'צ', 'M': 'צ', ',': 'ת', '<': '>', '.': 'ץ', '>': '<',
  '/': '.', '?': '.', '`': ';', '~': ';',
  '1': '1', '!': '!', '2': '2', '@': '@', '3': '3', '#': '#',
  '4': '4', '$': '$', '5': '5', '%': '%', '6': '6', '^': '^',
  '7': '7', '&': '&', '8': '8', '*': '*', '9': '9', '(': ')',
  '0': '0', ')': '(', '-': '-', '_': '_', '=': '=', '+': '+',
};

export const HE_TO_EN: Readonly<Record<string, string>> = {
  '/': 'q', "'": 'w', 'ק': 'e', 'ר': 'r', 'א': 't', 'ט': 'y',
  'ו': 'u', 'ן': 'i', 'ם': 'o', 'פ': 'p', ']': '[', '[': ']',
  '}': '{', '{': '}', 'ש': 'a', 'ד': 's', 'ג': 'd', 'כ': 'f',
  'ע': 'g', 'י': 'h', 'ח': 'j', 'ל': 'k', 'ך': 'l', 'ף': ';', ',': "'", '"': '"',
  'ז': 'z', 'ס': 'x', 'ב': 'c', 'ה': 'v', 'נ': 'b', 'מ': 'n',
  'צ': 'm', 'ת': ',', 'ץ': '.', '.': '/', ';': '`',
  ')': '(', '(': ')', '>': '<', '<': '>',
};

export const QW_TO_AZ: Readonly<Record<string, string>> = {
  'q': 'a', 'Q': 'A', 'w': 'z', 'W': 'Z',
  'a': 'q', 'A': 'Q', 'z': 'w', 'Z': 'W',
  'm': ',', 'M': '?',
  ';': 'm', ':': 'M', "'": 'ù', '"': '%',
  ',': ';', '<': '.', '.': ':', '>': '/',
  '/': '!', '?': '§', '[': '^', '{': '¨',
  ']': '$', '}': '£', '\\': '*', '|': 'μ', '`': '²',
  '1': '&', '2': 'é', '3': '"', '4': "'", '5': '(',
  '6': '-', '7': 'è', '8': '_', '9': 'ç', '0': 'à',
  '-': ')', '!': '1', '@': '2', '#': '3', '$': '4',
  '%': '5', '^': '6', '&': '7', '*': '8', '(': '9',
  ')': '0', '_': '°',
};

export const AZ_TO_QW: Readonly<Record<string, string>> = {
  'a': 'q', 'A': 'Q', 'z': 'w', 'Z': 'W',
  'q': 'a', 'Q': 'A', 'w': 'z', 'W': 'Z',
  ',': 'm', '?': 'M',
  'm': ';', 'M': ':', 'ù': "'", '%': '"',
  ';': ',', '.': '<', ':': '.', '/': '>',
  '!': '/', '§': '?', '^': '[', '¨': '{',
  '$': ']', '£': '}', '*': '\\', 'μ': '|', '²': '`',
  '&': '1', 'é': '2', '"': '3', "'": '4', '(': '5',
  '-': '6', 'è': '7', '_': '8', 'ç': '9', 'à': '0',
  ')': '-', '1': '!', '2': '@', '3': '#', '4': '$',
  '5': '%', '6': '^', '7': '&', '8': '*', '9': '(',
  '0': ')', '°': '_',
};

export const CAPS_SWAP: Readonly<Record<string, string>> = { Q: 'A', A: 'Q', W: 'Z', Z: 'W' };

export function convertSmart(
  text: string,
  fullMap: Readonly<Record<string, string>>,
  swapCaps: Readonly<Record<string, string>> | null,
  toFrench: boolean,
): string {
  const capsTok = (tok: string) => {
    const letters = tok.replace(/[^A-Za-zéèêëàâäçîïôöùûüÿœæÉÈÊËÀÂÄÇÎÏÔÖÙÛÜŸŒÆ]/g, '');
    return (letters.length && letters === letters.toUpperCase())
      ? [...tok].map(ch => (swapCaps && ch in swapCaps ? swapCaps[ch] : ch)).join('')
      : tok;
  };
  if (!/[\u0590-\u05FF]/.test(text)) {
    // Sans hebreu, pas de segmentation : un seul passage.
    if (!toFrench) return [...text].map(ch => (ch in fullMap ? fullMap[ch] : ch)).join('');
    if (!swapCaps) return text;
    return text.replace(/\S+/g, tok => (/[A-Z]/.test(tok) ? capsTok(tok) : tok));
  }
  if (!toFrench) {
    // Sens inverse : seuls les mots 100 % latins sont convertis
    // ("abcש" reste intact : le contexte mot-entier compte).
    return text.replace(/\S+/g, tok => (
      /[\u0590-\u05FF]/.test(tok) ? tok
        : [...tok].map(ch => (ch in fullMap ? fullMap[ch] : ch)).join('')
    ));
  }
  return text.replace(/\S+/g, tok => {
    if (/[\u0590-\u05FF]/.test(tok)) {
      return [...tok].map(ch => (ch in fullMap ? fullMap[ch] : ch)).join('');
    }
    return (swapCaps && /[A-Z]/.test(tok)) ? capsTok(tok) : tok;
  });
}

export function detectDir(text: string): ConversionDirection {
  // Doit rester identique a autodir() dans fix-presse-papiers.py
  // (meme classe latine accentuee, meme seuil 0.2).
  // Heuristique : du francais normal ne contient aucun hebreu ; si au
  // moins 20 % des lettres latines sont en fait de l'hebreu, c'est une
  // frappe en clavier hebreu a reconvertir. En dessous, l'hebreu present
  // est preserve tel quel (melange avec du vrai hebreu).
  const h = (text.match(/[\u0590-\u05FF]/g) || []).length;
  const l = (text.match(/[A-Za-zéèêëàâäçîïôöùûüÉÈÀÇÙ]/g) || []).length;
  return (h > 0 && h >= l * 0.2) ? 'toFr' : 'toHe';
}
