# Shrinkhala React interface

This Vite + React application is the presentation UI. It can run in two modes:

- **Recorded mode:** loads the tracked historical fixture and runs without FastAPI.
- **Controlled API mode:** starts a new deterministic demonstration through the local FastAPI server.

The interface intentionally labels deterministic agents, in-memory blockchain events and simulated historical corroboration. It does not connect to Supabase or expose service-role credentials.

## Local preview

From the repository root, create a virtual environment and install the optional API dependencies:

```bash
python -m pip install -e ".[test,api]"
```

Terminal 1 — API:

```bash
python -m shrinkhala_api
```

Terminal 2 — React:

```bash
cd frontend-react
npm install
npm run dev
```

Open http://127.0.0.1:5173. The Vite development server proxies `/api` calls to FastAPI at http://127.0.0.1:8000.

## Static build

```bash
cd frontend-react
npm run build
```

The output is `frontend-react/dist/`. It can be hosted as ordinary static files. When that folder exists, the FastAPI app can also serve it at `/`.

## Local-demo security boundary

The API keeps demo sessions in process memory and has no user authentication. Run it bound to `127.0.0.1` only. Do not expose this demo API publicly or add real user/audit data until authentication, authorization, retention and durable storage have been implemented.
