# CREO frontend

React 19 + Vite client for the CREO backend. No CSS framework and no router
dependency: styles live in `src/styles.js` + `src/index.css`, routing is a tiny
hash router (`#/gallery`, `#/share/<batch>`), so review links work on any static
host.

```
src/
├── api.js                 single HTTP client (base URL from VITE_API_URL)
├── auth/                  AuthProvider + useAuth (JWT in localStorage)
├── hooks/                 useHashRoute, useObjectUrl
├── lib/spec.js            pure form -> spec helpers (unit-tested)
├── components/            AssetPanel, BriefForm, ResultsPanel, ComplianceMeter,
│                          ComplianceAudit, VariationsGrid, PaletteBar, FormatPicker,
│                          ImageEditorModal, ui primitives
└── pages/                 Workspace, Gallery, Share, AIStudio, Docs, Login, Register
```

## Develop

```bash
npm ci
cp .env.example .env        # point VITE_API_URL at your backend
npm run dev                 # http://localhost:5173
npm run lint
npm test
npm run build               # dist/
```

## Container

```bash
docker build -t creo-frontend --build-arg VITE_API_URL=http://localhost:8000 .
docker run -p 3000:3000 creo-frontend
```
