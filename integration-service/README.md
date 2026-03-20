# Integration Service

Integration layer between OpenViking context database and MiroFish prediction engine.

## Features

- Data ingestion from Gmail, Slack, Notion, and Google Calendar
- Voice recording upload and transcription
- Prediction orchestration using MiroFish
- Context storage in OpenViking

## Setup

### 1. Install Dependencies

```bash
cd integration-service
pip install -r requirements.txt
```

### 2. Configure Environment

Copy `.env.example` to `.env` and fill in your API keys:

```bash
cp .env.example .env
```

Required:
- `ANTHROPIC_API_KEY` - Your Anthropic API key

Optional (for data sources):
- Gmail: `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET`
- Slack: `SLACK_BOT_TOKEN`
- Notion: `NOTION_API_KEY`
- Calendar: Google Calendar credentials

### 3. Set Up Google APIs (Optional)

For Gmail and Calendar integration:

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project
3. Enable Gmail API and Calendar API
4. Create OAuth 2.0 credentials
5. Download credentials JSON and save to `./credentials/gmail_credentials.json`

### 4. Run the Service

```bash
uvicorn app.main:app --reload --port 8000
```

The service will be available at `http://localhost:8000`

API documentation: `http://localhost:8000/docs`

## API Endpoints

### Data Ingestion

- `POST /api/ingest/email` - Ingest emails from Gmail
- `POST /api/ingest/slack` - Ingest Slack messages
- `POST /api/ingest/notion` - Ingest Notion pages
- `POST /api/ingest/calendar` - Ingest calendar events
- `GET /api/ingest/status` - Check connector status

### Prediction

- `POST /api/predict` - Create a new prediction
- `GET /api/predict/{simulation_id}/status` - Get simulation status
- `GET /api/predict/{simulation_id}/results` - Get prediction results
- `POST /api/predict/{simulation_id}/chat` - Chat with simulated agents

### Voice

- `POST /api/voice/upload` - Upload and transcribe voice recording
- `GET /api/voice/transcripts` - List all transcripts
- `GET /api/voice/transcripts/{id}` - Get specific transcript

### Health

- `GET /` - Service health check
- `GET /api/health` - Detailed health status

## Example Usage

### 1. Ingest Data

```bash
# Ingest emails
curl -X POST "http://localhost:8000/api/ingest/email" \
  -H "Content-Type: application/json" \
  -d '{"max_results": 50, "days_back": 30}'

# Ingest Slack messages
curl -X POST "http://localhost:8000/api/ingest/slack" \
  -H "Content-Type: application/json" \
  -d '{"days_back": 30, "include_threads": true}'
```

### 2. Create Prediction

```bash
curl -X POST "http://localhost:8000/api/predict" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What would happen if I quit my job?",
    "context_filters": ["emails", "slack", "calendar"],
    "simulation_rounds": 50
  }'
```

### 3. Upload Voice Note

```bash
curl -X POST "http://localhost:8000/api/voice/upload" \
  -F "file=@recording.wav" \
  -F "language=en"
```

## Architecture

```
Integration Service (FastAPI)
    │
    ├── Connectors (fetch data)
    │   ├── Gmail
    │   ├── Slack
    │   ├── Notion
    │   └── Google Calendar
    │
    ├── OpenViking Client (store context)
    │   └── viking://user/
    │       ├── emails/
    │       ├── slack/
    │       ├── notion/
    │       ├── calendar/
    │       └── voice/
    │
    └── MiroFish Client (run predictions)
        ├── Build knowledge graph
        ├── Extract entities
        ├── Run simulations
        └── Generate reports
```

## Docker

Build and run with Docker:

```bash
docker build -t integration-service .
docker run -p 8000:8000 --env-file .env integration-service
```
