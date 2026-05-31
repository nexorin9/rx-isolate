# Prescription AI "Isolation Chamber" Confirmation Interface

A prototype interface for the CDSS AI prescription recommendation "Isolation Chamber" — presents AI suggestions in an independent floating layer where physicians must explicitly click "Accept" or "Modify" to write the prescription. The system records each operation in a JSONL audit log and supports department/time-period adoption rate statistics with compliant evidence export.

## Target Roles

- Prescribing Physician
- IT Department
- Medical Affairs Department
- Medical Insurance Office

## Trigger Scenario

HIS Prescription Entry → AI Suggestion Isolation Chamber Display → Physician Explicit Confirmation → Audit Archiving

## Core Modules

- **M1: Isolation Chamber Frontend** - AI suggestion display, accept/modify interaction, iframe embedding adaptation
- **M2: Audit Engine** - JSONL log writing, traceability query, time difference analysis
- **M3: Adoption Rate Statistics** - SQL aggregation, department/time dimensions, HTML reports
- **M4: LLM Difference Summary** - OpenAI-compatible interface, modification description generation

## Tech Stack

- Frontend: TypeScript vanilla HTML/CSS
- Backend: Python FastAPI + SQLite
- Deployment: Docker + docker-compose

## Data Contract

```json
// Prescription Log JSONL (prescription_id/doctor_id/timestamp/ai_suggestion/doctor_action/modification_detail)
{
  "prescription_id": "RXT20260531001",
  "doctor_id": "D001",
  "department": "Cardiology",
  "timestamp": "2026-05-31T10:30:00",
  "session_id": "SESS_abc123",
  "ai_suggestion": {
    "drug_name": "Aspirin",
    "dosage": "100mg",
    "route": "Oral",
    "frequency": "Once daily",
    "severity": "medium"
  },
  "doctor_action": "modify",
  "modification_detail": {
    "original_drug": "Aspirin",
    "modified_drug": "Clopidogrel",
    "original_dosage": "100mg",
    "modified_dosage": "75mg"
  }
}
```

## Installation

```bash
# Clone the project
git clone <repository-url>
cd rx-isolate

# Install backend dependencies
pip install -r requirements.txt

# Configure environment variables
cp .env.example .env
# Edit .env with your configuration
```

## Configuration

Edit the `.env` file:

```env
DB_PATH=/data/audit.db
LOG_LEVEL=INFO
LLM_API_KEY=your_key_here
LLM_API_BASE=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
LLM_TIMEOUT=10
SUSPICIOUS_THRESHOLD_SECONDS=3
CACHE_TTL_SECONDS=60
ENABLE_LLM_SUMMARY=true
HOSPITAL_NAME=Example Hospital
```

## Running

### Development Mode

```bash
cd rx-isolate
uvicorn src.backend.main:app --reload --port 8000
```

### Docker Deployment

```bash
docker-compose up -d
```

## API Endpoints

| Endpoint | Description |
|----------|-------------|
| `GET /health` | Health check |
| `GET /ready` | Service readiness check |
| `POST /audit/prescription` | Write prescription audit log |
| `GET /audit/prescription/<id>` | Query single audit record |
| `GET /audit/timeline/<session_id>` | Query session timeline |
| `GET /audit/suspicious` | Query suspicious cases |
| `GET /stats/adoption-rate` | Hospital-wide adoption rate statistics |
| `GET /stats/adoption-rate/by-department` | Statistics by department |
| `GET /stats/adoption-rate/by-period` | Statistics by time period |
| `GET /stats/report` | HTML adoption rate report |
| `GET /stats/adoption-rate.json` | Adoption rate JSON |
| `GET /stats/suspicious.json` | Suspicious cases JSON |
| `POST /llm/summarize` | LLM difference summary generation |
| `GET /docs` | Swagger API documentation |

## CLI Usage

### Health Check

```bash
curl http://localhost:8000/health
```

### Write Audit Log

```bash
curl -X POST http://localhost:8000/audit/prescription \
  -H "Content-Type: application/json" \
  -d '{
    "action": "confirm",
    "prescription_id": "RX001",
    "session_id": "S001",
    "doctor_id": "D001",
    "timestamp": "2026-05-31T10:00:00Z",
    "ai_suggestion": {
      "drug_name": "Aspirin",
      "dosage": "100mg",
      "route": "Oral",
      "frequency": "Once daily",
      "severity": "low"
    }
  }'
```

### Query Audit Record

```bash
curl "http://localhost:8000/audit/prescription/RX001"
```

### Query Adoption Rate

```bash
curl http://localhost:8000/stats/adoption-rate
curl http://localhost:8000/stats/adoption-rate/by-department
curl "http://localhost:8000/stats/adoption-rate?start_date=2026-05-01&end_date=2026-05-31"
```

### Generate LLM Difference Summary

```bash
curl -X POST http://localhost:8000/llm/summarize \
  -H "Content-Type: application/json" \
  -d '{
    "original": {"drug": "Amoxicillin", "dosage": "500mg", "route": "Oral", "frequency": "tid"},
    "modified": {"drug": "Cefaclor", "dosage": "250mg", "route": "Oral", "frequency": "bid"}
  }'
```

## Demo Path

1. Start the service: `docker-compose up -d` or `uvicorn src.backend.main:app --reload --port 8000`
2. Access the isolation chamber: `http://localhost:8000/src/frontend/isolate.html`
3. Simulate prescription operation: fill in prescription ID and AI suggestion, click "Accept" or "Modify"
4. Query audit log: `curl http://localhost:8000/audit/prescription/<id>`
5. View adoption rate statistics: `curl http://localhost:8000/stats/adoption-rate`
6. View HTML report: `http://localhost:8000/stats/report`
7. Access API documentation: `http://localhost:8000/docs`

## Deployment

### Docker Deployment (Recommended)

```bash
# Build and start
docker-compose up -d

# View logs
docker-compose logs -f

# Stop service
docker-compose down
```

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `DB_PATH` | Database path | `/data/audit.db` |
| `LOG_LEVEL` | Log level | `INFO` |
| `LLM_API_KEY` | LLM API key | `your_key_here` |
| `LLM_API_BASE` | LLM API base URL | `https://api.openai.com/v1` |
| `LLM_MODEL` | LLM model | `gpt-4o-mini` |
| `SUSPICIOUS_THRESHOLD_SECONDS` | Suspicious time difference threshold (seconds) | `3` |

## Project Structure

```
rx-isolate/
├── src/
│   ├── frontend/     # HTML/CSS/JS Isolation Chamber Frontend
│   ├── backend/      # FastAPI Backend
│   ├── api/         # API Routes
│   └── models/      # Data Models
├── tests/           # Tests
├── data/            # Data Directory
├── .env.example     # Environment Variables Template
├── requirements.txt # Python Dependencies
├── Dockerfile
└── docker-compose.yml
```

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
