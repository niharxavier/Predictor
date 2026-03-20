# Quick Start Guide

Get Life Predictor running in 5 minutes!

## Prerequisites

- Docker Desktop installed and running
- Anthropic API key (get one at https://console.anthropic.com/)

## Steps

### 1. Configure API Key

```bash
# Copy environment template
cp .env.example .env

# Edit .env and add your Anthropic API key
# ANTHROPIC_API_KEY=sk-ant-api03-...
```

### 2. Start All Services

#### On Linux/Mac:
```bash
chmod +x setup.sh
./setup.sh
```

#### On Windows:
```bash
docker-compose up -d --build
```

### 3. Access the App

Open your browser to:
**http://localhost:3000**

## First Use

### Import Data (Optional)

1. Click "Data Sources" tab
2. Configure API keys in `integration-service/.env` for:
   - Gmail
   - Slack
   - Notion
   - Google Calendar
3. Click "Import Data" for each source

### Ask Your First Question

1. Click "Ask Question" tab
2. Type: "What would happen if I took a week off?"
3. Click "Ask"
4. Wait 2-5 minutes for simulation to complete
5. View the prediction report!

### Try Voice Input

1. Click "Voice Input" tab
2. Click microphone button
3. Speak: "I'm thinking about starting a side business selling handmade crafts"
4. Click "Stop Recording"
5. Click "Upload & Transcribe"
6. Your voice note is now stored as context!

## Troubleshooting

### Services won't start
```bash
# Check status
docker-compose ps

# View logs
docker-compose logs -f

# Restart
docker-compose restart
```

### Port already in use
Edit `docker-compose.yml` and change port numbers:
```yaml
ports:
  - "3001:3000"  # Change 3000 to 3001, etc.
```

### API key not working
Make sure your `.env` file has:
```
ANTHROPIC_API_KEY=sk-ant-api03-xxxxx
```

### Data ingestion fails
1. Check that you've configured the specific service's API keys
2. For Gmail/Calendar: OAuth credentials must be set up
3. View detailed errors: `docker-compose logs integration-service`

## What's Running?

- **Port 3000**: Frontend (Next.js)
- **Port 8000**: Integration Service (FastAPI)
- **Port 1933**: OpenViking Context Database
- **Port 5001**: MiroFish Prediction Engine

## Stop Everything

```bash
docker-compose down
```

## Next Steps

- Read the full [README.md](README.md) for detailed documentation
- Check [ARCHITECTURE.md](ARCHITECTURE.md) to understand how it works
- Configure additional data sources
- Customize agent personalities (advanced)

---

Need help? Check the logs or open an issue!
