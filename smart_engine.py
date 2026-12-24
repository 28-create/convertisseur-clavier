# -*- coding: utf-8 -*-
r"""Moteur de detection et conversion intelligente par segments.

Analyse un texte sans selection prealable :
  1. Separe automatiquement les segments deja bien ecrits des segments mal tapes.
  2. Reconnait la langue et le clavier (AZERTY, QWERTY, Hebreu + packs telecharges).
  3. Detecte aussi les fautes de clavier latin <-> latin (QWERTY <-> AZERTY).
  4. Preserve integralement les espaces, la ponctuation, les URL/chemins/code et
     les passages authentiques (y compris les textes bilingues bien ecrits).

Importable sous Linux et Windows (aucune dependance externe).
"""
import re

import lang_packs
import paste_watch

_TOKEN_RE = re.compile(r'\S+')
_HEB_RE = re.compile(r'[\u0590-\u05ff]')
_LAT_LETTER_RE = re.compile(
    r'[A-Za-z\u00e0-\u00ff\u0152\u0153\u0178]'
)
_URL_OR_PATH_RE = re.compile(
    r'^(?:https?://|www\.|[A-Za-z]:\\|\\\\|/\w)'
    r'|[\w.+-]+@[\w-]+\.[\w.-]+',
    re.I,
)
_CODE_SYM_RE = re.compile(r'[@\\<>{}[\]|~^=$`#]')
# Ponctuation collee a des lettres (ex. ";onde", "co;;ent", "a,i") : signal
# fort de mauvaise disposition AZERTY/QWERTY en sortie latine.
_GLUED_PUNCT_RE = re.compile(r'(?:(?<=^)|(?<=\s))[;,](?=[A-Za-z])|(?<=[A-Za-z])[;,](?=[A-Za-z])')

# Seuils calibres sur les modeles trigrammes (latin/hebreu) et bigrammes (packs).
MIN_TARGET_HE = -4.5
MIN_TARGET_LAT = -4.2
MIN_TARGET_PACK = -3.8
MARGIN_HE_LAT = 0.75
MARGIN_SHORT_HE_LAT = 0.95
MARGIN_LAT_LAT = 0.55
MARGIN_PACK = 0.75
SPLIT_PENALTY = 1.6  # evite de couper un mot isole sans gain reel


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
    """Decoupe en liste de (prefix_ws, token) + trailing_ws sans rien perdre."""
    tokens = []
    pos = 0
    for m in _TOKEN_RE.finditer(text):
        tokens.append((text[pos:m.start()], m.group(0)))
        pos = m.end()
    return tokens, text[pos:]


def _join_tokens(tokens, start, end):
    """Reconstruit la tranche tokens[start:end] (sans le ws avant start)."""
    if start >= end:
        return ''
    parts = [tokens[start][1]]
    for i in range(start + 1, end):
        parts.append(tokens[i][0])
        parts.append(tokens[i][1])
    return ''.join(parts)


def _token_script(tok, packs):
    """Classe un jeton : 'skip', 'he', 'lat', 'pack:<id>', ou 'neutral'."""
    if _URL_OR_PATH_RE.search(tok):
        return 'skip'
    # Signes de code stricts : si le mot n'est pas de l'hebreu/latin naturel
    if _CODE_SYM_RE.search(tok):
        # En AZERTY/QWERTY, 'a'/'q' peut produire '/' mais pas '@' ni '{' ni '='.
        return 'skip'
    if _HEB_RE.search(tok):
        # Cas Windows Shift+lettre en clavier hebreu : "Bםמחםור" -> 'he'
        lat_chars = [ch for ch in tok
                     if ch.isalpha() and not ('\u0590' <= ch <= '\u05ff')]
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


def _count_letters(text):
    return sum(1 for ch in text if ch.isalpha())


def _is_meaningful(text):
    return _count_letters(text) >= 2


