# GitHub Webhook Event Tracker

A real-time GitHub activity tracking system that captures webhook events from a GitHub repository and displays them in a live-updating dark-mode UI. The system consists of a Flask backend that receives webhook events, stores them in MongoDB, and a polling frontend that displays the activity feed every 15 seconds.

## Architecture

```mermaid
flowchart LR
    A["action-repo<br/>(GitHub)"] -- "Push / PR / Merge" --> B["GitHub<br/>Webhook Service"]
    B -- "HTTP POST<br/>+ HMAC Signature" --> C["Flask Backend<br/>(webhook-repo)"]
    C -- "Upsert" --> D["MongoDB"]
    D -- "GET /events<br/>(poll every 15s)" --> E["Frontend UI"]
```

```
action-repo (GitHub Repository)
    ↓ Webhook Events (push · pull_request)
GitHub Webhook Service
    ↓ HTTP POST + X-Hub-Signature-256
Flask Webhook Receiver (webhook-repo)
    ↓ Parse → Classify → Upsert
MongoDB
    ↓ GET /events (poll every 15 s)
Frontend UI (dark-mode activity feed)
```

## Features

- **Real-time Event Tracking** — Captures PUSH, PULL\_REQUEST, and MERGE events
- **HMAC-SHA256 Verification** — Rejects unsigned or tampered webhook payloads
- **Idempotent Deduplication** — Compound `(request_id, action)` upsert prevents duplicates
- **Live Dark-Mode UI** — Auto-refreshing activity feed with glassmorphism, animations, and color-coded events
- **Graceful Error Handling** — Falls back to last successful data on poll failure

## Supported Events

| Event | Trigger | Display Format |
|-------|---------|----------------|
| **PUSH** | Commits pushed to any branch | `"{author}" pushed to "{branch}" on {timestamp}` |
| **PULL\_REQUEST** | PR opened | `"{author}" submitted a pull request from "{head}" to "{base}" on {timestamp}` |
| **MERGE** | PR merged and closed | `"{author}" merged branch "{head}" to "{base}" on {timestamp}` |

### Event Classification Decision Tree

```
X-GitHub-Event header
    ├── "push"           → action = PUSH
    └── "pull_request"
            ├── action="opened"                 → PULL_REQUEST
            ├── action="closed" + merged=true   → MERGE
            └── anything else                   → ignored (200 OK)
```

## Prerequisites

