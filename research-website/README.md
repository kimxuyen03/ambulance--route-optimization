# COSE202 Group 9 — Research Website

Standalone React + TypeScript website. It lives in this folder and does not replace the existing FastAPI planner.

## Run locally

1. Install Node.js LTS.
2. From this folder run `npm install`.
3. Run `npm run dev`.
4. Open the local URL Vite prints (normally http://127.0.0.1:5173).

The Interactive Demo uses the existing FastAPI endpoints. Start the current backend from the repository root in a second terminal using the root README instructions. Vite proxies /api to http://127.0.0.1:8000 during development. Without a running backend, research pages remain available and the demo explains that the API is unavailable rather than showing a fabricated route.

## Build and preview

Run `npm run build`, then `npm run preview`. The production static output is in `dist/`.

## API configuration

By default the frontend sends same-origin /api requests. For a separately hosted backend, copy .env.example to .env and set VITE_API_BASE_URL. Configure backend CORS or a same-origin reverse proxy. See ../docs/INTERFACE.md for the actual API contract. Do not assume a public backend is deployed.

Current interactive API supports A* and Dijkstra, objectives distance/time, three test cases and traffic-event scenarios. Weighted A* and A*-ML appear in the research benchmark but are not offered as live demo options.

## Editing

- Research numbers and source links: src/data.ts
- Research pages and text: src/App.tsx
- Interactive map/API: src/Demo.tsx
- Styling: src/styles.css
- API development proxy: vite.config.ts

## Data provenance and integrity

Displayed main benchmark and RQ2 metrics are sourced from branch feature/D06-summary and its frozen summary CSVs. D06 reports technical validation PASS, while team review is pending. Runtime/expansion denominators include completed no-route runs; ETA and gap use reachable runs only. Values are rounded for display; source CSVs remain authoritative.

The frozen graph is approved for D05 research benchmark use only. Traffic speed assumptions and closures are simulated. Results do not establish actual emergency response performance, clinical outcomes or deployment readiness.

The paper/report link is intentionally left blank until the group supplies a final reviewed document.

## Deployment

Build with npm run build and publish dist/ to a static host. To keep the interactive demo working publicly, also deploy the FastAPI backend and configure /api reverse proxy or VITE_API_BASE_URL plus CORS. OpenStreetMap tiles need internet access and attribution must remain visible.

Do not merge task branches into main merely to publish this website. Keep website work in feature/research-website.
