# Self-hosted fonts

The interface self-hosts its three typefaces through Fontsource packages, which
bundle the web-font files and their licences in `node_modules` and ship them in
the Vite build. No font is requested from a CDN at runtime.

| Role | Family | Weights used | Package | Licence |
|---|---|---|---|---|
| Display and section headings | Space Grotesk | 700 | `@fontsource/space-grotesk` | SIL Open Font License 1.1 |
| Body, controls, labels | Commissioner | 400, 500, 600, 700 | `@fontsource/commissioner` | SIL Open Font License 1.1 |
| API routes, types, timers, hashes | IBM Plex Mono | 400, 500, 600 | `@fontsource/ibm-plex-mono` | SIL Open Font License 1.1 |

The licence text for each family is available in its Fontsource package
(`node_modules/@fontsource/<family>/LICENSE`) and is distributed with the build
output by the bundler. The weight imports live in `src/main.tsx`.
