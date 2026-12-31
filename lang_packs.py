# -*- coding: utf-8 -*-
r"""Gestionnaire de packs de langues optionnels telechargeables.

Aucun pack de langue optionnel n'est preinstalle dans l'application :
seul ce catalogue de metadonnees (identifiants, noms, tailles et empreintes
SHA-256) est embarque. Chaque pack est telecharge a la demande depuis GitHub,
verifie par SHA-256 puis stocke localement sous :
  %LOCALAPPDATA%\ConvertisseurClavier\lang-packs\<id>.json

Importable sous Linux et Windows (aucune dependance externe).
"""
import base64
import hashlib
import json
import os
import re
import urllib.request

PACKS_ENV = 'CONVERTISSEUR_LANG_PACKS_DIR'
MAX_PACK_BYTES = 512 * 1024
_ID_RE = re.compile(r'^[a-z]{2,8}$')
# Classe de caracteres Unicode simple uniquement : impossible de provoquer un ReDoS.
_SAFE_SCRIPT_RE = re.compile(
    r'^\[(?:\\u[0-9a-fA-F]{4}(?:-\\u[0-9a-fA-F]{4})?)+\]$'
)

# Catalogue epingle (sans aucune table ni modele embarque).
CATALOG = (
    {
        'id': 'ru',
        'version': '1.0.0',
        'name': {'fr': 'Russe (JCUKEN)', 'en': 'Russian (JCUKEN)', 'he': '\u05e8\u05d5\u05e1\u05d9\u05ea (JCUKEN)'},
        'nativeName': '\u0420\u0443\u0441\u0441\u043a\u0438\u0439',
        'badge': 'RU',
        'script': 'cyrillic',
        'rtl': False,
        'size': 6255,
        'sha256': '88e0a35cb7900ea136faa85e9561e1d23f513349702bb698dcd088afbaecfd66',
        'urls': (
            'https://28-create.github.io/convertisseur-clavier/lang-packs/ru.json',
            'https://raw.githubusercontent.com/28-create/convertisseur-clavier/master/lang-packs/ru.json',
        ),
    },
    {
        'id': 'ar',
        'version': '1.0.0',
        'name': {'fr': 'Arabe (101)', 'en': 'Arabic (101)', 'he': '\u05e2\u05e8\u05d1\u05d9\u05ea (101)'},
        'nativeName': '\u0627\u0644\u0639\u0631\u0628\u064a\u0629',
        'badge': 'AR',
        'script': 'arabic',
        'rtl': True,
        'size': 5811,
        'sha256': 'd3b76ff3357eba02058eb38af94cdc8a9e6ea4b1d1de4af5094a03d7b41c2936',
        'urls': (
            'https://28-create.github.io/convertisseur-clavier/lang-packs/ar.json',
            'https://raw.githubusercontent.com/28-create/convertisseur-clavier/master/lang-packs/ar.json',
        ),
    },
    {
        'id': 'el',
        'version': '1.0.0',
        'name': {'fr': 'Grec (Standard)', 'en': 'Greek (Standard)', 'he': '\u05d9\u05d5\u05d5\u05e0\u05d9\u05ea'},
        'nativeName': '\u0395\u03bb\u03bb\u03b7\u03bd\u03b9\u03ba\u03ac',
        'badge': 'EL',
        'script': 'greek',
        'rtl': False,
        'size': 4564,
        'sha256': '7c0a820b3ea2e747c8ee1fbbf5f1767bc2aa6c7ce9e0b51c2050fce70c9a4281',
        'urls': (
            'https://28-create.github.io/convertisseur-clavier/lang-packs/el.json',
            'https://raw.githubusercontent.com/28-create/convertisseur-clavier/master/lang-packs/el.json',
        ),
    },
    {
        'id': 'uk',
        'version': '1.0.0',
        'name': {'fr': 'Ukrainien', 'en': 'Ukrainian', 'he': '\u05d0\u05d5\u05e7\u05e8\u05d0\u05d9\u05e0\u05d9\u05ea'},
        'nativeName': '\u0423\u043a\u0440\u0430\u0457\u043d\u0441\u044c\u043a\u0430',
        'badge': 'UK',
        'script': 'cyrillic',
        'rtl': False,
        'size': 6329,
        'sha256': 'fa0eae01f154345130da3b51fe90d308075a387551c2023968fc50b30de6d1f7',
        'urls': (
            'https://28-create.github.io/convertisseur-clavier/lang-packs/uk.json',
            'https://raw.githubusercontent.com/28-create/convertisseur-clavier/master/lang-packs/uk.json',
        ),
    },
    {
        'id': 'de',
        'version': '1.0.0',
        'name': {'fr': 'Allemand (QWERTZ)', 'en': 'German (QWERTZ)', 'he': '\u05d2\u05e8\u05de\u05e0\u05d9\u05ea (QWERTZ)'},
        'nativeName': 'Deutsch',
        'badge': 'DE',
        'script': 'latin',
        'rtl': False,
        'size': 2888,
        'sha256': '4e3b7e61bec77e650ec924431c7caccba39a7cd8544ad354adc56589075c7768',
        'urls': (
            'https://28-create.github.io/convertisseur-clavier/lang-packs/de.json',
            'https://raw.githubusercontent.com/28-create/convertisseur-clavier/master/lang-packs/de.json',
        ),
    },
    {
        'id': 'es',
        'version': '1.0.0',
        'name': {'fr': 'Espagnol (QWERTY ES)', 'en': 'Spanish (QWERTY ES)', 'he': '\u05e1\u05e4\u05e8\u05d3\u05d9\u05ea'},
        'nativeName': 'Espa\u00f1ol',
        'badge': 'ES',
        'script': 'latin',
        'rtl': False,
        'size': 2922,
        'sha256': '9d797b092bb6119e69d971124c1080127d1ff1c349a11721a59c033fb26f3f0a',
        'urls': (
            'https://28-create.github.io/convertisseur-clavier/lang-packs/es.json',
            'https://raw.githubusercontent.com/28-create/convertisseur-clavier/master/lang-packs/es.json',
        ),
    },
)