def _eval_hebrew_run(text, models, fix_mod, default_layout, packs, explicit=False):
    """Evalue si un segment hebreu est en fait du latin (AZERTY ou QWERTY)."""
    default_layout = paste_watch.normalize_layout(default_layout)
    heb_n = len(_HEB_RE.findall(text))
    if heb_n < (2 if explicit else 4):
        return None
    src_score = paste_watch.score_hebrew(models, text)
    if src_score is None:
        src_score = -7.0 if explicit and heb_n >= 2 else None
        if src_score is None:
            return None
    cands = paste_watch._layout_candidates(text, 'toFr', models, fix_mod)
    if not cands:
        return None
    # Penaliser les artefacts de disposition AZERTY/QWERTY (ex. ";onde" au lieu de "monde").
    for cand in cands.values():
        glued = len(_GLUED_PUNCT_RE.findall(cand['text']))
        if glued:
            cand['effective'] -= 1.2 * glued
    ranked = sorted(cands.values(), key=lambda c: c['effective'], reverse=True)
    best = ranked[0]
    if len(ranked) > 1:
        second = ranked[1]
        close = (best['effective'] - second['effective'] < 0.55
                 and best['text'] != second['text'])
        if (close and second['effective'] >= MIN_TARGET_LAT
                and cands.get(default_layout) is not None
                and cands[default_layout]['effective'] >= MIN_TARGET_LAT):
            best = cands[default_layout]
    if not best['text'].strip() or best['text'] == text:
        return None
    if best['effective'] < MIN_TARGET_LAT:
        return None
    need = MARGIN_HE_LAT if heb_n >= 8 else (0.55 if explicit else MARGIN_SHORT_HE_LAT)
    margin = best['effective'] - src_score
    if margin < need:
        return None
    lay = best['layout']
    lbl = 'H\u00e9breu \u2192 %s' % ('AZERTY' if lay == 'azerty' else 'QWERTY')
    return {
        'text': best['text'],
        'kind': 'he_to_' + lay,
        'layout': lay,
        'direction': 'toFr',
        'label': lbl,
        'margin': margin,
        'score': best['effective'],
    }


def _eval_pack_script_run(text, pid, pack, models, default_layout, explicit=False):
    """Evalue si un segment cyrillique/arabe/grec est en fait du latin mal tape."""
    default_layout = paste_watch.normalize_layout(default_layout)
    n_let = _count_letters(text)
    if n_let < (3 if explicit else 4):
        return None
    src_score = lang_packs.score_pack_text(pack, text)
    if src_score is None:
        return None
    cands = {}
    for lay in ('azerty', 'qwerty'):
        conv = lang_packs.convert_with_pack(text, pack, 'fromLang', lay)
        sc = paste_watch.score_latin(models, conv)
        if sc is not None:
            cands[lay] = {'layout': lay, 'text': conv, 'effective': sc}
    if not cands:
        return None
    ranked = sorted(cands.values(), key=lambda c: c['effective'], reverse=True)
    best = ranked[0]
    if len(ranked) > 1:
        second = ranked[1]
        if (best['effective'] - second['effective'] < 0.6
                and cands.get(default_layout) is not None
                and cands[default_layout]['effective'] >= MIN_TARGET_LAT):
            best = cands[default_layout]
    if best['effective'] < MIN_TARGET_LAT:
        return None
    margin = best['effective'] - src_score
    if margin < MARGIN_PACK:
        return None
    lay = best['layout']
    name = pack.get('name', {}).get('fr', pid.upper())
    lbl = '%s \u2192 %s' % (name, 'AZERTY' if lay == 'azerty' else 'QWERTY')
    return {
        'text': best['text'],
        'kind': '%s_to_%s' % (pid, lay),
        'layout': lay,
        'direction': 'fromPack',
        'pack_id': pid,
        'label': lbl,
        'margin': margin,
        'score': best['effective'],
    }


