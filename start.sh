#!/bin/bash

# BookRAG Start Script

set -e

echo "=================================="
echo "  Starting BookRAG Application"
echo "=================================="
echo ""

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m'

# Check if Docker services are running
echo -e "${BLUE}[INFO]${NC} Checking Docker services..."
if ! docker compose ps | grep -q "Up"; then
    echo -e "${BLUE}[INFO]${NC} Starting Docker services..."
    docker compose up -d
    echo "Waiting for services to be ready..."
    sleep 10
fi

# Check if .env exists
if [ ! -f .env ]; then
    echo -e "${GREEN}[INFO]${NC} Creating .env file..."
    cp env_template.txt .env
fi

# Activate virtual environment
if [ -d "venv" ]; then
    echo -e "${BLUE}[INFO]${NC} Activating virtual environment..."
    source venv/bin/activate
fi

# Start the FastAPI application
echo ""
echo -e "${GREEN}[SUCCESS]${NC} Starting FastAPI server..."
echo -e "${BLUE}[INFO]${NC} API will be available at: http://localhost:8000"
echo -e "${BLUE}[INFO]${NC} API Docs available at: http://localhost:8000/docs"
echo -e "${BLUE}[INFO]${NC} Press Ctrl+C to stop"
echo ""

# Run the application
python3 -m app.main

