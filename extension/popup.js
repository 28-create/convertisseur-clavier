// Popup : convertit a la volee, localise en FR/EN/HE (RTL) et memorise les reglages.
'use strict';

function msg(key, fallback) {
  try {
    const val = chrome.i18n && chrome.i18n.getMessage && chrome.i18n.getMessage(key);
    return val || fallback;
  } catch {
    return fallback;
  }
}

function applyLocale() {
  try {
    const uiLang = (chrome.i18n && chrome.i18n.getUILanguage && chrome.i18n.getUILanguage()) || 'fr';
    const shortLang = uiLang.slice(0, 2).toLowerCase();
    document.documentElement.lang = shortLang;
    document.documentElement.dir = shortLang === 'he' ? 'rtl' : 'ltr';
  } catch {}
  document.querySelectorAll('[data-i18n]').forEach((el) => {
    const key = el.getAttribute('data-i18n');
    const txt = msg(key, '');
    if (txt) el.textContent = txt;
  });
}

const els = {
  mode: document.getElementById('mode'),
  layout: document.getElementById('layout'),
  layoutRow: document.getElementById('layoutRow'),
  input: document.getElementById('input'),
  output: document.getElementById('output'),
  copy: document.getElementById('copy'),
  status: document.getElementById('status'),
};

let settings = Object.assign({}, Conv.DEFAULTS);
let statusTimer = 0;

function modeValue(s) {
  if (s.mode === 'latin') {
    return s.latinDir === 'toQw' ? 'latin/toQw' : 'latin/toAz';
  }
  if (s.direction === 'toHe' || s.direction === 'toFr') {
    return 'hebrew/' + s.direction;
  }
  return 'hebrew/auto';
}

function optsFromUI() {
  const parts = els.mode.value.split('/');
  const mode = parts[0] === 'latin' ? 'latin' : 'hebrew';
  const dir = parts[1];
  return {
    layout: els.layout.value === 'qwerty' ? 'qwerty' : 'azerty',
    mode,
    direction: mode === 'hebrew' ? dir : 'auto',
    latinDir: mode === 'latin' ? dir : 'toAz',
  };
}

function convert() {
  const out = Conv.convertText(els.input.value, optsFromUI());
  els.output.textContent = out;
  els.output.dir = /[\u0590-\u05FF]/.test(out) ? 'rtl' : 'ltr';
  els.output.classList.toggle('empty', !out);
  els.copy.disabled = !out;
}

function save() {
  try {
    if (typeof chrome !== 'undefined' && chrome.storage && chrome.storage.local) {
      chrome.storage.local.set({ settings: optsFromUI() });
    }
  } catch {}
}

function flash(text, copied) {
  els.status.textContent = text;
  els.copy.classList.toggle('is-copied', !!copied);
  clearTimeout(statusTimer);
  statusTimer = setTimeout(() => {
    els.status.textContent = '';
    els.copy.classList.remove('is-copied');
  }, 1600);
}

async function copy() {
  const text = els.output.textContent;
  if (!text) return;
  try {
    await navigator.clipboard.writeText(text);
    flash(msg('statusCopied', 'Copié !'), true);
  } catch {
    flash(msg('statusCopyFail', 'Copie impossible.'), false);
  }
}

function syncLayoutRow() {
  els.layoutRow.hidden = optsFromUI().mode === 'latin';
}

els.mode.addEventListener('change', () => {
  syncLayoutRow();
  convert();
  save();
});

els.layout.addEventListener('change', () => {
  convert();
  save();
});

els.input.addEventListener('input', convert);
els.copy.addEventListener('click', copy);

els.input.addEventListener('keydown', (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
    e.preventDefault();
    copy();
  }
});

applyLocale();
if (typeof chrome !== 'undefined' && chrome.storage && chrome.storage.local) {
  chrome.storage.local.get('settings').then((stored) => {
    settings = Conv.normalizeOptions(stored.settings || {});
    els.mode.value = modeValue(settings);
    els.layout.value = settings.layout;
    syncLayoutRow();
    convert();
    els.input.focus();
  });
} else {
  syncLayoutRow();
  convert();
}
