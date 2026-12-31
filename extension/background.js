// Service worker : menu clic droit + raccourci clavier, injection a la demande
// via activeTab + scripting (aucun acces permanent <all_urls>).
'use strict';

const DIRECTION_BY_MENU = {
  'conv-auto': 'auto',
  'conv-he': 'toHe',
  'conv-fr': 'toFr',
};

function msg(key, fallback) {
  try {
    const val = chrome.i18n && chrome.i18n.getMessage && chrome.i18n.getMessage(key);
    return val || fallback;
  } catch {
    return fallback;
  }
}

function createMenus() {
  const ignoreErr = () => { void chrome.runtime.lastError; };
  chrome.contextMenus.removeAll(() => {
    void chrome.runtime.lastError;
    chrome.contextMenus.create({
      id: 'conv-auto',
      title: msg('menuAuto', 'Convertir la sélection'),
      contexts: ['selection'],
    }, ignoreErr);
    chrome.contextMenus.create({
      id: 'conv-he',
      title: msg('menuHe', 'Convertir en hébreu'),
      contexts: ['selection'],
    }, ignoreErr);
    chrome.contextMenus.create({
      id: 'conv-fr',
      title: msg('menuFr', 'Convertir en latin'),
      contexts: ['selection'],
    }, ignoreErr);
  });
}

chrome.runtime.onInstalled.addListener(createMenus);
chrome.runtime.onStartup.addListener(createMenus);

async function injectScripts(tabId, frameId) {
  if (!chrome.scripting || !chrome.scripting.executeScript) return;
  const target = typeof frameId === 'number'
    ? { tabId, frameIds: [frameId] }
    : { tabId, allFrames: true };
  try {
    await chrome.scripting.executeScript({
      target,
      files: ['js/core.js', 'content.js'],
    });
  } catch {
    // Pages protegees (chrome://, Web Store, PDF, etc.) : echec attendu.
  }
}

async function sendToTab(tabId, direction, frameId, fallbackText) {
  const stored = await chrome.storage.local.get('settings');
  const overrides = (direction === 'toHe' || direction === 'toFr')
    ? { mode: 'hebrew', direction }
    : { direction };
  const opts = Object.assign(
    { layout: 'azerty', mode: 'hebrew', direction: 'auto', latinDir: 'toAz' },
    stored.settings || {},
    overrides
  );
  await injectScripts(tabId, frameId);
  const payload = {
    type: 'conv-selection',
    opts,
    fallbackText: typeof fallbackText === 'string' ? fallbackText : '',
  };
  const done = () => {
    // Onglet sans content script (chrome://, Web Store, PDF...) : rien a faire.
    void chrome.runtime.lastError;
  };
  if (typeof frameId === 'number') {
    chrome.tabs.sendMessage(tabId, payload, { frameId }, done);
  } else {
    chrome.tabs.sendMessage(tabId, payload, done);
  }
}

chrome.contextMenus.onClicked.addListener((info, tab) => {
  if (!tab || tab.id == null) return;
  const direction = DIRECTION_BY_MENU[info.menuItemId];
  if (!direction) return;
  sendToTab(tab.id, direction, info.frameId, info.selectionText || '');
});

chrome.commands.onCommand.addListener((command, tab) => {
  if (command !== 'convert-selection') return;
  if (tab && tab.id != null) {
    sendToTab(tab.id, 'auto');
    return;
  }
  if (chrome.tabs && chrome.tabs.query) {
    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
      void chrome.runtime.lastError;
      if (tabs && tabs[0] && tabs[0].id != null) {
        sendToTab(tabs[0].id, 'auto');
      }
    });
  }
});
