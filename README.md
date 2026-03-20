# Life Predictor - Multi-Agent Swarm Simulator

A sophisticated AI-powered life prediction system that ingests data from multiple sources (emails, Slack, Notion, Calendar) and uses multi-agent swarm intelligence to simulate and predict possible outcomes for your decisions.

## Overview

Life Predictor combines three powerful technologies:

- **OpenViking** - Context database for AI agents using a filesystem paradigm
- **MiroFish** - Multi-agent prediction engine that simulates social dynamics
- **Anthropic Claude** - Advanced LLM for reasoning and agent behavior

Ask questions like:
- "What would happen if I quit my job?"
- "How would my team react if I proposed this idea?"
- "What are the likely outcomes if I move to a new city?"

The system will:
1. Fetch relevant context from your stored data
2. Extract key people and relationships
3. Create AI agents representing them
4. Run 50+ rounds of social simulation
5. Generate a detailed prediction report

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Next.js Frontend (Port 3000)              │
│  Voice Recording | Chat Interface | Data Management         │
└─────────────────────────────────────────────────────────────┘
                              │
                              ↓
┌─────────────────────────────────────────────────────────────┐
│             Integration Service - FastAPI (Port 8000)        │
│  • Data Ingestion (Gmail, Slack, Notion, Calendar)          │
│  • Voice Transcription                                       │
│  • Prediction Orchestration                                  │
└─────────────────────────────────────────────────────────────┘
          │                                    │
          ↓                                    ↓
┌──────────────────────┐           ┌──────────────────────┐
│  OpenViking          │           │  MiroFish            │
│  (Port 1933)         │←─────────→│  (Port 5001)         │
│                      │           │                      │
│  • Context Storage   │           │  • Agent Simulation  │
│  • Vector Search     │           │  • Graph Building    │
│  • L0/L1/L2 Tiers    │           │  • Report Generation │
└──────────────────────┘           └──────────────────────┘
          │
          ↓
┌──────────────────────┐
│  Anthropic Claude    │
│  (External API)      │
└──────────────────────┘
```

## Features

### 📧 Multi-Source Data Ingestion
- **Gmail**: Import emails with threading support
- **Slack**: Fetch messages and threads from channels
- **Notion**: Import pages and databases
- **Google Calendar**: Pull events with attendees
- **Voice Notes**: Record and transcribe verbal thoughts

### 🤖 Intelligent Prediction
- Graph-based knowledge representation
- Entity extraction (people, organizations, events)
- Relationship mapping
- Multi-agent social simulation
- 50+ rounds of interaction
- Detailed prediction reports

### 🎙️ Voice Input
- Browser-based voice recording
- Automatic transcription using Whisper
- Stored in OpenViking for context

### 📊 Modern UI
- Real-time simulation tracking
- Chat interface for questions
- Voice recording interface
- Data source management
- Simulation history viewer

## Quick Start

### Prerequisites

- Docker & Docker Compose (recommended)
- OR: Python 3.11+, Node.js 18+, Go 1.22+ (for manual setup)
- Anthropic API key (required)
- Optional: API keys for data sources (Gmail, Slack, Notion)

### Option 1: Docker Compose (Recommended)

1. **Clone the repository**
   ```bash
   git clone <your-repo-url>
   cd Predictor
   ```

2. **Configure environment**
   ```bash
   cp .env.example .env
   # Edit .env and add your ANTHROPIC_API_KEY
   ```

3. **Start all services**
   ```bash
   docker-compose up -d
   ```

4. **Access the application**
   - Frontend: http://localhost:3000
   - Integration Service: http://localhost:8000
   - OpenViking: http://localhost:1933
   - MiroFish: http://localhost:5001

### Option 2: Manual Setup

#### 1. OpenViking

```bash
cd OpenViking

# Install dependencies
pip install -r requirements.txt

# Configure
cp .env.example .env
# Add ANTHROPIC_API_KEY to .env

# Run server
python -m openviking.server
```

#### 2. MiroFish

```bash
cd MiroFish

# Install frontend dependencies
cd frontend && npm install && cd ..

# Install backend dependencies
cd backend && pip install -r requirements.txt && cd ..

# Configure
cp .env.example .env
# Add ANTHROPIC_API_KEY to .env

# Run
npm run dev  # Starts both frontend and backend
```

#### 3. Integration Service

```bash
cd integration-service

# Install dependencies
pip install -r requirements.txt

# Configure
cp .env.example .env
# Add API keys to .env

# Run
uvicorn app.main:app --reload --port 8000
```

#### 4. Frontend

```bash
cd frontend

# Install dependencies
npm install

# Configure
cp .env.local.example .env.local

