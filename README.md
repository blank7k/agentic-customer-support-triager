# 🛡️ Triager.io — AI Agentic Customer Support Triager

> An agentic AI customer-support platform that combines multi-agent orchestration, policy-aware reasoning, human-in-the-loop approvals, security guardrails, model routing, telemetry, and cloud deployment.

🔗 **Live Demo:** http://13.200.242.216:3000  
📂 **GitHub:** https://github.com/blank7k/agentic-customer-support-triager

---

## 📌 Overview

Customer support automation is easy to demonstrate with a single LLM call.

The harder problem is making an AI system that can:

- understand complex support requests
- route work to specialized agents
- follow company policies
- handle sensitive information safely
- stop before performing high-risk actions
- allow humans to approve or reject those actions
- maintain execution state
- provide visibility into model usage and performance

**Triager.io** was built to explore that problem.

It is a full-stack AI customer-support triaging platform built around a **LangGraph multi-agent workflow**, with a **FastAPI backend**, **Next.js frontend**, **LiteLLM model gateway**, **Supabase PostgreSQL**, and **Dockerized AWS EC2 deployment**.

---

# ✨ Key Features

## 🤖 Multi-Agent Customer Support

Instead of sending every request directly to one LLM, Triager.io uses a LangGraph workflow with specialized worker nodes.

### Lead Support Planner

The planner analyzes an incoming customer request and breaks complex requests into structured tasks.

### 💳 Billing Specialist

Handles billing-related requests such as:

- Invoice lookups
- Double charges
- Payment issues

### 🚚 Shipping Specialist

Handles shipping-related requests including:

- Carrier status
- Delivery status
- Transit updates
- Delivery dates

### 💰 Refund Specialist

Performs policy-aware refund verification including:

- Return windows
- Damage windows
- Policy date calculations
- Refund eligibility

### ✍️ Response Synthesizer

Combines the outputs from the specialized workers into a single coherent customer response.

---

# 👨‍💻 Human-in-the-Loop AI Governance

One of the main goals of this project was to avoid blindly allowing an AI system to execute sensitive actions.

For example:

```text
Customer Request
       ↓
Planner
       ↓
Refund Specialist
       ↓
Policy Verification
       ↓
Is the action high-risk?
      / \
    YES  NO
     ↓    ↓
 Manager  Continue
 Approval
     ↓
Approve / Reject
     ↓
Response Synthesis
```

High-value refund requests can interrupt the LangGraph workflow and enter a **Manager Approval Queue**.

The manager can:

* inspect the case
* review the retrieved policy
* inspect worker actions
* add a review note
* approve the request
* reject the request

The workflow can then resume from its saved execution state.

This makes the system **human-supervised rather than blindly autonomous**.

---

# 🛡️ Security Guardrails

The system includes input and output guardrails designed to prevent unsafe or unintended behavior.

### PII Redaction

Sensitive information can be masked before being passed further through the workflow.

Examples include:

```text
[EMAIL]
[PHONE]
[CREDIT_CARD]
```

### Prompt Injection Protection

Input guardrails check for suspicious instructions and prompt-injection/jailbreak patterns before processing.

### Output Validation

Generated responses are also passed through validation before being returned to the user.

---

# 🧠 LiteLLM Model Gateway

Triager.io uses a LiteLLM gateway to separate application logic from model providers.

Different tasks can be routed to different models.

### Current routing

| Task | Model |
| --- | --- |
| Planning / Reasoning | Gemini 3.1 Flash Lite |
| Fast Response / Synthesis | Groq Llama 3.3 70B |

The gateway also provides:

* Model routing
* Fallback support
* Caching
* Token tracking
* Latency tracking
* Cost telemetry

This allows model providers to be changed without rewriting the entire agent architecture.

---

# 📊 Telemetry & Observability

Triager.io includes a telemetry dashboard for monitoring the AI gateway.

It currently tracks:

* Total gateway calls
* Token usage
* Model invocation distribution
* Cache hit rate
* Latency
* Cost metrics
* Approval metrics
* System activity

Example:

```text
              LiteLLM Gateway
                    │
        ┌───────────┴───────────┐
        ↓                       ↓
   Gemini 3.1              Groq Llama 3.3
        │                       │
        └───────────┬───────────┘
                    ↓
              Telemetry
                    ↓
             Dashboard
```

---

# 💬 Customer Support Workspace

The frontend provides a dedicated customer workspace with:

