# -*- coding: utf-8 -*-
r"""Moteur de detection et conversion intelligente par programmation dynamique (Viterbi).

Analyse un texte complet sans selection prealable :
  1. S'appuie sur le dictionnaire hors ligne Francais / Hebreu / Arameen-Rabbinique /
     Anglais (lexicon.py) combine aux modeles trigrammes (paste_watch.py).
  2. Segmente exactement les passages bien ecrits et les passages mal tapes par
     Viterbi sur l'ensemble des jetons — y compris au sein d'une meme ecriture
     (ex. hebreu authentique suivi de francais tape sur clavier hebreu, ou
     francais valide suivi d'hebreu/QWERTY mal tape, ou [bon]+[mauvais]+[bon]).
  3. Reconnait les erreurs QWERTY <-> AZERTY (courtes, longues, majuscules,
     apostrophes '4' -> "'", apostrophe deja presente j'qi -> j'ai, ponctuation
     collee ';'/','), tout en preservant les mots valides (QWERTY, AZERTY, rashi...).
  4. Protege integralement l'hebreu biblique (avec/sans niqqud et maqaf),
     l'arameen talmudique, les abreviations rabbiniques (רש"י, קמ"ל, שו"ע, וכו'),
     les URL, adresses e-mail, chemins, code et espaces/retours a la ligne.

Importable sous Linux et Windows (aucune dependance externe).
"""
import re

import lang_packs
import lexicon
import paste_watch

_TOKEN_RE = re.compile(r'\S+')
_HEB_RE = re.compile(r'[\u0590-\u05ff]')
_NIQQUD_RE = re.compile(r'[\u0591-\u05bd\u05bf\u05c1-\u05c2\u05c4-\u05c7]')
_LAT_LETTER_RE = re.compile(
    r'[A-Za-z\u00e0-\u00ff\u0152\u0153\u0178]'
)
_URL_OR_PATH_RE = re.compile(
    r'^(?:https?://|www\.|[A-Za-z]:\\|\\\\|/[A-Za-z0-9_.-]+/)'
    r'|[\w.+-]+@[\w-]+\.[\w.-]+',
    re.I,
)
_CODE_SYM_RE = re.compile(r'[@\\>{}[\]|~^=$`#]')
# Ponctuation collee a des lettres (ex. ";onde", "co;;ent", ",y", "nq,e")
_GLUED_PUNCT_RE = re.compile(
    r'(?:^|(?<=\s))[;,](?=[A-Za-z])'
    r'|(?<=[A-Za-z])[;,](?=[A-Za-z])'
)
# Chiffre clavier AZERTY/QWERTY colle entre des lettres (ex. "AU4IL", "C4EST", "d2j0", "tr7s", "frqn9qis")
_INNER_DIGIT_RE = re.compile(r'(?<=[A-Za-z])[024679](?=[A-Za-z])')
# Chiffre AZERTY en fin de mot court (ex. "d2j0")
_TRAIL_AZ_DIGIT_RE = re.compile(r'^[A-Za-z]*[2679][A-Za-z]+[0279]$')
_BOUNDARY_PUNCT_RE = re.compile(r'[.,;:!?\-\u2013\u2014()"\'\u00ab\u00bb]$')

# Tables de permutation lettres-seules (preserve 'm'/'M' et apostrophe pour
# les fautes partielles ou clavier Mac ex. "t'qime" -> "t'aime", "qmi" -> "ami").
_QW_TO_AZ_LETTERS = {
    'q': 'a', 'Q': 'A', 'a': 'q', 'A': 'Q',
    'w': 'z', 'W': 'Z', 'z': 'w', 'Z': 'W',
    '4': "'", '2': '\u00e9', '7': '\u00e8', '9': '\u00e7',
    '0': '\u00e0', '6': '-',
}
_AZ_TO_QW_LETTERS = {
    'a': 'q', 'A': 'Q', 'q': 'a', 'Q': 'A',
    'z': 'w', 'Z': 'W', 'w': 'z', 'W': 'Z',
}

_EDGE_LEAD_PUNCT = '([{"\u00ab\u201c\u201e'
_EDGE_TRAIL_PUNCT_AZ = '.,!?)]}"\u00bb\u201d'
_EDGE_TRAIL_PUNCT_QW = '.!?)]}"\u00bb\u201d'

# Caracteres rangee chiffres AZERTY (sans Shift) + chiffres ASCII
_AZ_DIGIT_ROW = frozenset('&\u00e9"\'(-\u00e8_\u00e7\u00e00123456789')
# Prefixes grammaticaux hebreux autorises devant un nom/marque latine (ex. ב-WhatsApp, וב-Google)
_HEB_BRAND_PREFIX_RE = re.compile(r'^([a-z,;:.]{1,3})([-)])([A-Za-z][A-Za-z0-9._-]*)$')
_HEB_VALID_BRAND_PREFS = frozenset((
    '\u05d1', '\u05dc', '\u05de', '\u05db', '\u05e9', '\u05d4', '\u05d5',
    '\u05d5\u05d1', '\u05d5\u05dc', '\u05d5\u05de', '\u05d5\u05db',
    '\u05d5\u05e9', '\u05d5\u05d4', '\u05e9\u05d1', '\u05e9\u05dc',
    '\u05e9\u05de', '\u05e9\u05d4', '\u05db\u05e9', '\u05dc\u05d4',
    '\u05d1\u05d4', '\u05de\u05d4', '\u05d5\u05db\u05e9', '\u05db\u05e9\u05d4',
    '\u05d5\u05d1\u05d4', '\u05d5\u05dc\u05d4', '\u05d5\u05de\u05d4',
))
_ALL_CAPS_ACRONYM_RE = re.compile(
    r'^[([{"\u00ab\u201c]?[A-Z]{2,6}[.,;:!?)\]}"\u00bb\u201d]?$'
)
_PAREN_SYMBOL_RE = re.compile(
    r'^\([A-Z][A-Za-z]{0,4}\)[.,;:!?]?$'
)
_SINGLE_HEB_GEMATRIA_RE = re.compile(r'^[\u05d0-\u05ea][,)\']?$')

# Poids Viterbi calibres (dictionnaire + trigrammes + structure)
TRANS_BASE = 2.6
TRANS_BOUNDARY = 1.7
START_CONV_PENALTY = 0.5
LAYOUT_TIE_BONUS = 0.25


def _score_lang_one(models, lang, text):
    tbl = models['latin'].get(lang)
    if tbl is None:
        return None
    return paste_watch._score(
        tbl, models['alpha'], models['scale'], models['offset'],
        text, paste_watch.normalize_latin, models.get('order', 2),
        models.get('alpha_idx'))


def _score_latin_best(models, text, packs=None):
    best = paste_watch.score_latin(models, text)
    if packs:
        for p in packs.values():
            if p.get('script') == 'latin':
                sc = lang_packs.score_pack_text(p, text)
                if sc is not None and (best is None or sc > best):
                    best = sc
    return best


def _tokenize(text):
    """Decoupe en liste de (prefix_ws, token, start_idx, end_idx) + trailing_ws."""
    tokens = []
    pos = 0
    for m in _TOKEN_RE.finditer(text):
        tokens.append((text[pos:m.start()], m.group(0), m.start(), m.end()))
        pos = m.end()
    return tokens, text[pos:]


def _join_tokens(tokens, start, end):
    if start >= end:
        return ''
    parts = [tokens[start][1]]
    for i in range(start + 1, end):
        parts.append(tokens[i][0])
        parts.append(tokens[i][1])
    return ''.join(parts)


def _count_letters(text):
    return sum(1 for ch in text if ch.isalpha())


