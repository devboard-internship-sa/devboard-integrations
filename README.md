# DevBoard Integrations & Webhooks Microservice

A backend service built with **Flask**, **SQLAlchemy**, **Redis Streams**, and **PostgreSQL**, responsible for ingesting external webhooks (e.g., GitHub, GitLab), dispatching notifications (Slack, Discord, Email), and managing integration delivery logs for the DevBoard ecosystem.

## Requirements & Setup

Follow these steps to set up and run the service locally.

### 1. Prerequisites

- Python 3.12+
- PostgreSQL database running locally or via Docker
- Redis instance running locally or via Docker

### 2. Create and Activate Virtual Environment

```bash
# Create virtual environment
python -m venv .venv

# Activate on Linux / macOS
source .venv/bin/activate

# Activate on Windows (PowerShell)
.venv\Scripts\Activate.ps1

# Activate on Windows (CMD)
.venv\Scripts\activate.bat
```

### 3. Install Dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

## Environment Configuration

### 1. Copy the environment file

```bash
cp .env.example .env
```

### 2. Update `.env`

Configure the required environment variables inside `.env`.

---

## Database migrations

Ensure your PostgreSQL instance is running and the database specified in `DATABASE_URL` exists.

Apply all database migrations using Alembic:

```bash
alembic upgrade head
```

(Optional) If you modify SQLAlchemy models in the future, generate new migration scripts with:

```bash
alembic revision --autogenerate -m "describe changes"
```

Or these two it the ones above are not working:

```bash
python -m alembic revision --autogenerate -m "describe change"

python -m alembic upgrade head
```

--- 

## Running the Server & Workers

### 1. Start the Flask API (ASGI Mode via Uvicorn)

Start the local API development server on port 8002:

```bash
uvicorn app.main:asgi_app --host 127.0.0.1 --port 8002 --reload
```

The service will be live at `http://127.0.0.1:8002`.

Health check endpoint: `http://127.0.0.1:8002/health/`

### 2. Start the Background Stream Worker 

Start the background workers to consume events from Redis Streams and dispatch notifications:

```bash
py -m app.workers.integrations_worker
```

```bash
py -m app.workers.notifications_worker
```

### 3. Start ngrok for GitHub/GitLab Webhook Testing

Start ngrok to expose your local application so you can test inbound webhooks from GitHub and GitLab, including ticket key mentions:

```bash
ngrok http 8002
```

Use the generated public URL as the webhook URL in your GitHub or GitLab webhook configuration.

### 4. Monitor and manage the Redis Event Stream

Connect to the Redis container:

```bash
docker exec -it devboard-redis redis-cli
```

View all messages in the event stream:

```bash
XRANGE stream:events:core - +
```

Clear all messages from the stream:

```bash
XTRIM stream:events:core MAXLEN 0
```