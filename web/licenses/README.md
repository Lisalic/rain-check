# Bundled third-party files

Everything is served from this app. The pages make no requests to other servers.

| File | From | Licence |
|---|---|---|
| `fonts/mona-sans-latin-wdth-normal.woff2` | Mona Sans, npm `@fontsource-variable/mona-sans` 6.0.1, unchanged | SIL Open Font License 1.1: [text](mona-sans-OFL.txt) |
| `components/us-shapes.json` | npm `us-atlas` 3.0.1, `states-albers-10m.json`: outline and state borders of the lower 48, made with `scripts/make-us-shapes.mjs` | ISC: [text](us-atlas-ISC.txt). The shapes come from the US Census Bureau and are in the public domain |

`topojson-client` 3.1.0 (ISC) was used once to make the shapes and is not shipped. City positions are the ones the quote page already had.