def _token_script(tok, packs):
    """Classe un jeton : 'skip', 'he', 'lat', 'pack:<id>', ou 'neutral'."""
    if _URL_OR_PATH_RE.search(tok):
        return 'skip'
    if _CODE_SYM_RE.search(tok):
        return 'skip'
    # '<' seul ou balise HTML (<tag>) = code, mais "libre<" / "enfin<<<m" = '.' AZERTY->QWERTY
    if '<' in tok and not re.search(r'[A-Za-z]<+[mM.,!?]?$', tok):
        return 'skip'
    if _HEB_RE.search(tok):
        lat_chars = [ch for ch in tok
                     if ch.isalpha() and not ('\u0590' <= ch <= '\u05ff')]
        # Cas Windows Shift+lettre sur clavier hebreu (ex. "Bםמחםור" = "Bonjour")
        if not lat_chars or all('A' <= ch <= 'Z' for ch in lat_chars):
            return 'he'
        return 'skip'
    if packs:
        for pid, p in packs.items():
            sre = p.get('script_re')
            if sre and sre.search(tok):
                return 'pack:' + pid
    if _LAT_LETTER_RE.search(tok):
        return 'lat'
    return 'neutral'


def _split_edges(tok, trail_chars):
    lead = ''
    i = 0
    while i < len(tok) and tok[i] in _EDGE_LEAD_PUNCT:
        lead += tok[i]
        i += 1
    j = len(tok)
    trail = ''
    while j > i and tok[j - 1] in trail_chars:
        trail = tok[j - 1] + trail
        j -= 1
    return lead, tok[i:j], trail


def smart_latin_convert_token(tok, direction, fix_mod):
    """Convertit intelligemment un jeton QWERTY <-> AZERTY.

    - Preserve les ponctuations d'extremite naturelles (.,!? en toAz).
    - Preserve une apostrophe deja valide entre deux lettres (j'qi -> j'ai,
      au lieu de j\u00f9ai).
    - Mappe les chiffres internes AZERTY (AU4IL -> QU'IL, C4EST -> C'EST,
      d2j0 -> d\u00e9j\u00e0, frqn9qis -> fran\u00e7ais).
    - Gere aussi les fautes partielles ou clavier hybride conservant 'm'
      (ex. "t'qime" -> "t'aime", "qmi" -> "ami").
    """
    if direction == 'toAz':
        lead, core, trail = _split_edges(tok, _EDGE_TRAIL_PUNCT_AZ)
        if not core:
            return tok
        tbl = fix_mod.LATIN_MAPS['toAz']
        out = []
        n = len(core)
        for idx, ch in enumerate(core):
            if ch in ("'", '\u2019') and 0 < idx < n - 1 \
                    and core[idx - 1].isalpha() and core[idx + 1].isalpha():
                out.append("'")
            else:
                out.append(tbl.get(ch, ch))
        cand = lead + ''.join(out) + trail
        if lexicon.is_french_word(cand):
            return cand
        # Variante conservant m/M si la conversion brute casse un mot partiel (ex. t'qime)
        if ('m' in core or 'M' in core) and ';' not in core and ':' not in core:
            alt_chars = []
            for idx, ch in enumerate(core):
                if ch in ("'", '\u2019'):
                    alt_chars.append("'")
                else:
                    alt_chars.append(_QW_TO_AZ_LETTERS.get(ch, ch))
            alt = lead + ''.join(alt_chars) + trail
            if alt != tok and lexicon.is_french_word(alt):
                return alt
        return cand

    # direction == 'toQw' (anglais tape sur AZERTY)
    lead, core, trail = _split_edges(tok, _EDGE_TRAIL_PUNCT_QW)
    if not core:
        return tok
    tbl = fix_mod.LATIN_MAPS['toQw']
    # Essayer d'abord en gardant une eventuelle virgule finale comme lettre 'm' (ex. fro, -> from)
    out = []
    n = len(core)
    for idx, ch in enumerate(core):
        if ch in ("'", '\u2019') and 0 < idx < n - 1 \
                and core[idx - 1].isalpha() and core[idx + 1].isalpha():
            out.append("'")
        else:
            out.append(tbl.get(ch, ch))
    cand = lead + ''.join(out) + trail
    if lexicon.is_english_word(cand):
        return cand
    # Si la virgule finale etait une vraie ponctuation (ex. "zhqt," -> "what,")
    if core.endswith(','):
        c2 = ''.join(
            ("'" if (ch in ("'", '\u2019') and 0 < idx < len(core) - 2
                     and core[idx - 1].isalpha() and core[idx + 1].isalpha())
             else tbl.get(ch, ch))
            for idx, ch in enumerate(core[:-1])
        )
        cand2 = lead + c2 + ',' + trail
        if lexicon.is_english_word(cand2):
            return cand2
        cand = cand2
    # Variante conservant m/M si la conversion brute casse un mot partiel (ex. nqme -> name)
    if ('m' in core or 'M' in core) and ',' not in core and '?' not in core:
        alt = lead + ''.join(_AZ_TO_QW_LETTERS.get(ch, ch) for ch in core) + trail
        if alt != tok and lexicon.is_english_word(alt):
            return alt
    return cand


def _is_brand_right(word):
    """Vrai si word est une marque/nom propre/acronyme latin (WhatsApp, Google, iOS, PDF)."""
    if not word:
        return False
    if word[0].isupper():
        return True
    return any(ch.isupper() for ch in word)


