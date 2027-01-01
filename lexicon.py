# -*- coding: utf-8 -*-
"""Dictionnaire hors ligne Francais / Hebreu / Arameen-Rabbinique / Anglais.

Charge lexicon.bin (codage par prefixe + zlib, ~540 Ko, ~910 000 formes
flechies exactes, zero faux positif) a la demande et en thread-safe.
Fournit des predicats morphologiques rapides pour :
  - Francais : accents, ligatures, elisions (j'ai, qu'il, l'ami), traits d'union
  - Anglais  : contractions (don't, i'm, world's), mots composes
  - Hebreu & Arameen : niqqud/taamim, maqaf, prefixes (ו/ה/ב/כ/ל/מ/ש/ד et
    combinaisons), suffixes arameens (-א, -ין, -ייא, -ותא, -יה, -יהו, -ינן...),
    vav inversif biblique, abreviations rabbiniques (רש"י, רמב"ם, קמ"ל, וכו').

Importable sous Linux et Windows sans aucune dependance externe.
"""
import json
import os
import re
import struct
import sys
import threading
import unicodedata
import zlib

MAGIC = b'CLVLX01\n'

_LOCK = threading.Lock()
_LOADED = False
_FR = frozenset()
_HE = frozenset()
_AR = frozenset()
_EN = frozenset()
_HE_COMMON = frozenset()
_STATS = {}

_LEAD_PUNCT = '([{"\'\u00ab\u2018\u201c\u201e\u2026\u2013\u2014-'
_TRAIL_PUNCT = '.,;:!?)]}"\'\u00bb\u2019\u201d\u2026\u2013\u2014-'
_HEB_STRIP_LEAD = '([{"\u00ab\u2018\u201c\u201e\u2026\u2013\u2014-.,;:!?'
_HEB_STRIP_TRAIL = '.,;:!?)]}"\u00bb\u2019\u201d\u2026\u2013\u2014-'
_HEB_PREFIX_NUM_RE = re.compile(
    r'^[\u05d5\u05d4\u05d1\u05db\u05dc\u05de\u05e9]{1,3}-\d+(?:[:.,]\d+)?$'
)
_HEB_GERESH_HOST = frozenset('\u05d2\u05d6\u05e6\u05e5\u05ea\u05d3')
_HEB_VOWEL_MATRES = frozenset('\u05d0\u05d4\u05d5\u05d9')
_BAD_LAT_TRAIL_RE = re.compile(r'(?:,;|;,)$')

_FR_ELISIONS = frozenset((
    'l', 'd', 'j', 'n', 's', 't', 'm', 'c', 'qu',
    'jusqu', 'lorsqu', 'puisqu', 'quelqu', 'presqu', 'entr', 'grand', 'aujourd',
))

_EN_CONTRACTION_TAILS = frozenset((
    's', 't', 'm', 're', 've', 'll', 'd',
))
_EN_NT_STEMS = frozenset((
    'don', 'doesn', 'didn', 'isn', 'aren', 'wasn', 'weren', 'haven', 'hasn',
    'hadn', 'won', 'wouldn', 'couldn', 'shouldn', 'mustn', 'needn', 'shan',
    'ain', 'can',
))