- Python 3.8+
- MongoDB (local or [MongoDB Atlas](https://www.mongodb.com/atlas))
- A GitHub repository to monitor (`action-repo`)
- [ngrok](https://ngrok.com/) for local development

## Installation

### 1. Clone & enter the repo

```bash
git clone <webhook-repo-url>
cd webhook-repo
```

### 2. Virtual environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment

```bash
cp .env.example .env
```

Edit `.env`:

```env
MONGO_URI=mongodb://localhost:27017/github_events
GITHUB_WEBHOOK_SECRET=your_webhook_secret_here
FLASK_SECRET_KEY=your_flask_secret_here
FLASK_PORT=5000
```

### 5. Start MongoDB

**Local:**
```bash
mongod
```

**Atlas:** Create a free cluster at [mongodb.com/atlas](https://www.mongodb.com/atlas), grab the connection string, and set it as `MONGO_URI`.

## Running the Application

### Local Development (with ngrok)

1. **Start Flask**

   ```bash
   python app.py
   ```

   → `http://localhost:5000`

2. **Expose via ngrok**

   ```bash
   ngrok http 5000
   ```

   Copy the `https://xxxx.ngrok.io` URL.

3. **Register webhook in GitHub**

   - Go to `action-repo` → **Settings → Webhooks → Add webhook**
   - **Payload URL:** `https://xxxx.ngrok.io/webhook`
   - **Content type:** `application/json`
   - **Secret:** same value as `GITHUB_WEBHOOK_SECRET`
   - **Events:** Select *Pushes* and *Pull requests*
   - Click **Add webhook**

4. **Test it**

   Visit `http://localhost:5000` and trigger events in your `action-repo`:

   - **PUSH:** commit & push to any branch
   - **PULL\_REQUEST:** open a new PR
   - **MERGE:** merge a PR via the GitHub UI

   Events appear in the UI within 15 seconds.

### Production Deployment

Deploy to any Python-friendly platform (Render, Railway, Heroku, etc.):

1. Provision a MongoDB Atlas cluster
2. Set environment variables in the hosting dashboard
3. Deploy the app
4. Update the GitHub webhook URL to your production endpoint

## API Reference

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/` | Serves the main UI |
| `POST` | `/webhook` | GitHub webhook receiver (signature-verified) |
| `GET` | `/events` | Returns JSON array of events (supports `?limit=N`, max 100) |
| `GET` | `/health` | Health check — `{"status": "healthy"}` |

## MongoDB Schema

| Field | Type | Description |
|-------|------|-------------|
| `_id` | ObjectID | Auto-generated |
| `request_id` | string | Commit SHA (push) or PR number (PR/merge) |
| `author` | string | GitHub username |
| `action` | string | `PUSH` · `PULL_REQUEST` · `MERGE` |
| `from_branch` | string | Source branch (= `to_branch` for push) |
| `to_branch` | string | Target branch |
| `timestamp` | string | Human-readable UTC datetime |

**Indexes:**
- `timestamp` descending — fast retrieval for the feed
- `(request_id, action)` unique — idempotent deduplication

## Project Structure

```
webhook-repo/
├── app.py                  # Flask entry point
├── config.py               # Env vars + MongoDB connection
├── requirements.txt        # Pinned dependencies
├── .env.example            # Template for environment config
├── .gitignore
├── routes/
│   ├── __init__.py
│   ├── webhook.py          # POST /webhook handler
│   └── events.py           # GET /events handler
├── models/
│   ├── __init__.py
│   └── event.py            # MongoDB model + helpers
├── utils/
│   ├── __init__.py
│   ├── signature.py        # HMAC-SHA256 verification
│   └── parser.py           # GitHub payload → document mapper
├── templates/
│   └── index.html          # Dark-mode UI with polling
├── static/
│   └── style.css           # Premium stylesheet
└── README.md
```

## Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `MONGO_URI` | Yes | — | MongoDB connection string |
| `GITHUB_WEBHOOK_SECRET` | Yes | — | Shared secret for HMAC verification |
| `FLASK_SECRET_KEY` | Yes | — | Flask application secret |
| `FLASK_PORT` | No | `5000` | Port to run on |

## Security

- **Signature verification** — Every webhook is validated via `X-Hub-Signature-256` (HMAC-SHA256)
- **No hardcoded secrets** — All sensitive values loaded from `.env`
- **Input validation** — Malformed payloads return `400`; bad signatures return `403`
- **XSS protection** — UI escapes all dynamic output before rendering

## Testing

### Manual (end-to-end)

```bash
# 1. Push event
echo "test" >> test.txt && git add . && git commit -m "test push" && git push

# 2. Pull request — create via GitHub UI

# 3. Merge — merge the PR via GitHub UI
```

### Simulated (curl)

```bash
# Push event (replace <sig> with HMAC of the body using your secret)
curl -X POST http://localhost:5000/webhook \
  -H "Content-Type: application/json" \
  -H "X-GitHub-Event: push" \
  -H "X-Hub-Signature-256: sha256=<calculated_signature>" \
  -d '{
    "ref": "refs/heads/main",
    "pusher": {"name": "testuser"},
    "commits": [{"id": "abc123def456", "timestamp": "2025-01-15T12:00:00Z"}]
  }'
```

## Troubleshooting

| Problem | Solution |
|---------|----------|
| Webhook not received | Check ngrok is running; verify secret matches; check GitHub delivery logs |
| MongoDB connection error | Confirm `mongod` is running; validate `MONGO_URI` format |
| UI not updating | Open browser console for errors; confirm `/events` returns data |
| Duplicate events | Already handled — upsert with `(request_id, action)` key |

## License

MIT