* Customer dashboard
* Live support chat
* Support tickets
* Conversation history
* Ticket timeline
* Verification status
* Authentication

The application also includes a separate manager interface for operational workflows.

---

# 🔐 Authentication & Authorization

Authentication and persistence are handled through Supabase.

The system uses:

* Supabase Auth
* JWT-based authentication
* Role-based access control
* PostgreSQL
* Row Level Security (RLS)

Different roles have different access levels:

```text
Customer
   ↓
Customer Dashboard
   ↓
Chat / Tickets

Manager
   ↓
Manager Dashboard
   ↓
Approvals / Telemetry / Operations
```

---

# 🏗️ System Architecture

```mermaid
flowchart TD

    USER["Customer / Manager UI
    Next.js 16 + React 19"]

    AWS["AWS EC2
    Ubuntu Server"]

    DOCKER["Docker Compose"]

    FRONTEND["Frontend Container
    Next.js
    :3000"]

    BACKEND["Backend Container
    FastAPI
    :8000"]

    AUTH["Supabase Auth
    JWT + RLS"]

    GUARD["Security Guardrails
    PII Redaction
    Prompt Injection Checks"]

    PLANNER["LangGraph
    Lead Support Planner"]

    BILLING["Billing Specialist"]

    SHIPPING["Shipping Specialist"]

    REFUND["Refund Specialist"]

    CHECKPOINT["State Checkpoint
    LangGraph Memory"]

    HITL["Human-in-the-Loop
    Manager Approval"]

    SYNTH["Response Synthesizer"]

    LITELLM["LiteLLM Gateway"]

    GEMINI["Gemini 3.1 Flash Lite"]

    GROQ["Groq Llama 3.3 70B"]

    TELEMETRY["Telemetry Dashboard"]

    DB[("Supabase PostgreSQL")]

    USER --> AWS
    AWS --> DOCKER

    DOCKER --> FRONTEND
    DOCKER --> BACKEND

    FRONTEND --> BACKEND

    BACKEND --> AUTH
    AUTH --> GUARD
    GUARD --> PLANNER

    PLANNER --> BILLING
    PLANNER --> SHIPPING
    PLANNER --> REFUND

    PLANNER --> LITELLM

    LITELLM --> GEMINI
    LITELLM --> GROQ

    BILLING --> CHECKPOINT
    SHIPPING --> CHECKPOINT
    REFUND --> CHECKPOINT

    CHECKPOINT --> HITL
    CHECKPOINT --> SYNTH

    HITL --> SYNTH

    SYNTH --> DB

    LITELLM --> TELEMETRY
```

---

# ☁️ AWS Deployment

The application is currently deployed on an **AWS EC2 Ubuntu server** using Docker Compose.

Current deployment architecture:

```text
Internet
   │
   ▼
AWS EC2 Public IP
   │
   ├── :3000 → Next.js Frontend
   │
   └── :8000 → FastAPI Backend
                │
                ├── LangGraph
                ├── LiteLLM
                └── Supabase
```

Docker Compose manages the application containers:

```text
AWS EC2
   │
   └── Docker Compose
          │
          ├── frontend container
          │
          └── backend container
```

The current version is deployed directly through Docker Compose on EC2.

---

# 🐳 Docker

Both frontend and backend are containerized.

Start the complete application with:

```bash
docker compose up --build -d
```

Check running containers:

```bash
docker ps
```

View backend logs:

```bash
docker compose logs backend --tail=100
```

Stop the application:

```bash
docker compose down
```

---

# ⚙️ Environment Configuration

## Backend

Create:

```text
backend/.env
```

Example:

```env
OPENAI_API_KEY=your_openai_key
Gemini_API_Key=your_gemini_key
groq_api_key=your_groq_key
TAVILY_API_KEY=your_tavily_key

SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your_supabase_anon_key
SUPABASE_SERVICE_ROLE_KEY=your_supabase_service_role_key
```

## Frontend

Create:

```text
frontend/.env.local
```

Example:

```env
NEXT_PUBLIC_SUPABASE_URL=https://your-project.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=your_supabase_anon_key

NEXT_PUBLIC_API_URL=http://localhost:8000
```

For the current EC2 deployment, the frontend API URL points to the EC2 backend endpoint.

> ⚠️ Never commit real API keys, service-role keys, or secrets to GitHub.

---

# 🚀 Local Development

## Prerequisites

