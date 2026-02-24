# Code Analysis Service

[中文文档](./README_zh.md)

AI-powered code analysis service that analyzes code repositories against feature requirements and generates structured JSON reports mapping features to their implementation locations.

## Features

- **Feature Analysis**: Maps problem descriptions to code implementations (file paths, function names, line numbers)
- **Execution Plan**: Generates installation and startup commands
- **Functional Verification** (Optional): Runs tests in Docker sandbox to verify functionality

## Quick Start

### Prerequisites

**Core Requirements:**
- Python 3.11+
- OpenAI API Key

**Optional (for Bonus Feature):**
- Docker Desktop (for functional verification tests)
  - Core analysis works without Docker
  - `run_tests=true` gracefully degrades if Docker unavailable

### Installation

```bash
# Clone and enter directory
cd my-code-analyzer

# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # Linux/Mac
# or: venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt

# Configure environment variables
cp .env.example .env
# Edit .env and set your OPENAI_API_KEY
```

### Run Development Server

```bash
# With hot reload
uvicorn app:app --reload --host 0.0.0.0 --port 8000

# Or using main.py
python main.py
```

Access Swagger documentation at: http://localhost:8000/docs

### Docker Deployment

```bash
# Configure environment variables
cp .env.example .env
# Edit .env and set your OPENAI_API_KEY

# Build and start services
docker-compose up -d

# View logs
docker-compose logs -f code-analyzer
```

### Enable Bonus Feature (Optional)

To use functional verification tests, install Docker first:

```bash
# macOS: Install Docker Desktop
brew install --cask docker

# Start Docker Desktop (from Applications)

# Verify Docker installation
docker --version

# Build test sandbox images
cd sandbox
docker build -f Dockerfile.node -t code-analyzer-sandbox-node .
docker build -f Dockerfile.python -t code-analyzer-sandbox-python .
```

**Note**: Without Docker, core analysis features remain fully functional. Only `run_tests=true` will skip verification.

## API Endpoints

### POST /analyze

Synchronous analysis returning complete JSON report.

**Request:**
```bash
curl -X 'POST' \
  'http://0.0.0.0:8000/analyze' \
  -H 'accept: application/json' \
  -H 'Content-Type: multipart/form-data' \
  -F 'problem_description=Implement channel creation, message posting, and time-ordered message listing features' \
  -F 'code_zip=@nestjs-channel-messenger-demo-main.zip;type=application/zip' \
  -F 'run_tests=false'
```

**Response:**
```json
{
  "feature_analysis": [
    {
      "feature_description": "Channel creation feature",
      "implementation_location": [
        {
          "file": "src/modules/channel/channel.resolver.ts",
          "function": "createChannel",
          "lines": "13-16"
        },
        {
          "file": "src/modules/channel/channel.service.ts",
          "function": "create",
          "lines": "28-30"
        }
      ]
    },
    {
      "feature_description": "Message posting feature",
      "implementation_location": [
        {
          "file": "src/modules/message/message.service.ts",
          "function": "create",
          "lines": "29-39"
        },
        {
          "file": "src/modules/message/message.resolver.ts",
          "function": "createMessage",
          "lines": "15-17"
        }
      ]
    }
  ],
  "execution_plan_suggestion": "To install dependencies, run `npm install`. To start the application in development mode, use `npm run start:dev`. The entry point of the application is `main.ts`.",
  "functional_verification": null
}
```

### GET /health

Health check endpoint.

```bash
curl http://localhost:8000/health
```

## Project Structure

```
my-code-analyzer/
├── app.py                      # FastAPI endpoints
├── main.py                     # Entry point
├── requirements.txt            # Dependencies
├── .env.example                # Environment variables template
├── .gitignore                  # Git ignore rules
├── Dockerfile                  # Main service
├── docker-compose.yml          # Docker orchestration
│
├── core/
│   ├── __init__.py
│   ├── agent.py               # Agent definitions + prompts
│   ├── schemas.py             # Pydantic models
│   └── tools/
│       ├── file_tools.py      # build_tree, read_file
│       ├── search_tools.py    # grep_search
│       └── test_tools.py      # detect_project, run_test
│
├── utils/
│   ├── zip_handler.py         # Safe ZIP extraction
│   └── sandbox.py             # Docker sandbox executor
│
└── sandbox/
    ├── Dockerfile.node        # Node.js test environment
    └── Dockerfile.python      # Python test environment
```

## Configuration

| Environment Variable | Description | Default |
|---------------------|-------------|---------|
| `OPENAI_API_KEY` | OpenAI API key (required) | - |
| `HOST` | Server host | 0.0.0.0 |
| `PORT` | Server port | 8000 |

## Agent Architecture

### Phase 1: Analysis Agent
- Tools: `build_tree`, `read_file`, `grep_search`
- Output: Feature analysis + execution plan

### Phase 2: Test Agent (Optional)
- Tools: `detect_project_type`, `run_test_in_sandbox`
- Output: Functional verification with test results

## Supported Project Types

- **Node.js**: Detects `package.json`, supports npm/yarn/pnpm
- **Python**: Detects `requirements.txt`/`pyproject.toml`, supports pip/poetry

## Security

- ZIP extraction includes path traversal protection
- Tests run in isolated Docker containers with resource limits
- Non-root users in all containers

## License

MIT