# Prefixes hebreux et arameens (1 a 3 lettres, ordre du plus court au plus long)
_HE_PREFIXES = (
    '\u05d5', '\u05d4', '\u05d1', '\u05db', '\u05dc', '\u05de', '\u05e9', '\u05d3',
    '\u05d5\u05d4', '\u05d5\u05d1', '\u05d5\u05db', '\u05d5\u05dc',
    '\u05d5\u05de', '\u05d5\u05e9', '\u05d5\u05d3',
    '\u05e9\u05d4', '\u05e9\u05d1', '\u05e9\u05db', '\u05e9\u05dc', '\u05e9\u05de',
    '\u05d3\u05d4', '\u05d3\u05d1', '\u05d3\u05db', '\u05d3\u05dc', '\u05d3\u05de',
    '\u05d1\u05d4', '\u05db\u05d4', '\u05dc\u05d4', '\u05de\u05d4',
    '\u05de\u05d1', '\u05de\u05db', '\u05de\u05dc', '\u05de\u05e9', '\u05de\u05d3',
    '\u05dc\u05db', '\u05dc\u05d1', '\u05d1\u05db', '\u05d1\u05d3',
    '\u05db\u05d3', '\u05dc\u05d3', '\u05db\u05e9', '\u05d1\u05e9', '\u05dc\u05e9',
    '\u05d5\u05db\u05e9', '\u05dc\u05db\u05e9', '\u05d5\u05d1\u05e9',
    '\u05d5\u05e9\u05d1', '\u05d5\u05e9\u05dc', '\u05d5\u05e9\u05de',
    '\u05d5\u05e9\u05d4', '\u05d5\u05d3\u05d1', '\u05d5\u05d3\u05dc',
    '\u05d5\u05d3\u05de', '\u05d5\u05d3\u05db', '\u05d5\u05d3\u05d4',
    '\u05db\u05e9\u05d1', '\u05db\u05e9\u05dc', '\u05db\u05e9\u05d4',
    '\u05d1\u05e9\u05d4', '\u05de\u05db\u05e9', '\u05d5\u05d1\u05db',
    '\u05d5\u05d1\u05dc', '\u05d5\u05de\u05d1', '\u05d5\u05de\u05d4',
    '\u05d5\u05de\u05dc', '\u05d5\u05de\u05e9', '\u05d5\u05de\u05d3',
)

# Suffixes arameens courants (emphatique -א, pluriel -ין/-ייא, possessifs...)
_AR_SUFFIXES = (
    '\u05d0', '\u05d9\u05df', '\u05d9\u05d9\u05d0', '\u05d9\u05d0',
    '\u05d5\u05ea\u05d0', '\u05d9\u05d4', '\u05d9\u05d4\u05d5',
    '\u05d9\u05d4\u05d5\u05df', '\u05d9\u05d9\u05d4\u05d5',
    '\u05d9\u05e0\u05df', '\u05d9\u05e0\u05d0', '\u05db\u05d5\u05df',
    '\u05d4\u05d5\u05df', '\u05d4\u05d0', '\u05ea\u05d0', '\u05ea\u05d9\u05d4',
)

_TO_FINAL = {
    '\u05db': '\u05da', '\u05de': '\u05dd', '\u05e0': '\u05df',
    '\u05e4': '\u05e3', '\u05e6': '\u05e5',
}
_SOFIT_CHARS = frozenset('\u05da\u05dd\u05df\u05e3\u05e5')

# Motif d'abreviation rabbinique (gershayim : רש"י, רמב"ם, קמ"ל, שו"ע, ד"ה...)
_GERSHAYIM_RE = re.compile(
    r'^[\u05d0-\u05ea]{1,6}["\u05f4][\u05d0-\u05ea]$'
)
# Motif d'abreviation avec geresh final (וכו', סי', מתני', גמ', הל', תוס'...)
_GERESH_RE = re.compile(
    r'^[\u05d0-\u05ea]{1,5}[\'\u05f3]$'
)


def _find_bin_path():
    candidates = []
    if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
        candidates.append(os.path.join(sys._MEIPASS, 'lexicon.bin'))
    here = os.path.dirname(os.path.abspath(__file__))
    candidates.append(os.path.join(here, 'lexicon.bin'))
    for p in candidates:
        if os.path.isfile(p):
            return p
    return None


def _decode_front_coded(blob):
    text = zlib.decompress(blob).decode('utf-8')
    if not text:
        return frozenset()
    out = []
    prev = ''
    for line in text.split('\n'):
        if not line:
            continue
        k = ord(line[0]) - 33
        w = prev[:k] + line[1:]
        out.append(w)
        prev = w
    return frozenset(out)