def smart_hebrew_convert_token(tok, layout, fix_mod, uppercase_ratio=0.0):
    """Convertit un jeton Latin -> Hebreu avec fidelite contextuelle de la ponctuation.

    - QWERTY : ':' (Shift+';') reste ':', '?' (Shift+'/') reste '?', '.' apres
      chiffre (ex. "2024.") reste '.' au lieu de devenir 'ף'/'.'/'ץ'.
    - AZERTY : 'M' apres minuscules/chiffres (ex. ";rduoM", "c)&àM\"à") devient ':',
      'à' en tete devant lettres devient '(' (ex. "àbuks" -> "(נולד"),
      'ç' en fin apres lettres/'?' devient ')' (ex. "stchç" -> "דאבי)",
      "tkuvho?ç!" -> "אלוהים?)."), '?' apres mot hebreu valide/sofit reste '?'.
    - Prefixe hebreu + tiret + marque latine (ex. "c-WhatsApp" -> "ב-WhatsApp",
      "uc-Google" -> "וב-Google", "v-PDF" -> "ה-PDF").
    """
    if not tok:
        return tok

    # 1. Prefixe hebreu + tiret + marque/nom propre/acronyme latin (hors Verr. Maj)
    if uppercase_ratio <= 0.6:
        m = _HEB_BRAND_PREFIX_RE.match(tok)
        if m:
            pref_raw, sep, right = m.group(1), m.group(2), m.group(3)
            if (sep == '-' or (layout == 'azerty' and sep == ')')) and _is_brand_right(right):
                he_pref = paste_watch.convert_for_layout(pref_raw, layout, 'toHe', fix_mod)
                if he_pref in _HEB_VALID_BRAND_PREFS:
                    return he_pref + '-' + right

    # 2. QWERTY -> Hebreu : preserver ':' (Shift+';'), '?' (Shift+'/') et '.' apres chiffre
    if layout == 'qwerty':
        raw = paste_watch.convert_for_layout(tok, 'qwerty', 'toHe', fix_mod)
        if ':' not in tok and '?' not in tok and '.' not in tok:
            return raw
        # Conversion caractere par caractere sur la table QWERTY -> HE avec garde-fous
        table = fix_mod.MAPS['qwerty'][0]
        out = []
        n = len(tok)
        for i, ch in enumerate(tok):
            if ch == ':':
                out.append(':')
            elif ch == '?':
                out.append('?')
            elif ch == '.' and i > 0 and tok[i - 1].isdigit():
                out.append('.')
            else:
                out.append(table.get(ch, ch))
        return ''.join(out)

    # 3. AZERTY -> Hebreu
    raw = paste_watch.convert_for_layout(tok, 'azerty', 'toHe', fix_mod)
    if uppercase_ratio > 0.6:
        return raw

    has_special = ('M' in tok or '\u00e0' in tok or '\u00e7' in tok or '?' in tok)
    if not has_special:
        return raw

    table = fix_mod.MAPS['azerty'][0]
    n = len(tok)
    has_lower_or_dig = any(
        ('a' <= ch <= 'z') or ch in _AZ_DIGIT_ROW or ch in ';,:!'
        for ch in tok
    )

    # Determiner quelles positions speciales garder comme ponctuation
    # a) 'à' en tete devant lettre (non chiffre AZERTY) -> '('
    lead_open = (
        tok[0] == '\u00e0' and n >= 2
        and tok[1] not in _AZ_DIGIT_ROW
    )
    # b) 'ç' en fin (ou juste avant '!'/'.'/'%'/'"'/'ù') apres lettre ou '?' -> ')'
    trail_close_idx = -1
    k = n - 1
    while k >= 0 and tok[k] in '!.%"\u00f9':
        k -= 1
    if k >= 1 and tok[k] == '\u00e7' and tok[k - 1] not in _AZ_DIGIT_ROW:
        trail_close_idx = k

    # c) '?' juste avant la fin / ')' / '!' : tester si le prefixe est deja hebreu/sofit
    qmark_idx = -1
    qpos = trail_close_idx - 1 if trail_close_idx >= 1 else k
    if qpos >= 1 and tok[qpos] == '?':
        before_raw = paste_watch.convert_for_layout(tok[:qpos], 'azerty', 'toHe', fix_mod)
        if before_raw:
            last_he = before_raw[-1]
            if last_he in lexicon._SOFIT_CHARS or lexicon.is_hebrew_word(before_raw):
                qmark_idx = qpos

    out = []
    for i, ch in enumerate(tok):
        if i == 0 and lead_open:
            out.append('(')
        elif i == trail_close_idx:
            out.append(')')
        elif i == qmark_idx:
            out.append('?')
        elif ch == 'M' and has_lower_or_dig:
            out.append(':')
        else:
            out.append(table.get(ch, ch))
    return ''.join(out)


def _is_hebrew_brand_token(cand):
    """Vrai si cand resulte de prefixe hebreu + '-' + marque latine (ex. ב-WhatsApp)."""
    if '-' not in cand:
        return False
    left, right = cand.split('-', 1)
    return left in _HEB_VALID_BRAND_PREFS and _is_brand_right(right)


def _convert_token_state(tok, state, fix_mod, packs, uppercase_ratio=0.0):
    if state == 'keep':
        return tok
    if state == 'az_to_he':
        return smart_hebrew_convert_token(tok, 'azerty', fix_mod, uppercase_ratio)
    if state == 'qw_to_he':
        return smart_hebrew_convert_token(tok, 'qwerty', fix_mod, uppercase_ratio)
    if state == 'he_to_az':
        cand = paste_watch.convert_for_layout(tok, 'azerty', 'toFr', fix_mod)
        # Si le jeton se terminait par une vraie virgule ',' (mappee en 'u accent grave'),
        # la preserver des qu'elle casse un mot francais valide (ex. "ףםמגק," -> "monde,").
        if tok.endswith(',') and not lexicon.is_french_word(cand):
            alt = paste_watch.convert_for_layout(tok[:-1], 'azerty', 'toFr', fix_mod) + ','
            if lexicon.classify_latin(alt) is not None:
                cand = alt
        # En AZERTY, '.' et ';' partagent la touche 'ת' : un ';' ou ';;;' colle en fin
        # de mot francais valide (ex. "libre;", "enfin;;;,") est un point / points de suspension.
        m_semi = re.search(r'(;+)(,?)$', cand)
        if m_semi and len(cand) > len(m_semi.group(0)):
            stem = cand[:m_semi.start()]
            if stem and stem[-1].isalpha():
                cand = stem + ('.' * len(m_semi.group(1))) + m_semi.group(2)
        return cand
    if state == 'he_to_qw':
        cand = paste_watch.convert_for_layout(tok, 'qwerty', 'toFr', fix_mod)
        if tok.endswith(',') and lexicon.classify_latin(cand) is None:
            alt = paste_watch.convert_for_layout(tok[:-1], 'qwerty', 'toFr', fix_mod) + ','
            if lexicon.classify_latin(alt) is not None:
                return alt
        return cand
    if state == 'qw_to_az':
        return smart_latin_convert_token(tok, 'toAz', fix_mod)
    if state == 'az_to_qw':
        return smart_latin_convert_token(tok, 'toQw', fix_mod)
    if packs and ':to_pack:' in state:
        lay, _tag, pid = state.split(':')
        return lang_packs.convert_with_pack(tok, packs[pid], 'toLang', lay)
    if packs and ':from_pack:' in state:
        lay, _tag, pid = state.split(':')
        return lang_packs.convert_with_pack(tok, packs[pid], 'fromLang', lay)
    return tok


def _has_inverted_hebrew_parens(tok):
    """Vrai si des parentheses sont inversees autour d'hebreu (ex. ')בו(ת' issu de '(Cu),')."""
    if '(' not in tok and ')' not in tok:
        return False
    first_he = -1
    last_he = -1
    for idx, ch in enumerate(tok):
        if '\u05d0' <= ch <= '\u05ea':
            if first_he < 0:
                first_he = idx
            last_he = idx
    if first_he < 0:
        return False
    for idx, ch in enumerate(tok):
        if ch == ')' and idx < first_he:
            return True
        if ch == '(' and idx > first_he:
            return True
    return False


def _structural_penalty(tok, target_script, orig_tok=None):
    pen = 0.0
    if target_script == 'he':
        if _is_hebrew_brand_token(tok):
            return 0.0
        if lexicon.has_invalid_hebrew_sofit(tok):
            pen -= 8.0
        if _has_inverted_hebrew_parens(tok):
            pen -= 6.5
        if '/' in tok:
            pen -= 6.5
        if _CODE_SYM_RE.search(tok):
            pen -= 6.0
        # Melange latin minuscule dans un mot cense etre hebreu
        if any('a' <= ch <= 'z' for ch in tok):
            pen -= 5.0
        # Si une lettre latine ASCII source (ex. 'w' QWERTY -> "'") a produit une
        # apostrophe attachee en tete d'hebreu (ex. "wxcv" -> "'סבה"), penaliser.
        if orig_tok and tok.startswith("'") and orig_tok[0].isascii() and orig_tok[0].isalpha():
            pen -= 6.0
    elif target_script == 'lat':
        if _HEB_RE.search(tok):
            pen -= 7.0
        if _GLUED_PUNCT_RE.search(tok):
            pen -= 4.5
        if _INNER_DIGIT_RE.search(tok) or _TRAIL_AZ_DIGIT_RE.match(tok):
            pen -= 3.8
        if _CODE_SYM_RE.search(tok):
            pen -= 6.0
    return pen


