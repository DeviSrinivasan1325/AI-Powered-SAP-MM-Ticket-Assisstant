# 🤖 SAP MM AI Ticket Resolution Assistant

A production-quality multi-agent AI system for resolving SAP MM support tickets
using LangGraph, FAISS RAG, Groq (LLaMA 3.3 70B), and Streamlit.

## Quick Start

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Get a free Groq API key
Visit https://console.groq.com → Sign up → Create API Key

### 3. Run the app
```bash
streamlit run app.py
```

### 4. First-time setup
- Enter your Groq API key in the sidebar
- Click **Build KB Index** in the sidebar (takes ~60 seconds, one-time)
- Submit your first SAP MM ticket!

## Project Structure
```
sap_mm_assistant/
├── app.py                      # Streamlit UI (all pages)
├── requirements.txt
├── README.md
├── agents/
│   ├── __init__.py
│   └── workflow.py             # All 6 LangGraph agents
├── utils/
│   ├── __init__.py
│   ├── database.py             # SQLite ticket persistence
│   └── vector_store.py         # FAISS index builder & loader
└── data/
    ├── historical_tickets.csv  # 100 SAP MM tickets with resolutions
    ├── knowledge_base.csv      # 20 SAP MM KB articles
    └── faiss_store.pkl         # Built index (auto-generated)
```

## Multi-Agent Architecture
```
User Issue → Agent 1 (Classification) → Agent 2 (RAG Search) → Agent 3 (Resolution)
                                                                        ↓
                                                               [User Feedback]
                                                                  ↙       ↘
                                                              Yes            No
                                                               ↓             ↓
                                                       Agent 6 (Summary)  Agent 5 (Escalation)
                                                                               ↓
                                                                       Agent 6 (Summary)
```

## Technologies
| Component      | Technology                          |
|----------------|-------------------------------------|
| AI Agents      | LangGraph + LangChain               |
| LLM            | LLaMA 3.3 70B via Groq API (free)   |
| Vector Search  | FAISS + HuggingFace all-MiniLM-L6-v2|
| UI             | Streamlit                           |
| Database       | SQLite                              |
| Language       | Python 3.11+                        |

## Pages
- **New Ticket** — Submit and resolve SAP MM issues
- **All Tickets** — Browse, filter, and search all tickets
- **Analytics** — KPIs, charts, and export to CSV
- **Build KB Index** — Build/rebuild the FAISS vector index