def load(bin_path=None):
    """Charge lexicon.bin en memoire (idempotent, thread-safe)."""
    global _LOADED, _FR, _HE, _AR, _EN, _HE_COMMON, _STATS
    if _LOADED and bin_path is None:
        return True
    with _LOCK:
        if _LOADED and bin_path is None:
            return True
        path = bin_path or _find_bin_path()
        if not path or not os.path.isfile(path):
            _LOADED = True
            return False
        try:
            with open(path, 'rb') as f:
                data = f.read()
            if not data.startswith(MAGIC):
                _LOADED = True
                return False
            mlen = struct.unpack('>I', data[8:12])[0]
            meta = json.loads(data[12:12 + mlen].decode('utf-8'))
            base = 12 + mlen
            secs = meta.get('sections') or {}
            loaded = {}
            for key in ('fr', 'he', 'ar', 'en', 'he_common'):
                info = secs.get(key)
                if info and len(info) >= 2:
                    off, sz = int(info[0]), int(info[1])
                    loaded[key] = _decode_front_coded(data[base + off:base + off + sz])
                else:
                    loaded[key] = frozenset()
            _FR = loaded['fr']
            _HE = loaded['he']
            _AR = loaded['ar']
            _EN = loaded['en']
            _HE_COMMON = loaded['he_common']
            _STATS = {k: len(loaded[k]) for k in ('fr', 'he', 'ar', 'en', 'he_common')}
            _LOADED = True
            return True
        except Exception:
            _LOADED = True
            return False


def warmup_async():
    """Precharge lexicon.bin en arriere-plan (utile au demarrage du guetteur)."""
    if _LOADED:
        return
    threading.Thread(target=load, daemon=True).start()


def is_loaded():
    return _LOADED and bool(_FR or _HE)


def stats():
    if not _LOADED:
        load()
    return dict(_STATS)


def fold_latin(s):
    s = s.lower().replace('\u0153', 'oe').replace('\u00e6', 'ae')
    return ''.join(
        c for c in unicodedata.normalize('NFD', s)
        if unicodedata.category(c) != 'Mn'
    )


def strip_hebrew_marks(s):
    return ''.join(
        c for c in s
        if not ('\u0591' <= c <= '\u05c7' and c not in ('\u05be', '\u05c0', '\u05c3'))
    )


def _clean_latin_token(tok):
    if not tok:
        return ''
    # Ponctuations impossibles en fin de mot latin (ex. "ecu,;" = AZERTY "קבוצת")
    if _BAD_LAT_TRAIL_RE.search(tok):
        return ''
    # Apostrophe finale isolee hors guillemets simples et hors possessif pluriel -s'
    # (ex. "hure'" = QWERTY "יורק,").
    if (tok.endswith("'") and not tok.startswith("'")
            and (len(tok) < 2 or tok[-2].lower() != 's')):
        return ''
    s = tok.lstrip(_LEAD_PUNCT).rstrip(_TRAIL_PUNCT)
    s = s.replace('\u2019', "'").replace('\u2018', "'")
    # En francais, seul "ou" avec accent grave ("où", "d'où", "jusqu'où") contient 'ù'.
    # Tout autre mot avec 'ù' (ex. "tù", "lù", "vù") est une virgule hebraique sur AZERTY.
    if '\u00f9' in s.lower() and not s.lower().endswith('o\u00f9'):
        return ''
    return s


def _is_fr_simple(w):
    return bool(w) and w in _FR


def is_french_word(tok):
    """Vrai si tok est un mot francais valide (elisions et traits d'union inclus)."""
    if not _LOADED:
        load()
    if not _FR:
        return False
    s = _clean_latin_token(tok)
    if not s:
        return False
    low = fold_latin(s)
    if '-' in low:
        parts = [p for p in low.split('-') if p]
        if not parts:
            return False
        for idx, p in enumerate(parts):
            if p == 't' and 0 < idx < len(parts) - 1:
                continue  # a-t-il, va-t-on
            if not is_french_word(p):
                return False
        return True
    if "'" in low:
        parts = low.split("'")
        if len(parts) == 2:
            left, right = parts
            if left == 'aujourd' and right == 'hui':
                return True
            if left in _FR_ELISIONS and right in _FR:
                return True
        elif len(parts) == 3 and parts[0] in _FR_ELISIONS and parts[1] in _FR_ELISIONS:
            return parts[2] in _FR
        return False
    return _is_fr_simple(low)


def is_english_word(tok):
    """Vrai si tok est un mot anglais valide (contractions et traits d'union inclus)."""
    if not _LOADED:
        load()
    if not _EN:
        return False
    s = _clean_latin_token(tok)
    if not s:
        return False
    low = fold_latin(s)
    if '-' in low:
        parts = [p for p in low.split('-') if p]
        return bool(parts) and all(is_english_word(p) for p in parts)
    if "'" in low:
        parts = low.split("'")
        if len(parts) == 2:
            left, right = parts
            if right == 't' and left in _EN_NT_STEMS:
                return True
            if right in _EN_CONTRACTION_TAILS and left in _EN:
                return True
            if left == 'let' and right == 's':
                return True
            if left == 'o' and right == 'clock':
                return True
        return False
    return low in _EN