def _is_proper_noun_shape(tok):
    clean = tok.strip(_EDGE_LEAD_PUNCT + _EDGE_TRAIL_PUNCT_AZ + ";:'")
    if len(clean) < 2:
        return False
    letters = [ch for ch in clean if ch.isalpha()]
    if len(letters) < 2 or len(letters) != len(clean):
        return False
    # Majuscule initiale + minuscules (Paris, Mimran, Berklee) ou camelCase (iOS, macOS)
    if letters[0].isupper() and all(ch.islower() for ch in letters[1:]):
        return True
    if any(ch.islower() for ch in letters) and sum(1 for ch in letters if ch.isupper()) >= 2:
        return True
    return False


def _is_protected_latin_shape(tok, uppercase_ratio):
    """Vrai si tok est un nom propre, un symbole chimique/court entre parentheses
    (Cu), (Ag), ou un acronyme majuscule (PDF, USB, IFK) dans un texte non Verr. Maj."""
    if uppercase_ratio > 0.6:
        return False
    if _PAREN_SYMBOL_RE.match(tok):
        return True
    if _ALL_CAPS_ACRONYM_RE.match(tok):
        return True
    return _is_proper_noun_shape(tok)


def _ngram_contrib(models, text, target_script, lang_hint=None, packs=None):
    n_let = _count_letters(text)
    if n_let < 2:
        return 0.0
    if target_script == 'he':
        sc = paste_watch.score_hebrew(models, text)
        center = -4.0
    elif target_script == 'lat':
        if lang_hint in ('fr', 'en'):
            sc = _score_lang_one(models, lang_hint, text)
        else:
            sc = _score_latin_best(models, text, packs)
        center = -3.8
    elif target_script.startswith('pack:') and packs:
        pid = target_script[5:]
        pk = packs.get(pid)
        sc = lang_packs.score_pack_text(pk, text) if pk else None
        center = -3.6
    else:
        sc = None
        center = -3.8
    if sc is None:
        return 0.0
    val = (sc - center) * min(n_let, 8) * 0.45
    return max(-6.5, min(6.5, val))


def _state_meta(state, packs):
    if state == 'az_to_he':
        return {'kind': 'azerty_to_he', 'layout': 'azerty', 'direction': 'toHe',
                'label': 'AZERTY \u2192 H\u00e9breu', 'target': 'he'}
    if state == 'qw_to_he':
        return {'kind': 'qwerty_to_he', 'layout': 'qwerty', 'direction': 'toHe',
                'label': 'QWERTY \u2192 H\u00e9breu', 'target': 'he'}
    if state == 'he_to_az':
        return {'kind': 'he_to_azerty', 'layout': 'azerty', 'direction': 'toFr',
                'label': 'H\u00e9breu \u2192 AZERTY', 'target': 'lat'}
    if state == 'he_to_qw':
        return {'kind': 'he_to_qwerty', 'layout': 'qwerty', 'direction': 'toFr',
                'label': 'H\u00e9breu \u2192 QWERTY', 'target': 'lat'}
    if state == 'qw_to_az':
        return {'kind': 'latin_toAz', 'layout': 'azerty', 'direction': 'toAz',
                'label': 'QWERTY \u2192 AZERTY', 'target': 'lat'}
    if state == 'az_to_qw':
        return {'kind': 'latin_toQw', 'layout': 'qwerty', 'direction': 'toQw',
                'label': 'AZERTY \u2192 QWERTY', 'target': 'lat'}
    if packs and ':to_pack:' in state:
        lay, _tag, pid = state.split(':')
        name = packs[pid].get('name', {}).get('fr', pid.upper())
        return {'kind': '%s_to_%s' % (lay, pid), 'layout': lay,
                'direction': 'toPack', 'pack_id': pid,
                'label': '%s \u2192 %s' % ('AZERTY' if lay == 'azerty' else 'QWERTY', name),
                'target': 'pack:' + pid}
    if packs and ':from_pack:' in state:
        lay, _tag, pid = state.split(':')
        name = packs[pid].get('name', {}).get('fr', pid.upper())
        return {'kind': '%s_to_%s' % (pid, lay), 'layout': lay,
                'direction': 'fromPack', 'pack_id': pid,
                'label': '%s \u2192 %s' % (name, 'AZERTY' if lay == 'azerty' else 'QWERTY'),
                'target': 'lat'}
    return {'kind': 'keep', 'layout': None, 'direction': 'keep', 'label': '', 'target': 'keep'}


def _is_valid_in_target(cand, state):
    if state in ('az_to_he', 'qw_to_he'):
        if _is_hebrew_brand_token(cand):
            return True
        return lexicon.is_hebrew_word(cand)
    if state == 'qw_to_az':
        return lexicon.is_french_word(cand)
    if state == 'az_to_qw':
        return lexicon.is_english_word(cand)
    if state in ('he_to_az', 'he_to_qw') or ':from_pack:' in state:
        return lexicon.classify_latin(cand) is not None
    return False


def _token_keep_info(tok, script, models, packs, uppercase_ratio=0.0):
    """Retourne (keep_score, orig_is_dict_valid)."""
    if script in ('skip', 'neutral'):
        return 10.0, False
    n_let = _count_letters(tok)
    if script == 'he':
        if lexicon.is_hebrew_word(tok):
            sc = 5.5 + 0.55 * min(n_let, 8)
            if lexicon.is_aramaic_or_rabbinic(tok) or _NIQQUD_RE.search(tok):
                sc += 1.8
            return sc, True
        pen = _structural_penalty(tok, 'he')
        ng = _ngram_contrib(models, tok, 'he')
        # Un mot hebreu vocalise sans sofit fautif est presque surement authentique
        if _NIQQUD_RE.search(tok) and pen == 0.0:
            return 4.5 + ng, True
        return -1.8 + ng + pen, False
    if script == 'lat':
        lat_cls = lexicon.classify_latin(tok)
        pen = _structural_penalty(tok, 'lat')
        if lat_cls is not None and pen == 0.0:
            low = tok.lower()
            no_vowel_3 = (n_let == 3 and tok.islower()
                          and not any(v in low for v in 'aeiouy'))
            if no_vowel_3:
                return 2.2, True
            sc = 5.5 + 0.55 * min(n_let, 8)
            if _is_protected_latin_shape(tok, uppercase_ratio):
                sc += 0.8
            return sc, True
        ng = _ngram_contrib(models, tok, 'lat', packs=packs)
        if uppercase_ratio <= 0.6 and pen == 0.0:
            if _PAREN_SYMBOL_RE.match(tok) or _ALL_CAPS_ACRONYM_RE.match(tok):
                return 4.2, False
            if _is_proper_noun_shape(tok):
                raw_sc = _score_latin_best(models, tok, packs)
                if raw_sc is not None and raw_sc >= -3.6:
                    return 1.8 + ng, False
        return -1.8 + ng + pen, False
    if script.startswith('pack:') and packs:
        pid = script[5:]
        pk = packs.get(pid)
        sc = lang_packs.score_pack_text(pk, tok) if pk else None
        if sc is not None and sc >= -3.6:
            return 4.0 + 0.45 * min(n_let, 8), True
        ng = _ngram_contrib(models, tok, script, packs=packs)
        return -1.2 + ng, False
    return 0.0, False


