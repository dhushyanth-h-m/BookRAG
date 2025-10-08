#!/bin/bash

# This script helps you set up the BookRAG application with local Ollama models

set -e  # Exit on error

echo "=================================="
echo "  BookRAG Setup Script"
echo "=================================="
echo ""

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Function to print colored messages
print_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Step 1: Check if Docker is installed
print_info "Checking for Docker..."
if ! command -v docker &> /dev/null; then
    print_error "Docker is not installed. Please install Docker Desktop from https://www.docker.com/products/docker-desktop"
    exit 1
fi
print_success "Docker is installed"

# Step 2: Check if Docker Compose is available
print_info "Checking for Docker Compose..."
if ! docker compose version &> /dev/null; then
    print_error "Docker Compose is not available. Please install Docker Compose"
    exit 1
fi
print_success "Docker Compose is available"

# Step 3: Create .env file if it doesn't exist
print_info "Setting up environment file..."
if [ ! -f .env ]; then
    if [ -f env_template.txt ]; then
        cp env_template.txt .env
        print_success "Created .env file from template"
    else
        print_error "env_template.txt not found"
        exit 1
    fi
else
    print_warning ".env file already exists, skipping..."
fi

# Step 4: Start Docker services
print_info "Starting Docker services (PostgreSQL, Redis, RabbitMQ, Ollama)..."
docker compose up -d

print_success "Docker services started!"
echo ""

# Step 5: Wait for services to be ready
print_info "Waiting for services to be ready..."
sleep 10

# Check Ollama
print_info "Checking Ollama service..."
for i in {1..30}; do
    if curl -s http://localhost:11434/ > /dev/null 2>&1; then
        print_success "Ollama is ready!"
        break
    fi
    if [ $i -eq 30 ]; then
        print_error "Ollama failed to start"
        exit 1
    fi
    sleep 2
done

# Step 6: Pull Ollama models
print_info "Pulling Ollama models (this may take a few minutes)..."
print_info "Pulling llama3.2:3b (small language model ~2GB)..."
docker exec bookrag-ollama-1 ollama pull llama3.2:3b

print_info "Pulling nomic-embed-text (embedding model ~274MB)..."
docker exec bookrag-ollama-1 ollama pull nomic-embed-text

print_success "Models downloaded successfully!"
echo ""

# Step 7: Install Python dependencies
print_info "Installing Python dependencies..."
if command -v python3 &> /dev/null; then
    python3 -m pip install -r requirements.txt
    print_success "Python dependencies installed!"
else
    print_warning "Python3 not found. Please install dependencies manually: pip install -r requirements.txt"
fi

echo ""
print_success "Setup completed successfully!"
echo ""
echo "=================================="
echo "  Next Steps:"
echo "=================================="
echo "1. Start the application:"
echo "   ${GREEN}python3 -m app.main${NC}"
echo ""
echo "2. Or run the startup script:"
echo "   ${GREEN}./start.sh${NC}"
echo ""
echo "3. The API will be available at:"
echo "   ${BLUE}http://localhost:8000${NC}"
echo ""
echo "4. View API docs at:"
echo "   ${BLUE}http://localhost:8000/docs${NC}"
echo ""
echo "5. RabbitMQ Management UI:"
echo "   ${BLUE}http://localhost:15672${NC} (guest/guest)"
echo ""
echo "=================================="