def classify_latin(tok):
    """Rend 'both', 'fr', 'en' ou None."""
    fr = is_french_word(tok)
    en = is_english_word(tok)
    if fr and en:
        return 'both'
    if fr:
        return 'fr'
    if en:
        return 'en'
    return None


def has_invalid_hebrew_sofit(tok):
    """Vrai si un mot hebreu contient une lettre finale (ך/ם/ן/ף/ץ)
    en debut ou au milieu du mot (signal quasi certain de latin tape en hebreu).
    Exception : deux sofits consecutifs en fin de mot (ex. םף = ':' apres ם)
    sont un artefact connu de ponctuation clavier."""
    clean = strip_hebrew_marks(tok).lstrip(_HEB_STRIP_LEAD).rstrip(_HEB_STRIP_TRAIL)
    if not clean:
        return False
    he_chars = [ch for ch in clean if '\u05d0' <= ch <= '\u05ea']
    if not he_chars:
        return False
    n = len(he_chars)
    for i, ch in enumerate(he_chars):
        if ch in _SOFIT_CHARS and i < n - 1:
            # Artefact de ponctuation clavier : ':' -> 'ף' juste apres un sofit final
            if i == n - 2 and he_chars[n - 1] in _SOFIT_CHARS:
                continue
            return True
    if n == 1 and he_chars[0] in _SOFIT_CHARS:
        return True
    return False


def _he_stem_match(w, allow_final_norm=False):
    if len(w) < 2:
        return False
    if w in _HE or w in _AR:
        return True
    # Artefact clavier ':' -> 'ף' en fin de mot se terminant deja par une sofit (ex. "בנייניםף")
    if (len(w) >= 3 and w[-1] == '\u05e3' and w[-2] in _SOFIT_CHARS
            and (w[:-1] in _HE or w[:-1] in _AR)):
        return True
    # Normaliser la derniere lettre en forme finale uniquement pour un radical
    # issu d'un decoupage de suffixe arameen (ex. מלכא -> מלכ -> מלך), jamais
    # sur un mot entier (evite jsp -> חדפ, jpp -> חפפ, brb -> נרנ).
    if allow_final_norm:
        last = w[-1]
        if last in _TO_FINAL:
            wf = w[:-1] + _TO_FINAL[last]
            if wf in _HE or wf in _AR:
                return True
    return False


def _is_hebrew_geresh_translit(s):
    """Vrai si s est une translitteration hebraique valide avec geresh
    (ג', ז', צ', ץ', ת', ד' — ex. ג'ון, סטרג'ס, פאצ'ינו, מסצ'וסטס, טאץ')."""
    norm = s.replace('\u05f3', "'")
    if "'" not in norm or norm.startswith("'"):
        return False
    letters = []
    for idx, ch in enumerate(norm):
        if ch == "'":
            if idx == 0 or norm[idx - 1] not in _HEB_GERESH_HOST:
                return False
            if idx + 1 < len(norm) and norm[idx + 1] == "'":
                return False
        elif '\u05d0' <= ch <= '\u05ea':
            letters.append(ch)
        else:
            return False
    if len(letters) < 3:
        return False
    joined = ''.join(letters)
    if _he_stem_match(joined):
        return True
    return any(ch in _HEB_VOWEL_MATRES for ch in letters)