def _token_state_emission(tok, script, state, keep_sc, orig_valid, models,
                          fix_mod, eff_layout, packs, uppercase_ratio=0.0):
    """Calcule (score_emission, texte_converti, cand_is_valid) pour un etat."""
    if state == 'keep':
        return keep_sc, tok, orig_valid
    # Les jetons neutres (nombres 1957, 2014, 11, tirets) traversent tout etat
    # sans changement et sans casser la continuite Viterbi.
    # Exception AZERTY : '/' isole dans une phrase he_to_az correspond a la lettre 'a'.
    if script == 'neutral':
        if state == 'he_to_az' and tok == '/':
            return 6.0, 'a', True
        return keep_sc, tok, False
    if script == 'skip':
        return -1e9, tok, False

    # Compatibilite script -> etat
    if state in ('az_to_he', 'qw_to_he', 'qw_to_az', 'az_to_qw') or ':to_pack:' in state:
        if script != 'lat':
            return -1e9, tok, False
    elif state in ('he_to_az', 'he_to_qw'):
        if script != 'he':
            return -1e9, tok, False
    elif ':from_pack:' in state:
        pid = state.split(':')[2]
        if script != 'pack:' + pid:
            return -1e9, tok, False

    cand = _convert_token_state(tok, state, fix_mod, packs, uppercase_ratio)
    n_let_orig = _count_letters(tok)
    n_let_cand = _count_letters(cand)

    # Cas cle : mot invariant en QWERTY <-> AZERTY (ex. "JE", "VEUX", "DETECTE", "LE")
    if state in ('qw_to_az', 'az_to_qw') and cand == tok:
        target_ok = (lexicon.is_french_word(tok) if state == 'qw_to_az'
                     else lexicon.is_english_word(tok))
        if target_ok:
            return keep_sc, tok, True
        return keep_sc - 0.15, tok, orig_valid

    if cand == tok or not cand.strip():
        return -1e9, tok, False

    # Bonus de departage pour la disposition active (deduite du document ou par defaut)
    tie = 0.0
    if state in ('az_to_he', 'he_to_az') and eff_layout == 'azerty':
        tie = LAYOUT_TIE_BONUS
    elif state in ('qw_to_he', 'he_to_qw') and eff_layout == 'qwerty':
        tie = LAYOUT_TIE_BONUS

    # Etats packs optionnels
    if ':to_pack:' in state:
        pid = state.split(':')[2]
        pk = packs[pid]
        if pk.get('script') == 'latin':
            changed_l = sum(1 for a, b in zip(tok, cand)
                            if a != b and (a.isalpha() or b.isalpha()))
            if changed_l == 0:
                return -1e9, tok, False
        sc = lang_packs.score_pack_text(pk, cand)
        if sc is None or sc < -3.9:
            return -1e9, tok, False
        ng = _ngram_contrib(models, cand, 'pack:' + pid, packs=packs)
        em = 2.6 + ng + tie
        if orig_valid:
            em -= 6.5
        return em, cand, (sc >= -3.4)

    if ':from_pack:' in state:
        cand_valid = lexicon.classify_latin(cand) is not None
        pen = _structural_penalty(cand, 'lat')
        ng = _ngram_contrib(models, cand, 'lat')
        if cand_valid and pen == 0.0:
            em = 5.2 + 0.55 * min(n_let_cand, 8) + tie
        else:
            em = -2.0 + ng + pen + tie
        if orig_valid:
            em -= 6.5
        return em, cand, (cand_valid and pen == 0.0)

    # Etats principaux FR / EN / HE
    target_script = 'he' if state in ('az_to_he', 'qw_to_he') else 'lat'
    pen = _structural_penalty(cand, target_script, orig_tok=tok)
    cand_valid = _is_valid_in_target(cand, state) and pen == 0.0

    # Bonus de preference linguistique : HE->AZ favorise le francais, HE->QW l'anglais,
    # et les mots hebreux tres frequents departagent AZ vs QW (ex. תודה > צודה, אתה > אצה).
    lang_hint = None
    lang_bonus = 0.0
    if state == 'qw_to_az':
        lang_hint = 'fr'
    elif state == 'az_to_qw':
        lang_hint = 'en'
    elif state == 'he_to_az':
        if lexicon.is_french_word(cand):
            lang_bonus = 0.35
    elif state == 'he_to_qw':
        if lexicon.is_english_word(cand):
            lang_bonus = 0.35
    elif state in ('az_to_he', 'qw_to_he') and cand_valid:
        if lexicon.is_common_hebrew(cand):
            lang_bonus = 0.65

    ng = _ngram_contrib(models, cand, target_script, lang_hint=lang_hint)

    if cand_valid:
        if _is_hebrew_brand_token(cand):
            em = 5.8 + tie
        else:
            em = 5.3 + 0.55 * min(n_let_cand, 8) + lang_bonus + tie + 0.15 * max(0.0, ng)
    elif (state in ('az_to_he', 'qw_to_he') and pen == 0.0
          and _SINGLE_HEB_GEMATRIA_RE.match(cand)
          and cand[0] not in lexicon._SOFIT_CHARS):
        # Guematria / numero de chapitre-verset d'une lettre (ex. "(בראשית א, א)")
        em = 1.8 + tie
    else:
        em = -2.1 + ng + pen + tie

    # Protection forte des mots deja authentiques (ex. QWERTY, AZERTY, rashi, שלום, iOS)
    protected_shape = (state in ('az_to_he', 'qw_to_he')
                       and _is_protected_latin_shape(tok, uppercase_ratio))
    if orig_valid:
        low_orig = tok.lower()
        no_vowel_lat = (script == 'lat' and n_let_orig <= 3
                        and not any(v in low_orig for v in 'aeiouy'))
        punct_became_he = (state in ('az_to_he', 'qw_to_he')
                           and cand_valid and n_let_cand > n_let_orig)
        if protected_shape:
            em -= 3.6 if cand_valid else 9.0
        elif punct_became_he:
            # Ex. "cab," -> "בשנת" : la virgule finale etait la lettre hebraique 'ת'.
            # Penalite calibree (-0.5) : protege "cab," isole (gain < min_gain -> 0 % FP),
            # mais le convertit toujours au sein d'une phrase hebraique (ex. "iPadOS cab, 2019").
            em -= 0.5
        elif no_vowel_lat and cand_valid:
            em -= 1.2
        elif state in ('qw_to_az', 'az_to_qw'):
            # En Latin <-> Latin, ne jamais modifier un mot deja valide (ex. QWERTY, AZERTY)
            if n_let_orig >= 3:
                em -= 6.5 if cand_valid else 9.0
            else:
                em -= 2.2 if cand_valid else 6.0
        elif n_let_orig >= 3:
            # Entre scripts (HE <-> Latin) : si le mot converti est aussi un vrai mot
            # (ex. guns -> עומד, car -> בשר, tar -> אשר), penalite -2.0 + lang_bonus
            # protege tout mot isole (keep > em -> 0 % FP), tout en permettant au
            # contexte de phrase (TRANS_BASE = 2.6) de le convertir en debut/milieu/fin.
            em -= (2.0 + lang_bonus) if cand_valid else 9.0
        elif n_let_orig == 2:
            em -= (0.8 + lang_bonus) if cand_valid else 6.0
        else:
            em -= (0.8 + lang_bonus) if cand_valid else 4.0
    elif protected_shape:
        # Nom propre (Berklee, Mimran, iOS), acronyme (PDF, USB) ou symbole (Cu), (Ag)
        if not cand_valid:
            em -= 5.5
        else:
            em -= 3.4

    return em, cand, cand_valid


