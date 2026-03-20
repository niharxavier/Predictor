# Life Predictor Frontend

Next.js 14 frontend for the Life Predictor multi-agent swarm simulator.

## Features

- **Chat Interface**: Ask "What if..." questions
- **Voice Recording**: Speak your scenarios and have them transcribed
- **Data Source Management**: Import data from Gmail, Slack, Notion, Calendar
- **Simulation Viewer**: View running and completed simulations

## Setup

### 1. Install Dependencies

```bash
npm install
```

### 2. Configure Environment

Copy `.env.local.example` to `.env.local`:

```bash
cp .env.local.example .env.local
```

The default configuration points to `http://localhost:8000` for the integration service.

### 3. Run Development Server

```bash
npm run dev
```

The app will be available at `http://localhost:3000`

## Pages

- `/` - Main dashboard with tabbed interface

## Components

- `VoiceRecorder` - Voice recording and transcription
- `ChatInterface` - Chat-based prediction interface
- `DataSourcesPanel` - Data ingestion controls
- `SimulationsList` - View all simulations

## API Client

The `lib/api.ts` file provides typed API methods:

```typescript
import { createPrediction, uploadVoice, ingestEmails } from '@/lib/api';

// Create a prediction
const prediction = await createPrediction({
  query: "What if I quit my job?",
  context_filters: ["emails", "slack"],
  simulation_rounds: 50
});

// Upload voice
const transcript = await uploadVoice(audioBlob);

// Ingest emails
const result = await ingestEmails({ max_results: 100, days_back: 30 });
```

## Building for Production

```bash
npm run build
npm run start
```

## Tech Stack

- Next.js 14 (App Router)
- TypeScript
- Tailwind CSS
- React Query (TanStack Query)
- Zustand (optional state management)
- Lucide React (icons)