def is_rabbinic_abbrev(tok):
    """Vrai si tok est une abreviation rabbinique (רש"י, רמב"ם, קמ"ל, וכו'...)."""
    if not _LOADED:
        load()
    s = strip_hebrew_marks(tok or '').lstrip(_HEB_STRIP_LEAD).rstrip(_HEB_STRIP_TRAIL)
    if not s:
        return False
    norm = s.replace('\u05f4', '"').replace('\u05f3', "'")
    if norm in _AR:
        return True
    # Prefixe grammatical devant une abreviation connue (ex. ורש"י, ברמב"ם, דקמ"ל)
    if len(norm) >= 4 and norm[0] in '\u05d5\u05d4\u05d1\u05db\u05dc\u05de\u05e9\u05d3':
        if norm[1:] in _AR:
            return True
        if len(norm) >= 5 and norm[1] in '\u05d4\u05d1\u05db\u05dc\u05de\u05e9\u05d3':
            if norm[2:] in _AR:
                return True
    if _GERSHAYIM_RE.match(norm):
        # Aucune lettre sofit avant les guillemets
        before_q = norm.split('"')[0]
        if not any(ch in _SOFIT_CHARS for ch in before_q):
            return True
    if _GERESH_RE.match(norm) and norm in _AR:
        return True
    return False


def is_hebrew_word(tok):
    """Vrai si tok est un mot hebreu, arameen, biblique, talmudique ou rabbinique valide."""
    if not _LOADED:
        load()
    if not _HE and not _AR:
        return False
    if not tok:
        return False
    if has_invalid_hebrew_sofit(tok):
        return False
    s = strip_hebrew_marks(tok).lstrip(_HEB_STRIP_LEAD).rstrip(_HEB_STRIP_TRAIL)
    if not s:
        return False
    # Prefixe grammatical hebreu + nombre/heure (ex. ב-1979, ב-22, ב-10:30, ל-100)
    if _HEB_PREFIX_NUM_RE.match(s):
        return True
    # Trait d'union biblique (maqaf \u05be) ou tiret
    if '\u05be' in s or '-' in s:
        parts = [p for p in re.split(r'[\u05be-]', s) if p]
        return bool(parts) and all(is_hebrew_word(p) for p in parts)
    if '"' in s or '\u05f4' in s or "'" in s or '\u05f3' in s:
        if is_rabbinic_abbrev(s):
            return True
        if _is_hebrew_geresh_translit(s):
            return True
        # Retirer guillemets/apostrophes exterieurs eventuels
        s = s.strip('"\'\u05f3\u05f4')
        if not s:
            return False
    if not all('\u05d0' <= ch <= '\u05ea' for ch in s):
        return False
    if _he_stem_match(s):
        return True
    # 1. Decoupage des prefixes hebreux/arameens (ו/ה/ב/כ/ל/מ/ש/ד et combinaisons)
    for pref in _HE_PREFIXES:
        if len(s) > len(pref) + 1 and s.startswith(pref):
            rest = s[len(pref):]
            if _he_stem_match(rest):
                return True
    # 2. Decoupage des suffixes arameens (-א, -ין, -ייא, -ותא, -יה, -יהו...)
    for suf in _AR_SUFFIXES:
        if len(s) > len(suf) + 1 and s.endswith(suf):
            stem = s[:-len(suf)]
            if _he_stem_match(stem, allow_final_norm=True):
                return True
            for pref in _HE_PREFIXES[:15]:
                if len(stem) > len(pref) + 1 and stem.startswith(pref):
                    if _he_stem_match(stem[len(pref):], allow_final_norm=True):
                        return True
    return False


def is_common_hebrew(tok):
    """Vrai si tok appartient aux mots hebreux tres frequents (departage AZ/QW)."""
    if not _LOADED:
        load()
    if not _HE_COMMON or not tok:
        return False
    s = strip_hebrew_marks(tok).lstrip(_HEB_STRIP_LEAD).rstrip(_HEB_STRIP_TRAIL)
    if not s:
        return False
    if s in _HE_COMMON:
        return True
    for pref in _HE_PREFIXES[:8]:
        if len(s) > len(pref) + 1 and s.startswith(pref) and s[len(pref):] in _HE_COMMON:
            return True
    return False


def is_aramaic_or_rabbinic(tok):
    """Vrai si tok releve specifiquement du lexique arameen/talmudique/rabbinique."""
    if not _LOADED:
        load()
    if is_rabbinic_abbrev(tok):
        return True
    s = strip_hebrew_marks(tok or '').lstrip(_HEB_STRIP_LEAD).rstrip(_HEB_STRIP_TRAIL)
    if not s:
        return False
    if s in _AR:
        return True
    for pref in _HE_PREFIXES[:15]:
        if len(s) > len(pref) + 1 and s.startswith(pref) and s[len(pref):] in _AR:
            return True
    return False
