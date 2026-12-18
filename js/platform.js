/* Demo stand-in for the casino platform script. The real file is not in this
   repository; it ships only in the client's zip.

   Same contract as the real one: window.JPPlatform.register({ method: 'email' | 'phone', email | phone, password, promos })
   - on success the real script sends the player to the casino, so the promise never settles;
   - on failure it rejects with an Error (message, .server text for the player, .key).

   This demo makes no network call. On a valid form it swaps the form for a note
   and, like the real one, never settles. */
(function () {
  'use strict';

  var busy = false;

  function register(f) {
    if (busy) return new Promise(function () {});
    busy = true;
    void f;   // email or phone sign-up alike: nothing is sent anywhere
    return new Promise(function () {
      setTimeout(function () {
        var form = document.getElementById('form');
        var note = document.getElementById('demo');
        form.hidden = true;
        note.textContent = 'Demo: sign-up works once published.';
        note.hidden = false;
        note.focus();
      }, 600);
    });
  }

  window.JPPlatform = { register: register };
}());
