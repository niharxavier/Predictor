# Multi-Agent Swarm Life Predictor - Architecture

> This document describes the original social-simulation design. The redesign
> prioritizes the prediction engine, context retrieval, reliable orchestration
> and forecast evaluation. See `WINTER_PLAN.md` for staged work and `TESTING.md`
> for the offline CI contract. Passing synthetic fixtures does not validate live
> model accuracy, production storage or full-stack recovery.

## Overview

This project integrates **OpenViking** (context database) with **MiroFish** (multi-agent prediction engine) to create a personal life prediction system that ingests data from multiple sources and simulates possible outcomes.

## System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    Next.js/React Frontend                       │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐  │
│  │ Voice Input  │  │ Text Input   │  │ Simulation Dashboard │  │
│  │ (Web Speech) │  │ (Chat UI)    │  │ (Results Viewer)     │  │
│  └──────────────┘  └──────────────┘  └──────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                Integration Layer (FastAPI)                      │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │ API Endpoints:                                            │  │
│  │ - /ingest/email      - /predict                          │  │
│  │ - /ingest/slack      - /voice/upload                     │  │
│  │ - /ingest/notion     - /simulations/list                 │  │
│  │ - /ingest/calendar   - /context/search                   │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
           │                           │                  │
           ↓                           ↓                  ↓
┌────────────────────┐    ┌────────────────────┐    ┌─────────────┐
│  Data Connectors   │    │   OpenViking       │    │  MiroFish   │
│                    │    │ Context Database   │    │ Prediction  │
│ • Gmail API        │───→│                    │←───│  Engine     │
│ • Slack API        │    │ viking://user/     │    │             │
│ • Notion API       │    │   ├── emails/      │    │ • Agents    │
│ • Google Calendar  │    │   ├── slack/       │    │ • Sims      │
│ • Voice Files      │    │   ├── notion/      │    │ • Reports   │
└────────────────────┘    │   ├── calendar/    │    └─────────────┘
                          │   └── voice/       │
                          │                    │
                          │ Features:          │
                          │ • L0/L1/L2 Tiers   │
                          │ • Audio Transcribe │
                          │ • Vector Search    │
                          └────────────────────┘
                                     │
                                     ↓
                          ┌────────────────────┐
                          │  Anthropic Claude  │
                          │  (Agent LLM)       │
                          └────────────────────┘
```

## Data Flow

### 1. Data Ingestion
```
External APIs → Integration Layer → OpenViking Storage
                                         ↓
                                   viking://user/
                                   ├── emails/{thread_id}.md
                                   ├── slack/{channel_id}/{msg_id}.md
                                   ├── notion/{page_id}.md
                                   ├── calendar/{event_id}.md
                                   └── voice/{timestamp}.wav
```

### 2. Voice Input Flow
```
User speaks → Browser records → Upload to Integration Layer
                                         ↓
                               OpenViking audio parser
                                  (transcription)
                                         ↓
                               viking://user/voice/{id}.md
                                    (text + metadata)
```

### 3. Prediction Flow
```
User: "What if I quit my job?"
         ↓
Integration Layer receives query
         ↓
Fetch relevant context from OpenViking
  • Recent emails mentioning work
  • Slack conversations with team
  • Calendar events (meetings, interviews)
  • Voice notes about career thoughts
         ↓
Build MiroFish knowledge graph
  • Extract entities (people, companies, events)
  • Create agent profiles (boss, colleagues, family)
  • Inject personality traits from context
         ↓
MiroFish runs simulations
  • Agents interact based on scenario
  • Social dynamics evolve
  • Multiple timeline branches explored
         ↓
Report Agent generates analysis
  • Likely outcomes
  • Risk assessment
  • Best course of action
         ↓
Frontend displays results
```

## Key Components

### Integration Layer (New - FastAPI)
**Location**: `integration-service/`

**Responsibilities**:
- Authenticate with third-party APIs
- Fetch and normalize data from Gmail, Slack, Notion, Calendar
- Store data in OpenViking using the client SDK
- Trigger MiroFish simulations with context from OpenViking
- Handle voice file uploads and transcription
- Provide unified REST API for frontend

**Tech Stack**:
- FastAPI (Python 3.11+)
- OpenViking Python SDK
- Google API Client (Gmail, Calendar)
- Slack SDK
- Notion SDK
- Anthropic SDK (Claude)

### OpenViking Configuration

**Changes needed**:
1. Configure for Anthropic Claude as VLM:
   ```json
   {
     "vlm": {
       "model": "claude-3-5-sonnet-20241022",
       "api_key": "{anthropic-api-key}",
       "api_base": "https://api.anthropic.com/v1",
       "provider": "anthropic"
     },
     "embedding": {
       "dense": {
         "model": "claude-3-5-sonnet-20241022",
         "provider": "anthropic"
       }
     }
   }
   ```

2. Enable audio transcription:
   ```json
   {
     "parsers": {
       "audio": {
         "enable_transcription": true,
         "transcription_model": "whisper-large-v3"
       }
     }
   }
   ```

### MiroFish Modifications

**Changes needed**:
1. Replace Zep memory with OpenViking context:
   - Modify `zep_tools.py` to fetch from OpenViking instead
   - Use `viking://` URIs for context references
   - Leverage OpenViking's L0/L1/L2 tiered loading