def _infer_doc_layout(tokens, scripts, fix_mod, default_layout, uppercase_ratio):
    """Deduit la disposition physique probable du document entier (AZERTY vs QWERTY)
    lorsque des indices lexicaux/ponctuation sans ambiguite departagent les deux."""
    az_pts = 0.0
    qw_pts = 0.0
    for tok, sc in zip((t[1] for t in tokens), scripts):
        if sc != 'lat':
            continue
        if _is_protected_latin_shape(tok, uppercase_ratio):
            continue
        az_c = smart_hebrew_convert_token(tok, 'azerty', fix_mod, uppercase_ratio)
        qw_c = smart_hebrew_convert_token(tok, 'qwerty', fix_mod, uppercase_ratio)
        if az_c == qw_c:
            continue
        az_pen = _structural_penalty(az_c, 'he', orig_tok=tok)
        qw_pen = _structural_penalty(qw_c, 'he', orig_tok=tok)
        az_ok = (az_pen == 0.0 and _is_valid_in_target(az_c, 'az_to_he'))
        qw_ok = (qw_pen == 0.0 and _is_valid_in_target(qw_c, 'qw_to_he'))
        if az_ok and not qw_ok:
            az_pts += 1.5 if lexicon.is_common_hebrew(az_c) else 1.0
        elif qw_ok and not az_ok:
            qw_pts += 1.5 if lexicon.is_common_hebrew(qw_c) else 1.0
        elif az_ok and qw_ok:
            az_com = lexicon.is_common_hebrew(az_c)
            qw_com = lexicon.is_common_hebrew(qw_c)
            if az_com and not qw_com:
                az_pts += 0.8
            elif qw_com and not az_com:
                qw_pts += 0.8
    if az_pts > qw_pts + 0.75:
        return 'azerty'
    if qw_pts > az_pts + 0.75:
        return 'qwerty'
    return default_layout


def _has_boundary_between(tokens, idx):
    """Vrai si une frontiere de ponctuation ou de script separe idx-1 et idx."""
    prev_tok = tokens[idx - 1][1]
    prev_ws = tokens[idx][0]
    if '\n' in prev_ws or '\r' in prev_ws:
        return True
    if _BOUNDARY_PUNCT_RE.search(prev_tok):
        return True
    return False


_IMPOSSIBLE_LAT_CLUSTER_RE = re.compile(
    r'(?:^|[^a-z])(?:[bcdfghjklmnpqrstvwxz]{3,})'
    r'|[bcdfghjklmnpqrstvwxz]{4,}'
    r'|q(?![u])'
    r'|[aeiouy]{4,}'
    r'|(?:^|[aeiouy])(?:[jkvxw]{2}|[bdgptk][fvhjkwxz]|c[xzkjw]'
    r'|v[bcdfghjklmnpqrstvwxz]|x[bcdfghjklmnprstvwxz])',
    re.I,
)


def _is_pronounceable_latin(tok):
    """Vrai si tok ressemble a un mot/faute d'orthographe/argot latin prononcable
    (ex. 'beug', 'tappe', 'plouf', 'bluf') plutot qu'a de l'hebreu tape en latin
    (ex. 'qkuo', 'kfuko', 'cxsr', 'xkhjv', ';usv', ',usv')."""
    if not tok:
        return False
    # Ne pas retirer ',' ou ';' en tete (ce sont des lettres hebraiques en QW/AZ)
    clean = tok.lstrip('([{"\u00ab\u201c\u201e').rstrip('.,!?)]}"\u00bb\u201d')
    if len(clean) < 3 or not all(ch.isalpha() and ord(ch) < 0x0250 for ch in clean):
        return False
    low = lexicon.fold_latin(clean)
    if not any(v in low for v in 'aeiou'):
        return False
    if _IMPOSSIBLE_LAT_CLUSTER_RE.search(low):
        return False
    vowels = sum(1 for c in low if c in 'aeiouy')
    return (vowels / len(low)) >= 0.25


def _verify_span(tokens, s, e, state, em_info, models, fix_mod, packs, explicit,
                 in_doc_context=False, kept_lat_total=0, has_kept_before=False,
                 has_kept_after=False):
    """Valide une tranche convertie par Viterbi (garantit zero faux positif).

    Retourne (s_trim, e_trim, conv_text, gain) ou None si la tranche est rejetee.
    """
    # Rogner les jetons en tete et en queue qui ne changent pas (ex. "JE VEUX" avant "QUSSI")
    while s < e and em_info[s][state][1] == tokens[s][1]:
        s += 1
    while e > s and em_info[e - 1][state][1] == tokens[e - 1][1]:
        e -= 1
    if s >= e:
        return None

    orig_parts = []
    conv_parts = []
    orig_valid_n = 0
    conv_valid_n = 0
    changed_tokens = 0
    changed_letters = 0
    span_gain = 0.0
    total_letters = 0

    for i in range(s, e):
        tok = tokens[i][1]
        k_sc, _k_txt, k_val = em_info[i]['keep']
        c_sc, c_txt, c_val = em_info[i][state]
        if i > s:
            orig_parts.append(tokens[i][0])
            conv_parts.append(tokens[i][0])
        orig_parts.append(tok)
        conv_parts.append(c_txt)
        total_letters += _count_letters(tok)
        if k_val:
            orig_valid_n += 1
        if c_val:
            conv_valid_n += 1
        if c_txt != tok:
            changed_tokens += 1
            for a, b in zip(tok, c_txt):
                if a != b and (a.isalpha() or b.isalpha()
                               or (a in '024679' and b in "'-\u00e9\u00e8\u00e7\u00e0")):
                    changed_letters += 1
            if len(tok) != len(c_txt):
                changed_letters += abs(len(tok) - len(c_txt))
        span_gain += (c_sc - k_sc)

    orig_text = ''.join(orig_parts)
    conv_text = ''.join(conv_parts)
    if conv_text == orig_text or changed_tokens == 0 or changed_letters == 0:
        return None

    # Compter aussi les lettres produites par la conversion (ex. ",usv" = 4 lettres)
    eff_letters = max(total_letters, _count_letters(conv_text))

    # Pour les packs optionnels, valider au niveau de la tranche entiere par le modele du pack
    if ':to_pack:' in state and packs:
        pid = state.split(':')[2]
        pk = packs[pid]
        src_sc = _score_latin_best(models, orig_text, packs)
        tgt_sc = lang_packs.score_pack_text(pk, conv_text)
        if src_sc is None or tgt_sc is None or tgt_sc < -3.8:
            return None
        need_p = 0.75 if eff_letters >= 7 else 1.0
        if tgt_sc - src_sc < need_p:
            return None
        return s, e, conv_text, span_gain

    if ':from_pack:' in state and packs:
        pid = state.split(':')[2]
        pk = packs[pid]
        src_sc = lang_packs.score_pack_text(pk, orig_text)
        tgt_sc = paste_watch.score_latin(models, conv_text)
        if src_sc is None or tgt_sc is None or tgt_sc < -4.2:
            return None
        if tgt_sc - src_sc < 0.75 and conv_valid_n == 0:
            return None
        return s, e, conv_text, span_gain

    # Tranche courte en mode non-explicite (presse-papiers Ctrl+V) :
    # - Si le meme etat est deja fortement valide ailleurs dans la phrase (in_doc_context,
    #   ex. "vao" avant "iOS", "fxm" entre "(Cu)," et "(Ag),"), accepter des 2 lettres.
    # - Sinon, autoriser un mot de 3 lettres uniquement si la source n'est pas valide,
    #   que la cible est un mot hebreu tres frequent (ex. "cyj", "njr") et gain >= 6.0.
    if not explicit and not in_doc_context and eff_letters < 4:
        common_3_ok = (
            eff_letters == 3
            and state in ('az_to_he', 'qw_to_he')
            and orig_valid_n == 0 and conv_valid_n >= 1
            and lexicon.is_common_hebrew(conv_text)
            and span_gain >= 6.0
        )
        if not common_3_ok:
            return None
    if explicit and not in_doc_context and eff_letters < 2:
        return None

    # Garde-fou majeur : si AUCUN mot converti n'est dans le dictionnaire,
    # exiger une marge trigramme tres nette et aucune anomalie structurelle.
    if conv_valid_n == 0:
        if in_doc_context and state in ('az_to_he', 'qw_to_he') and orig_valid_n == 0:
            if _structural_penalty(conv_text, 'he') == 0.0 and span_gain >= 1.5:
                return s, e, conv_text, span_gain
        if eff_letters < 6 or orig_valid_n > 0:
            return None
        if state in ('az_to_he', 'qw_to_he'):
            if _structural_penalty(conv_text, 'he') < 0:
                return None
            src_sc = _score_latin_best(models, orig_text, packs)
            tgt_sc = paste_watch.score_hebrew(models, conv_text)
            if src_sc is None or tgt_sc is None or tgt_sc < -4.2 or (tgt_sc - src_sc) < 1.3:
                return None
        elif state in ('he_to_az', 'he_to_qw'):
            if _structural_penalty(conv_text, 'lat') < 0:
                return None
            src_sc = paste_watch.score_hebrew(models, orig_text)
            tgt_sc = paste_watch.score_latin(models, conv_text)
            if src_sc is None or tgt_sc is None or tgt_sc < -4.0 or (tgt_sc - src_sc) < 1.3:
                return None
        else:
            # Latin <-> Latin sans aucun mot dictionnaire reconnu : refuser
            return None
        return s, e, conv_text, span_gain

    # Au moins un mot valide recupere dans le dictionnaire
    if orig_valid_n > conv_valid_n:
        return None

    # Garde-fou anti-faux-positif sur fautes d'orthographe / argot / noms inconnus :
    # Un seul mot latin isole et prononcable (ex. "beug", "bluf", "tappe") au milieu
    # d'un texte latin valide (kept_lat_total >= 2) ne doit jamais etre converti en
    # mot hebreu rare (non-frequent) comme "נקוע".
    if ((e - s) == 1 and not in_doc_context and state in ('az_to_he', 'qw_to_he')):
        if not lexicon.is_common_hebrew(conv_text):
            if _is_pronounceable_latin(orig_text) and (
                (has_kept_before and has_kept_after) or kept_lat_total >= 2
            ):
                return None
            # Hors contexte documentaire, un mot isole de 2-3 lettres purement
            # alphabetique (ex. "brb", "jsp", "sah") ne doit se convertir en hebreu
            # que s'il s'agit d'un mot hebreu frequent ou d'une ponctuation-lettre.
            if eff_letters <= 3 and _count_letters(conv_text) <= total_letters:
                return None

    # Si un seul mot tres court (2-3 lettres) hors contexte documentaire :
    # exiger un gain tres net et que le mot d'origine ne soit PAS valide.
    if (e - s) == 1 and eff_letters <= 3 and not in_doc_context:
        if orig_valid_n > 0:
            return None
        if not explicit:
            if not (eff_letters == 3 and state in ('az_to_he', 'qw_to_he')
                    and lexicon.is_common_hebrew(conv_text) and span_gain >= 6.0):
                return None
        elif span_gain < 4.5:
            return None

    min_gain = 1.6 if (explicit or in_doc_context) else 2.6
    if span_gain < min_gain:
        return None

    # Verification globale pour les conversions Latin -> Latin courtes :
    # au moins un mot effectivement modifie doit devenir valide OU gagner fortement en trigrammes.
    if state in ('qw_to_az', 'az_to_qw'):
        fixed_dict_hits = 0
        for i in range(s, e):
            tok = tokens[i][1]
            c_sc, c_txt, c_val = em_info[i][state]
            if c_txt != tok and c_val:
                fixed_dict_hits += 1
        if fixed_dict_hits == 0:
            return None

    return s, e, conv_text, span_gain


