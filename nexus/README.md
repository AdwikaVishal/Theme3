# NEXUS — Autonomous Operations Intelligence Platform

NEXUS is a multi-agent, autonomous SRE platform designed to handle incident response end-to-end. It receives events from monitoring systems, launches specialized agents to investigate, correlates findings into an RCA, and can execute remediation actions like rollbacks.

## 🚀 Quick Start

Ensure you have **Docker** and **Docker Compose** installed.

1. **Clone and Configure**
   ```bash
   cp .env.example .env
   # Edit .env with your API keys (Anthropic, Slack, Datadog, etc.)
   ```

2. **Launch Infrastructure**
   ```bash
   docker compose up --build
   ```

3. **Access NEXUS**
   - **Dashboard:** [http://localhost:3000](http://localhost:3000)
   - **API Docs:** [http://localhost:8000/docs](http://localhost:8000/docs)
   - **OTel Tracing (if enabled):** Local OTLP collector

## 🏗 Architecture

- **Backend:** FastAPI (Python 3.12)
- **Orchestration:** LangGraph (StateGraph with checkpointers)
- **Agent System:** Specialized LLM-powered agents (Anthropic Claude 3.5 Sonnet)
- **Task Queue:** Celery + Redis
- **Database:** PostgreSQL (SQLAlchemy 2.0)
- **Semantic Memory:** Qdrant (Vector DB)
- **Event Bus:** Redis Streams (for live WebSockets)
- **Observability:** OpenTelemetry + Structured Logging

## 🤖 Specialized Agents

- **MetricsAgent:** Analyzes Datadog/Prometheus for anomalies.
- **ErrorAgent:** Investigates Sentry stack traces and trends.
- **DeployAgent:** Correlates GitHub/ArgoCD deployment history.
- **SynthesisAgent:** Unified reasoning and RCA generation.
- **RecoveryAgent:** Executes K8s rollbacks and remediation.
- **CommunicationsAgent:** Real-time Slack/Jira updates.

## 🛠 Development

**Prerequisites:** Python 3.12, Node.js 20

```bash
# Install backend dependencies
cd backend
pip install -e .

# Run backend (dev mode)
uvicorn app.main:app --reload

# Run worker
celery -A app.queue.tasks worker --loglevel=info

# Install frontend dependencies
cd frontend
npm install

# Run frontend (dev mode)
npm run dev
```

## 📜 License

MIT
