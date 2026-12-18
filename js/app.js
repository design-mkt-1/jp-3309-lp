/* jp-3309: countdown, and the hero form until the register dialog (step 4). */
(function () {
  'use strict';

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

  /* ── hero form: never submits as a GET, so the email never lands in the URL ── */
  document.getElementById('start').addEventListener('submit', function (e) {
    e.preventDefault();
  });
}());
