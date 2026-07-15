# Multi-Agent Research Assistant

An AI-powered **Multi-Agent Research Assistant** built with **FastAPI**, **LangChain**, **ChromaDB**, **Hugging Face Embeddings**, **Google Gemini**, **Groq**, and **Tavily Search**.

The application allows users to:

- Upload research papers (PDFs)
- Build a Retrieval-Augmented Generation (RAG) knowledge base
- Ask questions about uploaded documents
- Perform autonomous web research using multiple AI agents
- Generate structured research reports

---

# Features

- Multi-Agent AI Architecture
- Retrieval-Augmented Generation (RAG)
- PDF Upload & Processing
- Chroma Vector Database
- Hugging Face Sentence Transformers
- Google Gemini Integration
- Automatic Groq Fallback
- Tavily Web Search
- FastAPI REST APIs
- Swagger UI
- Docker & Docker Compose Support

---

# Architecture

```text
                           User
                             │
                             ▼
                      FastAPI Backend
                             │
                             ▼
                     Research Workflow
                             │
        ┌────────────────────┼────────────────────┐
        │                    │                    │
        ▼                    ▼                    ▼
 Planner Agent        Research Agent      Search Agent
        │                    │                    │
        │                    ▼                    │
        │            Researcher Agent             │
        │                    │                    │
        └──────────────┬─────┴─────┬──────────────┘
                       ▼           ▼
               Summarizer Agent   Writer Agent
                       │           │
                       └─────┬─────┘
                             ▼
                      Report Agent
                             │
                             ▼
                        LLM Service
                  Gemini → Groq Fallback
                             │
           ┌─────────────────┴─────────────────┐
           │                                   │
           ▼                                   ▼
      Tavily Search                     RAG Service
                                               │
                                               ▼
                                        Chroma Vector DB
```

---

# Agent Responsibilities

## Planner Agent

Creates a structured research plan by breaking complex user queries into manageable steps.

---

## Research Agent

Coordinates the overall research workflow and manages communication between specialized agents.

---

## Researcher Agent

Performs in-depth analysis of retrieved information and extracts key insights.

---

## Search Agent

Searches the web using Tavily API and retrieves relevant information.

---

## Summarizer Agent

Summarizes research papers and retrieved web content into concise, meaningful summaries.

---

## Writer Agent

Produces well-written responses by combining research findings into coherent explanations.

---

## Report Agent

Generates structured research reports from the collected information.

---

# RAG Pipeline

```text
Upload PDF
     │
     ▼
PyPDFLoader
     │
     ▼
RecursiveCharacterTextSplitter
     │
     ▼
HuggingFace Embeddings
     │
     ▼
Chroma Vector Database
     │
     ▼
Similarity Search
     │
     ▼
LLM (Gemini → Groq)
     │
     ▼
Answer
```

---

# Tech Stack

## Backend

- Python 3.12
- FastAPI
- Uvicorn

## AI Framework

- LangChain

## Embedding Model

- sentence-transformers/all-MiniLM-L6-v2

## Vector Database

- ChromaDB

## Large Language Models

- Google Gemini
- Groq

## Search

- Tavily Search API

## PDF Processing

- PyPDFLoader

## Containerization

- Docker
- Docker Compose

---

# Project Structure

```text
multi_agent_research_assistant/

├── agents/
│   ├── __init__.py
│   ├── planner_agent.py
│   ├── report_agent.py
│   ├── research_agent.py
│   ├── researcher_agent.py
│   ├── search_agent.py
│   ├── summarizer_agent.py
│   └── writer_agent.py
│
├── api/
│   ├── chat.py
│   ├── research.py
│   └── upload.py
│
├── core/
│   └── config.py
│
├── orchestration/
│   └── workflow.py
│
├── services/
│   ├── llm_service.py
│   ├── rag_service.py
│   └── tavily_service.py
│
├── uploads/
├── vectorstore/
├── reports/
├── logs/
│
├── Dockerfile
├── docker-compose.yml
├── main.py
├── pyproject.toml
├── uv.lock
└── README.md
```

---

# API Endpoints

## Upload PDF

```
POST /upload
```

Uploads a PDF and stores its embeddings in ChromaDB.

---

## Chat with Uploaded Document

```
POST /chat
```

Example Request

```json
{
  "question": "Summarize this paper."
}
```

---

## Research Endpoint

```
POST /research
```

Example Request

```json
{
  "query": "Recent advances in Large Language Models"
}
```

---

# Environment Variables

Create a `.env` file.

```env
GOOGLE_API_KEY=your_google_api_key

GROQ_API_KEY=your_groq_api_key

TAVILY_API_KEY=your_tavily_api_key
```

---

# Installation

## Clone Repository

```bash
git clone https://github.com/yourusername/multi_agent_research_assistant.git

cd multi_agent_research_assistant
```

---

## Install Dependencies

Using UV

```bash
uv sync
```

Or using pip

```bash
pip install -r requirements.txt
```

---

# Running Locally

```bash
uv run uvicorn main:app --reload
```

Application

```
http://localhost:8000
```

Swagger UI

```
http://localhost:8000/docs
```

---

# Running with Docker

## Build

```bash
docker compose build
```

## Start

```bash
docker compose up
```

## Stop

```bash
docker compose down
```

Application

```
http://localhost:8000
```

Swagger UI

```
http://localhost:8000/docs
```

---

# LLM Failover

The application first attempts to use **Google Gemini**.

If Gemini encounters:

- Rate limits
- Quota exceeded
- Temporary API errors

the request is automatically routed to **Groq**.

```text
User
 │
 ▼
Gemini
 │
 ├── Success
 │      │
 │      ▼
 │   Response
 │
 └── Failure
        │
        ▼
      Groq
        │
        ▼
    Response
```

---

# Workflow

```text
User Query
      │
      ▼
Planner Agent
      │
      ▼
Research Agent
      │
      ▼
Search Agent
      │
      ▼
Researcher Agent
      │
      ▼
Summarizer Agent
      │
      ▼
Writer Agent
      │
      ▼
Report Agent
      │
      ▼
Final Response
```

---

# Current Capabilities

- Upload PDF documents
- Generate document embeddings
- Store embeddings in ChromaDB
- Ask questions about uploaded PDFs
- Generate paper summaries
- Multi-agent research workflow
- Web search with Tavily
- Gemini and Groq LLM support
- Dockerized deployment
- Swagger API documentation

---

# Future Improvements

- Hybrid Search (Vector + BM25)
- Cross-Encoder Reranking
- Multi-PDF Retrieval
- Conversation Memory
- Citation Generation
- Streaming Responses
- PDF Report Export
- Authentication & Authorization
- Kubernetes Deployment
- Multi-LLM Routing
- Agent Memory
- LangGraph Integration

---

# Example Use Cases

- Research paper summarization
- Literature review assistance
- Question answering over PDFs
- Academic research
- Technical document analysis
- AI-assisted report generation
- Web-assisted research

---

# Screenshots

You can add screenshots for:

- Swagger UI
- PDF Upload API
- Chat API
- Research API
- Docker Containers
- Vector Database
- Generated Research Reports

---

# License

This project is licensed under the **MIT License**.

---

# Acknowledgements

- FastAPI
- LangChain
- ChromaDB
- Hugging Face
- Google Gemini
- Groq
- Tavily Search
- Docker

---

# Author

**Prerna Mishra**

GitHub: https://github.com/prerna-m01