def _eval_latin_segment(text, models, fix_mod, default_layout, packs, explicit=False):
    """Teste si un segment latin est en fait de l'hebreu, du QWERTY<->AZERTY,
    ou une langue telechargee. Rend le meilleur candidat ou None."""
    default_layout = paste_watch.normalize_layout(default_layout)
    n_let = _count_letters(text)
    if n_let < (3 if explicit else 4):
        return None
    src_score = _score_latin_best(models, text, packs)
    if src_score is None:
        return None

    best_res = None

    # 1. Candidats Latin -> Hebreu (AZERTY et QWERTY)
    he_cands = paste_watch._layout_candidates(text, 'toHe', models, fix_mod)
    if he_cands:
        ranked = sorted(he_cands.values(), key=lambda c: c['effective'], reverse=True)
        cand = ranked[0]
        if len(ranked) > 1:
            second = ranked[1]
            close = (cand['effective'] - second['effective'] < paste_watch.LAYOUT_MARGIN
                     and cand['text'] != second['text'])
            if (close and second['effective'] >= MIN_TARGET_HE
                    and he_cands.get(default_layout) is not None
                    and he_cands[default_layout]['effective'] >= MIN_TARGET_HE):
                cand = he_cands[default_layout]
        need = MARGIN_HE_LAT if n_let >= 8 else (0.65 if explicit else MARGIN_SHORT_HE_LAT)
        margin = cand['effective'] - src_score
        if (cand['text'].strip() and cand['text'] != text
                and cand['effective'] >= MIN_TARGET_HE and margin >= need):
            lay = cand['layout']
            lbl = '%s \u2192 H\u00e9breu' % ('AZERTY' if lay == 'azerty' else 'QWERTY')
            best_res = {
                'text': cand['text'],
                'kind': lay + '_to_he',
                'layout': lay,
                'direction': 'toHe',
                'label': lbl,
                'margin': margin,
                'score': cand['effective'],
            }

    # 2. Candidats Latin -> Latin (QWERTY -> AZERTY pour francais, AZERTY -> QWERTY pour anglais)
    # Exige au moins 5 lettres et un gain franc pour eviter tout faux positif sur des mots valides.
    if n_let >= 5:
        for latin_dir, target_lang, label in (
            ('toAz', 'fr', 'QWERTY \u2192 AZERTY'),
            ('toQw', 'en', 'AZERTY \u2192 QWERTY'),
        ):
            conv = fix_mod.convert(text, fix_mod.LATIN_MAPS[latin_dir])
            if conv == text or not conv.strip():
                continue
            # Au moins une lettre (pas seulement ponctuation) doit avoir change.
            changed_letters = sum(
                1 for a, b in zip(text, conv)
                if a != b and (a.isalpha() or b.isalpha())
            )
            if changed_letters == 0:
                continue
            tgt_score = _score_lang_one(models, target_lang, conv)
            if tgt_score is None or tgt_score < -3.4:
                continue
            # Penalite douce si des ponctuations de debut/fin ont mute inutilement
            pen = 0.0
            if ';' in conv and ';' not in text and latin_dir == 'toAz':
                pen += 0.35
            eff = tgt_score - pen
            margin = eff - src_score
            need_ll = MARGIN_LAT_LAT if n_let >= 10 else 0.85
            if margin >= need_ll and (best_res is None or margin > best_res['margin'] + 0.15):
                best_res = {
                    'text': conv,
                    'kind': 'latin_' + latin_dir,
                    'layout': 'azerty' if latin_dir == 'toAz' else 'qwerty',
                    'direction': latin_dir,
                    'label': label,
                    'margin': margin,
                    'score': eff,
                }

    # 3. Candidats Latin -> packs telecharges (ex. Russe, Arabe, Grec, Allemand, Espagnol)
    if packs:
        for pid, pack in packs.items():
            for lay in ('qwerty', 'azerty'):
                conv = lang_packs.convert_with_pack(text, pack, 'toLang', lay)
                if conv == text or not conv.strip():
                    continue
                if pack.get('script') == 'latin':
                    changed_letters = sum(
                        1 for a, b in zip(text, conv)
                        if a != b and (a.isalpha() or b.isalpha())
                    )
                    if changed_letters == 0:
                        continue
                sc = lang_packs.score_pack_text(pack, conv)
                if sc is None or sc < MIN_TARGET_PACK:
                    continue
                margin = sc - src_score
                need_p = MARGIN_PACK if n_let >= 7 else 1.0
                if margin >= need_p and (best_res is None or margin > best_res['margin'] + 0.1):
                    name = pack.get('name', {}).get('fr', pid.upper())
                    lbl = '%s \u2192 %s' % ('AZERTY' if lay == 'azerty' else 'QWERTY', name)
                    best_res = {
                        'text': conv,
                        'kind': '%s_to_%s' % (lay, pid),
                        'layout': lay,
                        'direction': 'toPack',
                        'pack_id': pid,
                        'label': lbl,
                        'margin': margin,
                        'score': sc,
                    }

    return best_res


