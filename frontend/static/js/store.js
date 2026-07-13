// Shared reactive state and small helpers used across components.
window.store = Vue.reactive({ user: null, ready: false });

window.flash = Vue.reactive({ text: '', kind: 'info' });
window.setFlash = function (text, kind) {
  window.flash.text = text;
  window.flash.kind = kind || 'info';
  setTimeout(() => { if (window.flash.text === text) window.flash.text = ''; }, 4000);
};

window.apiError = function (e) {
  return (e && e.response && e.response.data && e.response.data.error) || 'Something went wrong';
};

// Component registry — each component file adds to this.
window.Views = {};
