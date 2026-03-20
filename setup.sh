#!/bin/bash

echo "======================================"
echo "Life Predictor - Setup Script"
echo "======================================"
echo ""

# Check for required commands
command -v docker >/dev/null 2>&1 || { echo "Error: docker is required but not installed. Please install Docker first."; exit 1; }
command -v docker-compose >/dev/null 2>&1 || command -v docker compose >/dev/null 2>&1 || { echo "Error: docker-compose is required but not installed. Please install Docker Compose first."; exit 1; }

echo "✓ Docker and Docker Compose are installed"
echo ""

# Check if .env exists
if [ ! -f .env ]; then
    echo "Creating .env file from template..."
    cp .env.example .env
    echo "✓ .env file created"
    echo ""
    echo "⚠️  IMPORTANT: Please edit .env and add your API keys!"
    echo "   Required: ANTHROPIC_API_KEY"
    echo "   Optional: GMAIL_CLIENT_ID, SLACK_BOT_TOKEN, NOTION_API_KEY, OPENAI_API_KEY"
    echo ""
    read -p "Press Enter after you've added your API keys to .env..."
fi

# Validate Anthropic API key
if ! grep -q "ANTHROPIC_API_KEY=sk-ant-" .env; then
    echo "⚠️  Warning: ANTHROPIC_API_KEY not found or invalid in .env"
    echo "   The system will not work without this key."
    read -p "Do you want to continue anyway? (y/n) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

echo ""
echo "Setting up services..."
echo ""

# Create necessary directories
echo "Creating directories..."
mkdir -p OpenViking/data
mkdir -p MiroFish/backend/uploads
mkdir -p integration-service/{uploads,data,credentials}
mkdir -p frontend/.next

echo "✓ Directories created"
echo ""

# Copy configuration files if they don't exist
if [ ! -f OpenViking/.env ]; then
    echo "Creating OpenViking .env..."
    cp OpenViking/.env .env 2>/dev/null || echo "ANTHROPIC_API_KEY=${ANTHROPIC_API_KEY}" > OpenViking/.env
fi

if [ ! -f MiroFish/.env ]; then
    echo "Creating MiroFish .env..."
    cp MiroFish/.env .env 2>/dev/null || cat > MiroFish/.env << EOF
LLM_API_KEY=${ANTHROPIC_API_KEY}
LLM_BASE_URL=https://api.anthropic.com/v1
LLM_MODEL_NAME=claude-3-5-sonnet-20241022
OPENVIKING_BASE_URL=http://openviking:1933
EOF
fi

if [ ! -f integration-service/.env ]; then
    echo "Creating Integration Service .env..."
    cp .env integration-service/.env
fi

if [ ! -f frontend/.env.local ]; then
    echo "Creating Frontend .env.local..."
    echo "NEXT_PUBLIC_API_URL=http://localhost:8000" > frontend/.env.local
fi

echo "✓ Configuration files created"
echo ""

# Build and start services
echo "Building and starting services..."
echo "This may take several minutes on first run..."
echo ""

docker-compose up -d --build

echo ""
echo "✓ Services started!"
echo ""
echo "======================================"
echo "Setup Complete!"
echo "======================================"
echo ""
echo "Access the application:"
echo "  • Frontend:            http://localhost:3000"
echo "  • Integration API:     http://localhost:8000"
echo "  • API Documentation:   http://localhost:8000/docs"
echo ""
echo "Check service status:"
echo "  docker-compose ps"
echo ""
echo "View logs:"
echo "  docker-compose logs -f"
echo ""
echo "Stop services:"
echo "  docker-compose down"
echo ""
echo "Next steps:"
echo "  1. Open http://localhost:3000 in your browser"
echo "  2. Go to 'Data Sources' tab and import your data"
echo "  3. Ask your first prediction question!"
echo ""
