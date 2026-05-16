# Train Times Board

Live train departures from a configurable origin to a list of destinations,
sourced from the Realtime Trains API.

## Setup

1. Copy `.env.example` to `.env` and fill in your RTT credentials.
2. Run with Docker Compose:
   ```bash
   docker compose up --build
   ```
3. Open `http://localhost:8080`.

## Development

### Server
```bash
cd server
uv sync
uv run uvicorn --factory app.main:create_app --reload
```

### Client
```bash
cd client
npm install
npm run dev
```