CATALOG_BY_ID = {entry['id']: entry for entry in CATALOG}


def packs_dir(override=None):
    if override:
        return os.path.abspath(os.path.expanduser(override))
    env = os.environ.get(PACKS_ENV)
    if env:
        return os.path.abspath(os.path.expanduser(env))
    base = os.environ.get('LOCALAPPDATA') or os.environ.get('APPDATA')
    if not base:
        base = (os.environ.get('XDG_CONFIG_HOME')
                or os.path.join(os.path.expanduser('~'), '.config'))
    return os.path.join(base, 'ConvertisseurClavier', 'lang-packs')


def _safe_pack_id(pack_id):
    if not isinstance(pack_id, str) or not _ID_RE.match(pack_id):
        raise ValueError('identifiant de pack invalide : %r' % (pack_id,))
    return pack_id


def pack_path(pack_id, folder=None):
    pid = _safe_pack_id(pack_id)
    return os.path.join(packs_dir(folder), pid + '.json')


def validate_pack(raw_bytes, expected_sha256=None):
    """Valide un pack JSON brut (taille, SHA-256 optionnel, structure, modele)."""
    if not isinstance(raw_bytes, (bytes, bytearray)):
        raise ValueError('contenu binaire attendu')
    if len(raw_bytes) == 0 or len(raw_bytes) > MAX_PACK_BYTES:
        raise ValueError('taille de pack invalide : %d' % len(raw_bytes))
    if expected_sha256:
        got = hashlib.sha256(raw_bytes).hexdigest()
        if got != expected_sha256.lower():
            raise ValueError('empreinte SHA-256 invalide (%s != %s)'
                             % (got[:16], expected_sha256[:16]))
    data = json.loads(raw_bytes.decode('utf-8'))
    if not isinstance(data, dict):
        raise ValueError('pack JSON non objet')
    pid = _safe_pack_id(data.get('id'))
    maps = data.get('maps')
    if not isinstance(maps, dict):
        raise ValueError('tables manquantes')
    for key in ('qwToLang', 'langToQw', 'azToLang', 'langToAz'):
        tbl = maps.get(key)
        if not isinstance(tbl, dict) or not tbl:
            raise ValueError('table %s invalide' % key)
        for k, v in tbl.items():
            if not isinstance(k, str) or len(k) != 1 or not isinstance(v, str) or not v:
                raise ValueError('entree invalide dans %s' % key)
    model = data.get('model')
    if not isinstance(model, dict):
        raise ValueError('modele manquant')
    alpha = model.get('alpha')
    scale = model.get('scale')
    offset = model.get('offset')
    order = model.get('order', 2)
    b64 = model.get('b64')
    if (not isinstance(alpha, str) or len(alpha) < 10
            or not isinstance(scale, int) or scale <= 0
            or not isinstance(offset, int)
            or order not in (2, 3)
            or not isinstance(b64, str)):
        raise ValueError('parametres de modele invalides')
    table = base64.b64decode(b64)
    if len(table) != len(alpha) ** order:
        raise ValueError('taille de table modele incoherente')
    script_re = None
    sr = data.get('scriptRegex') or ''
    if sr:
        if not isinstance(sr, str) or len(sr) > 128 or not _SAFE_SCRIPT_RE.match(sr):
            raise ValueError('scriptRegex non autorise (classe Unicode simple attendue)')
        script_re = re.compile(sr)
    return {
        'id': pid,
        'version': str(data.get('version') or '1.0.0'),
        'name': data.get('name') or {'fr': pid, 'en': pid, 'he': pid},
        'nativeName': str(data.get('nativeName') or pid),
        'badge': str(data.get('badge') or pid.upper()),
        'script': str(data.get('script') or 'latin'),
        'scriptRegex': sr,
        'script_re': script_re,
        'rtl': bool(data.get('rtl')),
        'maps': {
            'qwToLang': dict(maps['qwToLang']),
            'langToQw': dict(maps['langToQw']),
            'azToLang': dict(maps['azToLang']),
            'langToAz': dict(maps['langToAz']),
        },
        'trans': {
            k: str.maketrans(maps[k])
            for k in ('qwToLang', 'langToQw', 'azToLang', 'langToAz')
        },
        'model': {
            'alpha': alpha,
            'alpha_idx': {ch: i for i, ch in enumerate(alpha)},
            'scale': scale,
            'offset': offset,
            'order': order,
            'table': table,
        },
        'examples': list(data.get('examples') or ()),
    }