2. Configure for Anthropic Claude:
   ```env
   LLM_API_KEY=sk-ant-...
   LLM_BASE_URL=https://api.anthropic.com/v1
   LLM_MODEL_NAME=claude-3-5-sonnet-20241022
   ```

3. Modify graph builder to use OpenViking context:
   - `graph_builder.py` fetches from OpenViking
   - Build entity relationships from stored data

### Frontend (New - Next.js/React)
**Location**: `frontend/`

**Key Features**:
- Voice recording component using Web Speech API or MediaRecorder
- Chat interface for text queries
- Simulation dashboard showing:
  - Agent interactions
  - Timeline branches
  - Prediction reports
  - Confidence scores
- Context viewer (what data was used)
- Data source management (connect/disconnect APIs)

**Tech Stack**:
- Next.js 14+ (App Router)
- React 18+
- TypeScript
- Tailwind CSS
- Shadcn/ui components
- React Query (API state)
- Zustand (client state)

## Directory Structure

```
Predictor/
├── ARCHITECTURE.md (this file)
├── README.md
├── docker-compose.yml (orchestrate all services)
│
├── OpenViking/ (submodule - unmodified)
│   ├── openviking/ (Python SDK)
│   └── ov.conf (custom config)
│
├── MiroFish/ (submodule - with modifications)
│   ├── backend/
│   │   └── app/
│   │       └── services/
│   │           └── openviking_adapter.py (NEW)
│   └── .env (custom config)
│
├── integration-service/ (NEW)
│   ├── app/
│   │   ├── main.py
│   │   ├── routers/
│   │   │   ├── ingest.py (data ingestion endpoints)
│   │   │   ├── prediction.py (prediction endpoints)
│   │   │   └── voice.py (voice upload/transcription)
│   │   ├── connectors/
│   │   │   ├── gmail.py
│   │   │   ├── slack.py
│   │   │   ├── notion.py
│   │   │   └── calendar.py
│   │   └── services/
│   │       ├── openviking_client.py
│   │       └── mirofish_client.py
│   ├── requirements.txt
│   └── Dockerfile
│
└── frontend/ (NEW - Next.js)
    ├── app/
    │   ├── page.tsx (main dashboard)
    │   ├── predict/page.tsx (prediction interface)
    │   └── settings/page.tsx (connect data sources)
    ├── components/
    │   ├── VoiceRecorder.tsx
    │   ├── ChatInterface.tsx
    │   ├── SimulationViewer.tsx
    │   └── ContextExplorer.tsx
    └── package.json
```

## Environment Variables

### Integration Service
```env
# Anthropic
ANTHROPIC_API_KEY=sk-ant-...

# OpenViking
OPENVIKING_BASE_URL=http://localhost:1933
OPENVIKING_API_KEY=...

# MiroFish
MIROFISH_BASE_URL=http://localhost:5001

# Data Sources
GMAIL_CLIENT_ID=...
GMAIL_CLIENT_SECRET=...
SLACK_BOT_TOKEN=...
SLACK_USER_TOKEN=...
NOTION_API_KEY=...
GOOGLE_CALENDAR_CREDENTIALS=...
```

### OpenViking
```env
OPENVIKING_API_KEY=...
ANTHROPIC_API_KEY=sk-ant-...
```

### MiroFish
```env
LLM_API_KEY=sk-ant-...
LLM_BASE_URL=https://api.anthropic.com/v1
LLM_MODEL_NAME=claude-3-5-sonnet-20241022
# Remove ZEP_API_KEY (replaced by OpenViking)
```

## Deployment

### Development
```bash
# Start OpenViking
cd OpenViking
python -m openviking.server

# Start MiroFish backend (modified)
cd MiroFish
npm run dev

# Start Integration Service
cd integration-service
uvicorn app.main:app --reload --port 8000

# Start Frontend
cd frontend
npm run dev
```

### Production (Docker Compose)
```bash
docker-compose up -d
```

## API Examples

### Ingest Email
```bash
POST /api/ingest/email
{
  "refresh_token": "...",
  "max_results": 100
}
```

### Ask Prediction Question
```bash
POST /api/predict
{
  "query": "What would happen if I quit my job?",
  "context_filters": ["emails", "slack", "calendar"],
  "simulation_rounds": 50
}

Response:
{
  "simulation_id": "sim_123",
  "status": "running",
  "estimated_time": "2-3 minutes"
}
```

### Get Simulation Results
```bash
GET /api/simulations/sim_123

Response:
{
  "status": "completed",
  "report": {
    "summary": "...",
    "scenarios": [...],
    "recommendations": [...]
  },
  "agents": [...],
  "timeline": [...]
}
```

## Next Steps

1. ✅ Clone and understand OpenViking and MiroFish
2. ✅ Design integration architecture
3. Create integration service
4. Implement data connectors (Gmail, Slack, Notion, Calendar)
5. Modify MiroFish to use OpenViking instead of Zep
6. Build Next.js frontend with voice input
7. Configure Anthropic Claude for all LLM operations
8. Test end-to-end prediction workflow
9. Create Docker Compose setup
10. Write deployment documentation