# Run
npm run dev  # Starts on port 3000
```

## Configuration

### Anthropic Claude (Required)

Get your API key from https://console.anthropic.com/

```env
ANTHROPIC_API_KEY=sk-ant-api03-...
```

### Gmail (Optional)

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a project and enable Gmail API
3. Create OAuth 2.0 credentials
4. Download credentials JSON
5. Save to `integration-service/credentials/gmail_credentials.json`

```env
GMAIL_CLIENT_ID=...apps.googleusercontent.com
GMAIL_CLIENT_SECRET=...
```

### Slack (Optional)

1. Create a Slack app at https://api.slack.com/apps
2. Add bot token scopes: `channels:history`, `channels:read`, `users:read`
3. Install app to workspace

```env
SLACK_BOT_TOKEN=xoxb-...
```

### Notion (Optional)

1. Create integration at https://www.notion.so/my-integrations
2. Share pages/databases with the integration

```env
NOTION_API_KEY=secret_...
```

### OpenAI (Optional - for Whisper)

For voice transcription:

```env
OPENAI_API_KEY=sk-...
```

## Usage

### 1. Import Your Data

1. Open the app at http://localhost:3000
2. Go to the "Data Sources" tab
3. Click "Import Data" for each source you've configured
4. Wait for ingestion to complete

### 2. Ask a Prediction Question

1. Go to the "Ask Question" tab
2. Type your "What if..." question
3. Click "Ask"
4. The system will:
   - Search your context for relevant information
   - Extract key people and relationships
   - Build a knowledge graph
   - Run multi-agent simulation
   - Generate a prediction report

Example questions:
```
What would happen if I quit my job?
How would my team react if I proposed working remotely?
What are the likely outcomes if I start a side project?
```

### 3. Use Voice Input

1. Go to the "Voice Input" tab
2. Click the microphone button
3. Speak your thoughts or scenarios
4. Click "Stop Recording"
5. Upload to transcribe and store

Voice notes are stored in OpenViking and used as context for predictions.

### 4. View Simulations

1. Go to the "Simulations" tab
2. See all running and completed simulations
3. Click "View Results" to see detailed reports

## API Documentation

Once running, visit:
- **Integration Service API**: http://localhost:8000/docs
- **OpenViking API**: http://localhost:1933/docs (if available)
- **MiroFish API**: http://localhost:5001/docs (if available)

## Project Structure

```
Predictor/
├── OpenViking/              # Context database
│   ├── openviking/          # Python SDK
│   ├── ov.conf              # Configuration
│   └── .env                 # Environment variables
│
├── MiroFish/                # Prediction engine
│   ├── backend/             # FastAPI backend
│   │   └── app/services/openviking_adapter.py  # NEW: OpenViking adapter
│   ├── frontend/            # Vue.js admin UI
│   └── .env                 # Environment variables
│
├── integration-service/     # NEW: Integration layer
│   ├── app/
│   │   ├── routers/         # API endpoints
│   │   ├── connectors/      # Data source connectors
│   │   └── services/        # Business logic
│   ├── requirements.txt
│   └── .env
│
├── frontend/                # NEW: Next.js user interface
│   ├── app/                 # Next.js pages
│   ├── components/          # React components
│   ├── lib/api.ts           # API client
│   └── package.json
│
├── docker-compose.yml       # Orchestration
├── .env.example             # Environment template
└── README.md               # This file
```

## Troubleshooting

### OpenViking not starting
- Check that port 1933 and 1833 are not in use
- Verify ANTHROPIC_API_KEY is set
- Check logs: `docker-compose logs openviking`

### MiroFish not starting
- Ensure OpenViking is running
- Check ANTHROPIC_API_KEY is set
- Check logs: `docker-compose logs mirofish-backend`

### Data ingestion failing
- Verify API keys for the specific service
- Check credentials files are in the correct location
- For Gmail/Calendar, ensure OAuth flow completed
- Check logs: `docker-compose logs integration-service`

### Voice transcription not working
- Ensure OPENAI_API_KEY is set
- Check browser microphone permissions
- Verify audio file format is supported

## Development

### Running tests
```bash
# Integration service
cd integration-service
pytest

# Frontend
cd frontend
npm test
```

### Code formatting
```bash
# Python
black .
ruff check .

# TypeScript
npm run lint
npm run format
```

## Performance Notes

- First prediction may take 2-5 minutes
- Subsequent predictions are faster due to cached context
- Voice transcription: ~10-30 seconds per minute of audio
- Data ingestion: Gmail (1-2 min per 100 emails), Slack (2-5 min), Notion (1-3 min)

## Security

- API keys are stored in environment variables (never committed)
- OAuth tokens stored locally in `credentials/` directory (gitignored)
- All communication between services is within Docker network
- Frontend-backend communication via CORS-protected API

## Cost Estimates

Using Anthropic Claude:
- Average prediction: ~100K-500K tokens (~$0.30-$1.50)
- Voice transcription (OpenAI Whisper): ~$0.006 per minute
- Context storage: Free with OpenViking (local)

## Roadmap

- [ ] Real-time simulation streaming
- [ ] Multi-scenario comparison
- [ ] Agent personality customization
- [ ] Export reports as PDF
- [ ] Mobile app (React Native)
- [ ] Webhook integrations
- [ ] Scheduled predictions

## Contributing

Contributions welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## License

This project combines multiple open-source components:
- OpenViking: Apache 2.0
- MiroFish: GPL-3.0
- Integration Service: MIT
- Frontend: MIT

See individual LICENSE files in each directory.

## Acknowledgments

- **OpenViking** by Volcengine
- **MiroFish** by Shanda
- **Anthropic** for Claude
- **OpenAI** for Whisper

## Support

- GitHub Issues: https://github.com/your-repo/issues
- Documentation: See individual README files in each service directory

---

Built with ❤️ using OpenViking, MiroFish, and Anthropic Claude
