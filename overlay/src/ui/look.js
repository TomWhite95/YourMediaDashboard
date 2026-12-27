'use strict';
// Before anything is drawn: dark when the dashboard is.
document.documentElement.dataset.look = new URLSearchParams(location.search).get('look') === 'dark' ? 'dark' : 'light';
