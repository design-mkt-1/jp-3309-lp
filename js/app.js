/* jp-3309: countdown, the register dialog and its form. */
(function () {
  'use strict';

  var $ = function (id) { return document.getElementById(id); };

  /* ── countdown: decorative, 03:00 on load, starts again at 03:00 after 00:00 ── */
  var FULL = 180;
  var left = FULL;
  var tM = document.querySelector('[data-t="m"]');
  var tS = document.querySelector('[data-t="s"]');
  function pad(n) { return (n < 10 ? '0' : '') + n; }
  function tick() {
    tM.textContent = pad(Math.floor(left / 60));
    tS.textContent = pad(left % 60);
    left = left > 0 ? left - 1 : FULL;
  }
  tick();
  setInterval(tick, 1000);

  /* ── register dialog ── */
  var reg = $('reg');
  var form = $('form');
  var email = $('email');
  var phone = $('phone');
  var password = $('password');
  var terms = $('terms');
  var formErr = $('form-err');
  var submit = form.querySelector('[type="submit"]');

  reg.querySelector('[data-close]').addEventListener('click', function () { reg.close(); });
  /* A click on the dimmed backdrop closes, like the X. Esc is the dialog's own. */
  reg.addEventListener('click', function (e) { if (e.target === reg) reg.close(); });
  /* Wherever focus was (the email field on Enter), it goes back to the CTA. */
  reg.addEventListener('close', function () { $('claim').focus(); });

  /* Hero form: never submits as a GET, so the email never lands in the URL.
     It opens the dialog with the email carried over. */
  $('start').addEventListener('submit', function (ev) {
    ev.preventDefault();
    email.value = $('start-email').value.trim();
    /* Opens on Email (owner, 2026-12-18); Phone is one tap away. */
    select('email');
    if (!reg.open) reg.showModal();
    (email.value ? password : email).focus();
  });

  /* ── Phone / Email tabs (WAI-ARIA tabs: arrows move and select, Home/End) ── */
  var tabs = [$('tab-phone'), $('tab-email')];
  var method = 'email';
  function select(name, focusTab) {
    method = name;
    tabs.forEach(function (t) {
      var on = t.id === 'tab-' + name;
      t.setAttribute('aria-selected', String(on));
      t.tabIndex = on ? 0 : -1;
      $(t.getAttribute('aria-controls')).hidden = !on;
      if (on && focusTab) t.focus();
    });
    setError(name === 'phone' ? 'email' : 'phone', '');   // no stale error on the hidden field
    showFormError('');
  }
  tabs.forEach(function (t, i) {
    t.addEventListener('click', function () { select(t.id.slice(4)); });
    t.addEventListener('keydown', function (e) {
      var k = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key];
      if (k === undefined) return;
      e.preventDefault();
      select(tabs[(k + tabs.length) % tabs.length].id.slice(4), true);
    });
  });

  /* ── form ── */
  var MSG = {
    required: 'This field is required',
    email: 'Please enter a valid email address',
    password: 'Password must be at least 8 characters',
    terms: 'Please confirm you are 18+ and accept the terms',
    phone: 'Please enter a valid phone number',
    exists: 'This email is already registered',
    existsPhone: 'This phone number is already registered',
    recaptcha: 'Unfortunately, we could not verify your identity. Please try registering using a different browser or device.',
    generic: 'Something went wrong. Please try again.'
  };
  var EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;   // IT's own rule (form-validations.js)

  /* UK mobile, typed as 07xxx xxxxxx or 7xxx xxxxxx (spaces, dashes, brackets and a
     pasted +44 / 0044 are fine): returns E.164 '+447xxxxxxxxx', or '' if it is not one. */
  function ukPhone(v) {
    var d = v.replace(/[\s().-]/g, '').replace(/^(\+|00)44/, '').replace(/^0/, '');
    return /^7\d{9}$/.test(d) ? '+44' + d : '';
  }

  function setError(name, text) {
    var field = form.querySelector('[data-field="' + name + '"]');
    var box = $(name + '-err');
    var input = $(name);
    field.classList.toggle('is-error', !!text);
    box.hidden = !text;
    box.querySelector('span').textContent = text || '';
    if (text) input.setAttribute('aria-invalid', 'true'); else input.removeAttribute('aria-invalid');
    form.classList.toggle('has-errors', !!form.querySelector('.field.is-error'));
  }
  function showFormError(text) {
    formErr.textContent = text || '';
    formErr.hidden = !text;
  }

  function validate() {
    var ok = true;
    if (method === 'email') {
      var e = email.value.trim();
      if (!e) { setError('email', MSG.required); ok = false; }
      else if (!EMAIL_RE.test(e)) { setError('email', MSG.email); ok = false; }
      else setError('email', '');
    } else {
      var n = phone.value.trim();
      if (!n) { setError('phone', MSG.required); ok = false; }
      else if (!ukPhone(n)) { setError('phone', MSG.phone); ok = false; }
      else setError('phone', '');
    }

    var p = password.value;
    if (!p) { setError('password', MSG.required); ok = false; }
    else if (p.length < 8) { setError('password', MSG.password); ok = false; }
    else setError('password', '');

    if (!terms.checked) { setError('terms', MSG.terms); ok = false; }
    else setError('terms', '');
    return ok;
  }

  email.addEventListener('input', function () { setError('email', ''); showFormError(''); });
  phone.addEventListener('input', function () { setError('phone', ''); showFormError(''); });
  password.addEventListener('input', function () { setError('password', ''); showFormError(''); });
  terms.addEventListener('change', function () { setError('terms', ''); });

  var eye = $('eye');
  eye.addEventListener('click', function () {
    var show = password.type === 'password';
    password.type = show ? 'text' : 'password';
    eye.setAttribute('aria-pressed', String(show));
    eye.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
  });

  form.addEventListener('submit', function (ev) {
    ev.preventDefault();
    showFormError('');
    if (!validate()) {
      form.querySelector('.field.is-error input').focus();
      return;
    }
    submit.setAttribute('aria-busy', 'true');
    var f = { method: method, password: password.value, promos: $('promos').checked };
    if (method === 'email') f.email = email.value.trim(); else f.phone = ukPhone(phone.value);
    var id = $(method);
    window.JPPlatform.register(f)
      .catch(function (err) {
        submit.removeAttribute('aria-busy');
        if (err && err.key === 'exists') { setError(method, method === 'email' ? MSG.exists : MSG.existsPhone); id.focus(); return; }
        if (err && err.key === 'recaptcha') { showFormError(MSG.recaptcha); return; }
        /* as IT's template: the server's own message under the email / phone field */
        setError(method, (err && err.server) || MSG.generic);
        id.focus();
      });
  });
}());
