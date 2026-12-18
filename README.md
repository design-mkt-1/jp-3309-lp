# jp-3309-lp

Jackpot UK promo landing: "WAGER X10 / 200% UP TO £500 / EXCLUSIVE +120 FREE SPINS".
Email sign-up in a dialog; after sign-up the player lands logged in on the casino.

Design: Figma `2MyylxdZblfGnf05nQacUz`, page `164:1930`
(mobile `164:2721`, desktop `164:2549`, register form `164:1996`).

Plain HTML, CSS and JavaScript. No build step, no Node.

```bash
python -m http.server 8000           # http://127.0.0.1:8000
python tools/check.py </dev/null     # smoke at 390/320/1440
```

## Files

| file | what |
|---|---|
| `index.html` | the page: header, hero, footer |
| `css/main.css` | all styles; colours are the `:root` variables at the top |
| `js/app.js` | countdown (03:00, starts again after 00:00), hero form |
| `tools/check.py` | the one check (Playwright) |

## Notes

- The page on GitHub Pages is a demo: its sign-up does not reach any server.
  The client gets a separate zip for the casino's landing system.
- **Cache.** Every change to `css/main.css` or `js/app.js` bumps the `?v=` on
  both references in `index.html` (one shared value, e.g. `?v=20261218.1`).
- Fonts: Inter, Outfit 800 and Roboto, latin subsets from Google Fonts, all SIL OFL 1.1. `assets/fonts/OFL.txt` is the licence text with the Inter notice; Outfit and Roboto use the same licence.
- Footer legal text: "18+ only. Please gamble responsibly." until Jackpot's text arrives.
