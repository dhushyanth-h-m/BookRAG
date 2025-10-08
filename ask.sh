#!/bin/bash

# Simple script to ask questions to your RAG system
# Usage: ./ask.sh "Your question here"

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[0;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Check if question is provided
if [ -z "$1" ]; then
    echo -e "${RED}Usage: ./ask.sh \"Your question here\"${NC}"
    echo ""
    echo "Examples:"
    echo "  ./ask.sh \"What is a mutex?\""
    echo "  ./ask.sh \"Explain thread safety\""
    echo "  ./ask.sh \"How do I use std::lock?\""
    exit 1
fi

QUESTION="$1"

echo -e "${BLUE}════════════════════════════════════════════════════════════════════${NC}"
echo -e "${BLUE}Querying C++ Concurrency Book RAG System${NC}"
echo -e "${BLUE}════════════════════════════════════════════════════════════════════${NC}"
echo ""
echo -e "${GREEN}Question:${NC} $QUESTION"
echo ""
echo -e "${YELLOW}Processing (this will take ~10 minutes)...${NC}"
echo -e "${YELLOW}   • Embedding query: ~15 seconds${NC}"
echo -e "${YELLOW}   • Searching database: ~10 seconds${NC}"
echo -e "${YELLOW}   • Generating answer: ~9 minutes${NC}"
echo ""
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""

# Run the query
curl -s -X POST "http://localhost:8000/query" \
  -H "Content-Type: application/json" \
  -d "{\"query\": \"$QUESTION\", \"top_k\": 3}" | python3 -c "
import sys, json

try:
    data = json.load(sys.stdin)
    answer = data.get('answer', 'No answer received')
    citations = data.get('citations', [])
    time_ms = data.get('processing_time_ms', 0)
    
    print('\033[0;32mANSWER:\033[0m')
    print('─' * 70)
    print(answer)
    print()
    print('─' * 70)
    print(f'\033[0;34mSources: {len(citations)} citations\033[0m')
    
    if citations:
        print()
        for i, cite in enumerate(citations[:5], 1):
            page = cite.get('page_number', '?')
            score = cite.get('relevance_score', 0)
            text = cite.get('chunk_text', '')[:120]
            print(f'  [{i}] Page {page} (relevance: {score:.3f})')
            print(f'      {text}...')
            print()
    
    print('─' * 70)
    print(f'\033[0;33mProcessing time: {time_ms/1000:.1f} seconds ({time_ms/60000:.1f} minutes)\033[0m')
    print('═' * 70)
    
except json.JSONDecodeError as e:
    print('\033[0;31mError: Could not parse response from server\033[0m')
    print(f'   {str(e)}')
except KeyboardInterrupt:
    print('\n\033[0;33mQuery interrupted by user\033[0m')
except Exception as e:
    print(f'\033[0;31mError: {str(e)}\033[0m')
"

echo ""

