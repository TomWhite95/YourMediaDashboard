'use strict';
// Bridge for the app's own windows (badge, toolbar, settings). Your website never gets this preload.
const { contextBridge, ipcRenderer } = require('electron');
const INVOKE = ['state', 'toggle', 'hide', 'badge-hover', 'toast-hover', 'toast-dismiss', 'close-settings', 'settings', 'nav', 'set-opacity',
  'get-config', 'set-config', 'record-combo', 'open-external', 'diagnose', 'badge-drag', 'badge-reset', 'badge-for', 'place-own', 'place-set', 'place-forget', 'badge-toggle', 'clear-badge', 'clear-cache', 'toast-test', 'new-layout', 'bar-out', 'friend-test', 'friend-check', 'sound-test',
  'setup', 'setup-later', 'setup-done', 'signed-in', 'game-now', 'game-pick', 'game-link', 'game-never', 'game-later', 'game-forget', 'game-how', 'game-allow', 'left-alone', 'pause-list', 'pause-game', 'pause-seen', 'border-forget'];
const EVENTS = ['state', 'pad', 'error', 'navtip', 'toasts', 'bar', 'pressed', 'games', 'borderless', 'mouse', 'padkey', 'pausing', 'places', 'hud', 'dare'];
contextBridge.exposeInMainWorld('gso', {
  invoke: (ch, ...args) => { if (!INVOKE.includes(ch)) throw new Error('unknown channel'); return ipcRenderer.invoke('gso:' + ch, ...args); },
  on: (ch, cb) => {
    if (!EVENTS.includes(ch)) throw new Error('unknown event');
    const h = (_e, d) => cb(d); ipcRenderer.on('gso:' + ch, h);
    return () => ipcRenderer.removeListener('gso:' + ch, h);
  }
});