def smart_convert(text, models, fix_mod, default_layout=paste_watch.DEFAULT_LAYOUT,
                  packs=None, explicit=False):
    """Analyse un texte entier par Viterbi + dictionnaire et convertit uniquement
    les segments exactement mal tapes.

    Rend un dict :
      {
        'text': resultat complet (str),
        'changed': bool,
        'label': resume de la conversion principale (str),
        'detected_layout': 'azerty' | 'qwerty' | None,
        'primary_kind': str,
        'is_latin_inversion': bool,
        'converted_words': int,
        'kept_words': int,
        'changed_span': (start_char, end_char) | None,
        'segments': [{'orig', 'text', 'changed', 'label', 'kind'}, ...],
      }
    """
    text = '' if text is None else str(text)
    default_layout = paste_watch.normalize_layout(default_layout)
    if not text.strip() or len(text) > 20000:
        return {
            'text': text, 'changed': False, 'label': '',
            'detected_layout': None, 'primary_kind': '',
            'is_latin_inversion': False,
            'converted_words': 0, 'kept_words': 0,
            'changed_span': None, 'segments': [],
        }

    lexicon.load()
    tokens, trailing_ws = _tokenize(text)
    if not tokens:
        return {
            'text': text, 'changed': False, 'label': '',
            'detected_layout': None, 'primary_kind': '',
            'is_latin_inversion': False,
            'converted_words': 0, 'kept_words': 0,
            'changed_span': None, 'segments': [],
        }

    n = len(tokens)
    scripts = [_token_script(tok, packs) for _ws, tok, _st, _en in tokens]
    lat_letters = [ch for ch in text if ch.isalpha() and ch.isascii()]
    uppercase_ratio = (sum(1 for ch in lat_letters if ch.isupper()) / len(lat_letters)
                       if lat_letters else 0.0)

    # Construire l'ensemble minimal des etats pertinents pour ce texte (rapide O(N * |S|))
    states = ['keep']
    has_lat = any(sc == 'lat' for sc in scripts)
    has_he = any(sc == 'he' for sc in scripts)
    if has_lat:
        states.extend(('az_to_he', 'qw_to_he', 'qw_to_az', 'az_to_qw'))
        if packs:
            for pid in packs:
                states.append('azerty:to_pack:' + pid)
                states.append('qwerty:to_pack:' + pid)
    if has_he:
        states.extend(('he_to_az', 'he_to_qw'))
    if packs:
        seen_packs = {sc[5:] for sc in scripts if sc.startswith('pack:')}
        for pid in sorted(seen_packs):
            if pid in packs:
                states.append('azerty:from_pack:' + pid)
                states.append('qwerty:from_pack:' + pid)

    eff_layout = (_infer_doc_layout(tokens, scripts, fix_mod, default_layout, uppercase_ratio)
                  if has_lat else default_layout)

    # Etape 1 : emissions par jeton et par etat
    em_info = []
    for i in range(n):
        tok = tokens[i][1]
        sc = scripts[i]
        keep_sc, orig_val = _token_keep_info(tok, sc, models, packs, uppercase_ratio)
        row = {'keep': (keep_sc, tok, orig_val)}
        for st in states:
            if st == 'keep':
                continue
            row[st] = _token_state_emission(
                tok, sc, st, keep_sc, orig_val, models, fix_mod,
                eff_layout, packs, uppercase_ratio)
        em_info.append(row)

    # Etape 2 : programmation dynamique de Viterbi
    dp = [{} for _ in range(n)]
    back = [{} for _ in range(n)]
    for st in states:
        init_pen = 0.0 if st == 'keep' else START_CONV_PENALTY
        dp[0][st] = em_info[0][st][0] - init_pen
        back[0][st] = None

    for i in range(1, n):
        boundary = _has_boundary_between(tokens, i) or (
            scripts[i] != scripts[i - 1]
            and scripts[i] != 'neutral' and scripts[i - 1] != 'neutral'
        )
        t_cost = TRANS_BOUNDARY if boundary else TRANS_BASE
        for st in states:
            em_val = em_info[i][st][0]
            if em_val <= -1e8:
                dp[i][st] = -1e12
                back[i][st] = 'keep'
                continue
            best_prev = None
            best_val = -1e18
            for pst in states:
                prev_val = dp[i - 1][pst]
                if prev_val <= -1e11:
                    continue
                if pst == st:
                    cost = 0.0
                elif (pst, st) in (
                    ('qw_to_az', 'az_to_qw'), ('az_to_qw', 'qw_to_az'),
                    ('az_to_he', 'qw_to_he'), ('qw_to_he', 'az_to_he'),
                    ('he_to_az', 'he_to_qw'), ('he_to_qw', 'he_to_az'),
                ):
                    # On ne change pas de clavier physique au milieu d'une meme phrase
                    cost = TRANS_BASE * 3.0
                elif (pst in ('az_to_he', 'qw_to_he') and st in ('qw_to_az', 'az_to_qw')) or (
                    st in ('az_to_he', 'qw_to_he') and pst in ('qw_to_az', 'az_to_qw')
                ):
                    cost = TRANS_BASE * 2.5
                elif pst != 'keep' and st == 'keep' and boundary:
                    cost = 1.2
                else:
                    cost = t_cost
                cand_val = prev_val - cost + em_val
                if cand_val > best_val:
                    best_val = cand_val
                    best_prev = pst
            dp[i][st] = best_val
            back[i][st] = best_prev or 'keep'

    # Backtracking
    best_last = max(states, key=lambda st: dp[n - 1][st])
    path = [None] * n
    cur = best_last
    for i in range(n - 1, -1, -1):
        path[i] = cur
        cur = back[i][cur]

    # Etape 3 : regrouper les tranches contiguës et verifier chacune
    raw_spans = []
    i = 0
    while i < n:
        st = path[i]
        j = i + 1
        while j < n and path[j] == st:
            j += 1
        raw_spans.append((i, j, st))
        i = j

    # Compter les mots latins valides conserves pour proteger les fautes isolees
    kept_lat_total = sum(
        1 for idx in range(n)
        if path[idx] == 'keep' and scripts[idx] == 'lat' and em_info[idx]['keep'][2]
    )
    non_neutral_total = sum(1 for sc in scripts if sc not in ('neutral', 'skip'))

    # Comptabiliser l'evidence globale par etat dans le document : exiger au moins
    # une tranche contigue >= 2 mots OU la majorite du document (evite que 2-3 fautes
    # isolees comme "beug" dans un paragraphe francais debloquent "beugs").
    doc_state_strong = {}
    doc_state_words = {}
    for span_idx, (s, e, st) in enumerate(raw_spans):
        if st == 'keep':
            continue
        hb = span_idx > 0 and raw_spans[span_idx - 1][2] == 'keep'
        ha = span_idx + 1 < len(raw_spans) and raw_spans[span_idx + 1][2] == 'keep'
        ver0 = _verify_span(
            tokens, s, e, st, em_info, models, fix_mod, packs, explicit,
            in_doc_context=False, kept_lat_total=kept_lat_total,
            has_kept_before=hb, has_kept_after=ha)
        if ver0 is not None:
            vs0, ve0, conv0, _g0 = ver0
            w_cnt = sum(1 for idx in range(vs0, ve0)
                        if scripts[idx] not in ('neutral', 'skip'))
            doc_state_words[st] = doc_state_words.get(st, 0) + w_cnt
            if w_cnt >= 2 and _count_letters(conv0) >= 4:
                doc_state_strong[st] = True

    plan = []  # liste de (start, end, res_or_None)
    for span_idx, (s, e, st) in enumerate(raw_spans):
        if st == 'keep':
            plan.append((s, e, None))
            continue
        hb = span_idx > 0 and raw_spans[span_idx - 1][2] == 'keep'
        ha = span_idx + 1 < len(raw_spans) and raw_spans[span_idx + 1][2] == 'keep'
        has_doc_ctx = (
            doc_state_strong.get(st, False)
            or (non_neutral_total > 0 and doc_state_words.get(st, 0) * 2 >= non_neutral_total)
        )
        ver = _verify_span(
            tokens, s, e, st, em_info, models, fix_mod, packs, explicit,
            in_doc_context=has_doc_ctx, kept_lat_total=kept_lat_total,
            has_kept_before=hb, has_kept_after=ha)
        if ver is None:
            plan.append((s, e, None))
            continue
        vs, ve, conv_text, gain = ver
        if vs > s:
            plan.append((s, vs, None))
        meta = _state_meta(st, packs)
        res = {
            'text': conv_text,
            'kind': meta['kind'],
            'layout': meta['layout'],
            'direction': meta['direction'],
            'label': meta['label'],
            'margin': gain,
            'state': st,
        }
        if 'pack_id' in meta:
            res['pack_id'] = meta['pack_id']
        plan.append((vs, ve, res))
        if ve < e:
            plan.append((ve, e, None))

    # Etape 4 : reconstruction exacte preservant 100 % des espaces/retours a la ligne
    out_parts = []
    segments = []
    converted_words = 0
    kept_words = 0
    labels = []
    changed_kinds = []
    detected_layout = None
    any_changed = False
    first_ch = None
    last_ch = None

    for s, e, res in plan:
        lead_ws = tokens[s][0]
        orig_seg = _join_tokens(tokens, s, e)
        if lead_ws:
            out_parts.append(lead_ws)
            if segments and not segments[-1]['changed']:
                segments[-1]['orig'] += lead_ws
                segments[-1]['text'] += lead_ws
            else:
                segments.append({
                    'orig': lead_ws, 'text': lead_ws,
                    'changed': False, 'label': '', 'kind': 'ws',
                })
        if res is not None and res['text'] != orig_seg:
            out_parts.append(res['text'])
            any_changed = True
            converted_words += (e - s)
            if first_ch is None:
                first_ch = tokens[s][2]
            last_ch = tokens[e - 1][3]
            if res['label'] not in labels:
                labels.append(res['label'])
            changed_kinds.append(res['kind'])
            if detected_layout is None and res.get('layout'):
                detected_layout = res['layout']
            segments.append({
                'orig': orig_seg, 'text': res['text'],
                'changed': True, 'label': res['label'], 'kind': res['kind'],
            })
        else:
            out_parts.append(orig_seg)
            kept_words += (e - s)
            if segments and not segments[-1]['changed']:
                segments[-1]['orig'] += orig_seg
                segments[-1]['text'] += orig_seg
            else:
                segments.append({
                    'orig': orig_seg, 'text': orig_seg,
                    'changed': False, 'label': '', 'kind': 'keep',
                })

    if trailing_ws:
        out_parts.append(trailing_ws)
        if segments and not segments[-1]['changed']:
            segments[-1]['orig'] += trailing_ws
            segments[-1]['text'] += trailing_ws
        else:
            segments.append({
                'orig': trailing_ws, 'text': trailing_ws,
                'changed': False, 'label': '', 'kind': 'ws',
            })

    primary_kind = changed_kinds[0] if changed_kinds else ''
    is_latin_inv = bool(changed_kinds) and all(
        k in ('latin_toAz', 'latin_toQw') for k in changed_kinds
    )

    return {
        'text': ''.join(out_parts),
        'changed': any_changed,
        'label': ' + '.join(labels),
        'detected_layout': detected_layout,
        'primary_kind': primary_kind,
        'is_latin_inversion': is_latin_inv,
        'converted_words': converted_words,
        'kept_words': kept_words,
        'changed_span': (first_ch, last_ch) if any_changed else None,
        'segments': segments,
    }
