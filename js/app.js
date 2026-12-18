/* jp-3309: countdown. The register dialog comes in step 4. */
(function () {
  'use strict';

  /* ── countdown: decorative, restarts at 23:59:59 on every load ── */
  var left = 24 * 3600 - 1;
  var tH = document.querySelector('[data-t="h"]');
  var tM = document.querySelector('[data-t="m"]');
  var tS = document.querySelector('[data-t="s"]');
  function pad(n) { return (n < 10 ? '0' : '') + n; }
  function tick() {
    tH.textContent = pad(Math.floor(left / 3600));
    tM.textContent = pad(Math.floor(left / 60) % 60);
    tS.textContent = pad(left % 60);
    if (left > 0) left -= 1;
  }
  tick();
  setInterval(tick, 1000);
}());