def list_installed(folder=None):
    """Rend la liste triee des identifiants de packs installes localement."""
    d = packs_dir(folder)
    if not os.path.isdir(d):
        return []
    out = []
    for name in os.listdir(d):
        if name.endswith('.json'):
            pid = name[:-5]
            if _ID_RE.match(pid):
                out.append(pid)
    return sorted(out)


def load_pack(pack_id, folder=None):
    """Charge un pack installe localement (verifie SHA-256 si dans le catalogue)."""
    pid = _safe_pack_id(pack_id)
    path = pack_path(pid, folder)
    if not os.path.isfile(path):
        return None
    try:
        with open(path, 'rb') as f:
            raw = f.read(MAX_PACK_BYTES + 1)
        entry = CATALOG_BY_ID.get(pid)
        expected = entry['sha256'] if entry else None
        pack = validate_pack(raw, expected_sha256=expected)
        if pack['id'] != pid:
            return None
        return pack
    except Exception:
        return None


def load_all_installed(folder=None):
    """Charge tous les packs installes dans un dict {id: pack}."""
    packs = {}
    for pid in list_installed(folder):
        p = load_pack(pid, folder)
        if p is not None:
            packs[pid] = p
    return packs


def _write_atomic(path, raw_bytes):
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    tmp = path + '.tmp'
    try:
        with open(tmp, 'wb') as f:
            f.write(raw_bytes)
        if os.name == 'posix':
            try:
                os.chmod(tmp, 0o600)
            except OSError:
                pass
        os.replace(tmp, path)
    except Exception:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass
        raise


