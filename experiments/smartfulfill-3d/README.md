# SmartFulfill AI 3D Frontend Experiment

A standalone React, TypeScript, Vite and React Three Fiber prototype. The original Streamlit project and its data files are not used or modified by this experiment.

## Run locally

Requirements: Node.js 20.19+ (or 22.12+) and npm.

```powershell
cd experiments/smartfulfill-3d
npm install
npm run dev -- --host 127.0.0.1 --port 5174
```

Open http://127.0.0.1:5174. Stop the server with Ctrl+C in that terminal.

On Windows, you can instead double-click `start.bat` in this folder. It installs the isolated npm dependencies if needed, starts Vite, and opens the browser. Keep the terminal open while using the prototype; close it with Ctrl+C when finished. Do not open `index.html` directly from File Explorer: the page needs Vite to compile its React/TypeScript modules.

To verify a production build:

```powershell
npm run build
npm run preview
```

Preview uses port 4174. The Vite dev server is bound to localhost and uses port 5174.

## Deploy on Render

This folder includes `render.yaml` for a Render Static Site. In Render, create a Blueprint connected to this repository and set its Blueprint file path to `experiments/smartfulfill-3d/render.yaml`. The Blueprint builds from this folder with `npm ci && npm run build` and publishes `dist/`. Render requires the Blueprint and source files to exist in the connected Git repository before it can deploy them.

## Demo boundaries

All inventory, robot status, route, and analytics values are static illustrative data in `src/data.ts`. This project does not connect to the existing SQLite database, backend, robot simulator, YOLO detector, or Streamlit state. The image input only previews a selected image in the local browser tab; it does not upload or run inference.

The original application is available at https://ml-cca-mxhriosdrzud3ekgxaha3x.streamlit.app/. Its eight screens are selected through Streamlit's sidebar and do not have independent deep-link URLs. Each screen card therefore links to the actual application and explains which sidebar screen to select.

## Scope

Everything for this prototype lives inside `experiments/smartfulfill-3d/`. It is a visual experiment, not an integrated replacement frontend. Three.js WebGL rendering has a lightweight map fallback for browsers without WebGL. Motion respects the operating system's reduced-motion preference.