def _analyze_latin_run(tokens, start, end, models, fix_mod, default_layout, packs, explicit):
    """Analyse un run de jetons latins (indices start..end).

    Detecte :
      - si le run entier est mal tape, OU
      - s'il existe un point de rupture k (prefixe bien ecrit + suffixe mal tape,
        ou prefixe mal tape + suffixe bien ecrit).
    Rend une liste de segments [{'start', 'end', 'res'}].
    """
    full_text = _join_tokens(tokens, start, end)
    n_tok = end - start

    # Evaluer d'abord le run entier.
    whole_res = _eval_latin_segment(
        full_text, models, fix_mod, default_layout, packs, explicit=explicit)
    whole_score = 0.0
    if whole_res is not None:
        whole_score = _count_letters(full_text) * whole_res['margin']

    if n_tok <= 1:
        if whole_res is not None:
            return [{'start': start, 'end': end, 'res': whole_res}]
        return [{'start': start, 'end': end, 'res': None}]

    # Chercher un point de coupure k (prefixe bon + suffixe mal tape) :
    # cas typique de la frappe continue ("Bonjour tout le monde, nv qkuol"
    # ou "Hello world, j'qi un proble;e qvec ;on clqvier").
    best_split = None
    best_gain = whole_score
    # Limiter la fenetre de recherche aux 40 derniers jetons pour rester O(1) rapide.
    min_k = max(start + 1, end - 40)
    for k in range(min_k, end):
        prefix = _join_tokens(tokens, start, k)
        suffix = _join_tokens(tokens, k, end)
        if not _is_meaningful(prefix) or not _is_meaningful(suffix):
            continue
        pref_lat = _score_latin_best(models, prefix, packs)
        if pref_lat is None or pref_lat < -3.6:
            # Le prefixe lui-meme ne ressemble pas a du bon latin : ne pas couper ici.
            continue
        suf_res = _eval_latin_segment(
            suffix, models, fix_mod, default_layout, packs, explicit=explicit)
        if suf_res is None:
            continue
        # Verifier que le premier mot du suffixe est vraiment mieux converti
        # (empeche d'engloutir un mot français valide juste avant le charabia).
        first_tok = tokens[k][1]
        if suf_res['direction'] in ('toAz', 'toQw'):
            conv_first = fix_mod.convert(first_tok, fix_mod.LATIN_MAPS[suf_res['direction']])
            if conv_first == first_tok:
                continue
        suf_letters = _count_letters(suffix)
        gain = suf_letters * suf_res['margin'] - SPLIT_PENALTY
        # Si le run entier etait deja converti, ne couper en k que si
        # convertir le prefixe l'abimait reellement (ex. "Hello world," -> "Hello zorld;").
        if whole_res is not None:
            wdir = whole_res['direction']
            if wdir in ('toAz', 'toQw'):
                p_conv = fix_mod.convert(prefix, fix_mod.LATIN_MAPS[wdir])
                p_conv_sc = _score_lang_one(models, 'fr' if wdir == 'toAz' else 'en', p_conv)
            elif wdir == 'toHe':
                p_conv = paste_watch._convert_to_hebrew(prefix, whole_res['layout'], fix_mod)
                p_conv_sc = paste_watch.score_hebrew(models, p_conv)
            elif wdir == 'toPack' and packs and whole_res.get('pack_id') in packs:
                pk = packs[whole_res['pack_id']]
                p_conv = lang_packs.convert_with_pack(prefix, pk, 'toLang', whole_res['layout'])
                p_conv_sc = lang_packs.score_pack_text(pk, p_conv)
            else:
                p_conv_sc = None
            if p_conv_sc is not None and pref_lat > p_conv_sc + 0.35:
                gain += _count_letters(prefix) * (pref_lat - p_conv_sc)
            elif p_conv_sc is not None and p_conv_sc > pref_lat + 0.15:
                # Le prefixe lui-meme gagne a etre converti : ne pas le laisser de cote !
                continue
        if gain > best_gain:
            best_gain = gain
            best_split = (k, suf_res)

    if best_split is not None:
        k, suf_res = best_split
        # Recursivement verifier si le prefixe contient lui-meme une erreur plus tot ?
        # Ici on sait deja que le prefixe est du bon latin, donc on le conserve intact.
        return [
            {'start': start, 'end': k, 'res': None},
            {'start': k, 'end': end, 'res': suf_res},
        ]

    if whole_res is not None:
        return [{'start': start, 'end': end, 'res': whole_res}]
    return [{'start': start, 'end': end, 'res': None}]