def install_from_bytes(raw_bytes, expected_sha256=None, folder=None):
    """Valide et installe un pack depuis son contenu brut."""
    pack = validate_pack(raw_bytes, expected_sha256=expected_sha256)
    dest = pack_path(pack['id'], folder)
    _write_atomic(dest, raw_bytes)
    return pack


def install_from_file(src_path, folder=None):
    """Installe un pack JSON local (import hors ligne)."""
    with open(src_path, 'rb') as f:
        raw = f.read(MAX_PACK_BYTES + 1)
    entry = None
    try:
        pid = json.loads(raw.decode('utf-8')).get('id')
        entry = CATALOG_BY_ID.get(pid)
    except Exception:
        pass
    expected = entry['sha256'] if entry else None
    return install_from_bytes(raw, expected_sha256=expected, folder=folder)


def download_pack(pack_id, folder=None, urls=None, timeout=15):
    """Telecharge un pack depuis HTTPS, verifie SHA-256 et l'installe."""
    pid = _safe_pack_id(pack_id)
    entry = CATALOG_BY_ID.get(pid)
    if not entry and not urls:
        raise ValueError('pack inconnu dans le catalogue : %s' % pid)
    cand_urls = list(urls) if urls else list(entry['urls'])
    expected_sha = entry['sha256'] if entry else None
    last_err = None
    for url in cand_urls:
        if not isinstance(url, str) or not url.startswith('https://'):
            raise ValueError('URL non HTTPS refusee : %r' % (url,))
        try:
            req = urllib.request.Request(
                url, headers={'User-Agent': 'ConvertisseurClavier/2.0'})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read(MAX_PACK_BYTES + 1)
            return install_from_bytes(raw, expected_sha256=expected_sha,
                                      folder=folder)
        except Exception as e:
            last_err = e
    raise RuntimeError('Telechargement impossible pour %s : %s'
                       % (pid, last_err))


def remove_pack(pack_id, folder=None):
    """Supprime un pack installe. Rend True si supprime, False si absent."""
    path = pack_path(pack_id, folder)
    if not os.path.isfile(path):
        return False
    os.remove(path)
    return True


def score_pack_text(pack, text):
    """Calcule la vraisemblance moyenne d'un texte sous le modele d'un pack."""
    m = pack['model']
    idx = m['alpha_idx']
    order = m['order']
    s = str(text).lower()
    norm = []
    prev_sp = True
    for ch in s:
        if ch in idx and ch != ' ':
            norm.append(ch)
            prev_sp = False
        elif not prev_sp:
            norm.append(' ')
            prev_sp = True
    t = ''.join(norm).strip()
    if len(t) < order:
        return None
    v = len(m['alpha'])
    table = m['table']
    inv_scale = 1.0 / m['scale']
    offset = m['offset']
    acc = 0.0
    if order == 2:
        prev = idx[t[0]]
        for ch in t[1:]:
            cur = idx[ch]
            acc += table[prev * v + cur] * inv_scale - offset
            prev = cur
        return acc / (len(t) - 1)
    v2 = v * v
    p0 = idx[t[0]]
    p1 = idx[t[1]]
    for ch in t[2:]:
        p2 = idx[ch]
        acc += table[p0 * v2 + p1 * v + p2] * inv_scale - offset
        p0, p1 = p1, p2
    return acc / (len(t) - 2)


def convert_with_pack(text, pack, direction, layout='azerty'):
    """Convertit un texte avec un pack telecharge.

    direction: 'toLang' (latin -> langue) ou 'fromLang' (langue -> latin).
    layout: 'azerty' ou 'qwerty'.
    """
    if direction == 'toLang':
        key = 'azToLang' if layout == 'azerty' else 'qwToLang'
    else:
        key = 'langToAz' if layout == 'azerty' else 'langToQw'
    return text.translate(pack['trans'][key])