* Python 3.13+
* Node.js 20+
* npm
* Docker
* Docker Compose
* Supabase project
* Required LLM API keys

---

## Backend

```bash
cd backend
```

Create the virtual environment:

```bash
uv venv
```

Activate it on Windows:

```bash
.venv\Scripts\activate
```

Or Linux/macOS:

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
uv pip install -r requirements.txt
```

Run FastAPI:

```bash
python -m uvicorn api.main:app --reload --port 8000
```

Backend API:

```text
http://localhost:8000
```

Swagger documentation:

```text
http://localhost:8000/docs
```

---

# 🎨 Frontend

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Run the development server:

```bash
npm run dev
```

Frontend:

```text
http://localhost:3000
```

---

# 📁 Project Structure

```text
agentic-customer-support-triager/
│
├── backend/
│   ├── api/
│   │   ├── routers/
│   │   └── services/
│   │
│   ├── graph.py
│   ├── nodes.py
│   ├── llm_gateway.py
│   ├── guardrails.py
│   ├── approval_policy.py
│   ├── human_approval.py
│   ├── retriever.py
│   ├── state.py
│   ├── prompts.py
│   ├── config.py
│   └── pyproject.toml
│
├── frontend/
│   ├── app/
│   ├── components/
│   └── ...
│
├── docker-compose.yml
├── README.md
└── .gitignore
```

---

# 🧪 Example Workflow

A typical high-risk refund request can follow this path:

```text
Customer:
"I want a refund for my damaged order."

        ↓

Authentication

        ↓

Security Guardrails

        ↓

LangGraph Planner

        ↓

Refund Specialist

        ↓

Policy Retrieval
+ Date/Window Verification

        ↓

Refund Amount Check

        ↓

High-Risk?
     /       \
   YES       NO
    ↓         ↓
Manager      Continue
Approval

    ↓
Approve / Reject

        ↓

Response Synthesizer

        ↓

Customer Response

        ↓

Ticket + Telemetry
```

---

# 📚 What I Learned Building This

This project started as an AI application.

It ended up teaching me much more than LLM integration.

I worked with:

* Agentic AI architecture
* LangGraph stateful workflows
* Human-in-the-loop systems
* LLM model routing
* Prompt security
* PII handling
* API development
* Authentication
* PostgreSQL
* Docker
* Docker Compose
* Linux
* AWS EC2
* Security Groups
* Networking
* CORS
* Production debugging

One of the biggest lessons was that:

> **Building the application is only part of software engineering. Getting all the pieces to work together in a real environment is another problem entirely.**

---

# 🚧 Roadmap

The current version is **v1** and is running on AWS EC2.

Next improvements planned:

* [ ] Custom domain
* [ ] HTTPS / TLS
* [ ] Nginx reverse proxy
* [ ] GitHub Actions CI/CD
* [ ] Improved monitoring and alerting
* [ ] Production database backup strategy
* [ ] Better application health checks
* [ ] Improved logging and error tracking
* [ ] Infrastructure hardening
* [ ] Horizontal scaling
* [ ] Load Balancer
* [ ] Auto Scaling

Current architecture:

```text
Single EC2
    ↓
Docker Compose
    ↓
Frontend + Backend
```

Future architecture:

```text
Domain
   ↓
HTTPS
   ↓
Nginx / Load Balancer
   ↓
Application Infrastructure
   ↓
Multiple Instances
   ↓
Auto Scaling
```

---

# 📸 Screenshots

### Customer Dashboard

*Add screenshot here*

### Manager HITL Approval Queue

*Add screenshot here*

### Telemetry Dashboard

*Add screenshot here*

### AWS / Docker Deployment

*Add screenshot here*

---

# 🛠️ Tech Stack

| Category | Technologies |
| --- | --- |
| Frontend | Next.js 16, React 19, TypeScript, Tailwind CSS |
| Backend | Python, FastAPI, Uvicorn |
| Agent Framework | LangGraph |
| LLM Gateway | LiteLLM |
| AI Models | Gemini, Groq Llama |
| Database | Supabase PostgreSQL |
| Authentication | Supabase Auth, JWT |
| Authorization | Row Level Security (RLS), RBAC |
| Containerization | Docker, Docker Compose |
| Cloud | AWS EC2 |
| OS | Ubuntu Linux |

---

# 📄 License

This project is currently a personal learning and portfolio project.

If a license is added in the future, it will be documented here.