def smart_convert(text, models, fix_mod, default_layout=paste_watch.DEFAULT_LAYOUT,
                  packs=None, explicit=False):
    """Analyse un texte entier, distingue le bien ecrit du mal ecrit, et convertit
    uniquement les segments mal tapes avec le clavier detecte.

    Rend un dict :
      {
        'text': resultat complet (str),
        'changed': bool,
        'label': resume de la conversion principale (str),
        'detected_layout': 'azerty' | 'qwerty' | None,
        'converted_words': int,
        'kept_words': int,
        'segments': [{'orig', 'text', 'changed', 'label', 'kind'}, ...],
      }
    """
    text = '' if text is None else str(text)
    if not text.strip() or len(text) > 20000:
        return {
            'text': text, 'changed': False, 'label': '',
            'detected_layout': None, 'converted_words': 0,
            'kept_words': 0, 'segments': [],
        }

    tokens, trailing_ws = _tokenize(text)
    if not tokens:
        return {
            'text': text, 'changed': False, 'label': '',
            'detected_layout': None, 'converted_words': 0,
            'kept_words': 0, 'segments': [],
        }

    # Etape 1 : classer chaque jeton par script et regrouper en runs homogenes.
    kinds = [_token_script(tok, packs) for _ws, tok in tokens]
    # Rattacher les jetons 'neutral' (chiffres/ponctuation) au run voisin
    # uniquement s'ils sont entoures ou suivis du meme script.
    runs = []
    i = 0
    n = len(tokens)
    while i < n:
        k = kinds[i]
        if k == 'skip':
            runs.append(('skip', i, i + 1))
            i += 1
            continue
        if k == 'neutral':
            j = i + 1
            while j < n and kinds[j] == 'neutral':
                j += 1
            runs.append(('neutral', i, j))
            i = j
            continue
        j = i + 1
        while j < n:
            if kinds[j] == k:
                j += 1
            elif kinds[j] == 'neutral':
                # Absorber le neutre s'il est suivi par le meme script (ex. "le 14 juillet")
                m = j + 1
                while m < n and kinds[m] == 'neutral':
                    m += 1
                if m < n and kinds[m] == k:
                    j = m
                else:
                    break
            else:
                break
        runs.append((k, i, j))
        i = j

    # Etape 2 : evaluer chaque run independamment.
    plan = []  # liste de (start, end, res_or_None)
    for rkind, s, e in runs:
        if rkind in ('skip', 'neutral'):
            plan.append((s, e, None))
            continue
        seg_text = _join_tokens(tokens, s, e)
        if rkind == 'he':
            res = _eval_hebrew_run(
                seg_text, models, fix_mod, default_layout, packs,
                explicit=explicit)
            plan.append((s, e, res))
        elif rkind.startswith('pack:'):
            pid = rkind[5:]
            pack = packs.get(pid) if packs else None
            res = (_eval_pack_script_run(
                seg_text, pid, pack, models, default_layout, explicit=explicit)
                   if pack else None)
            plan.append((s, e, res))
        elif rkind == 'lat':
            sub = _analyze_latin_run(
                tokens, s, e, models, fix_mod, default_layout, packs,
                explicit=explicit)
            for item in sub:
                plan.append((item['start'], item['end'], item['res']))
        else:
            plan.append((s, e, None))

    # Etape 3 : reconstruire le texte et le detail des segments sans perdre aucun espace.
    out_parts = []
    segments = []
    converted_words = 0
    kept_words = 0
    labels = []
    detected_layout = None
    any_changed = False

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
            if res['label'] not in labels:
                labels.append(res['label'])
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

    return {
        'text': ''.join(out_parts),
        'changed': any_changed,
        'label': ' + '.join(labels),
        'detected_layout': detected_layout,
        'converted_words': converted_words,
        'kept_words': kept_words,
        'segments': segments,
    }
