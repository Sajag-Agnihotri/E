# E — Voice First AI assistant for daily lifestyle

> Connecting everything starting with food but later expanding into groceries, cabs, bikes, trains, flights to hotels. Reducing extraction, complexity, digital literacy gap for everyone.

**E** lets users discover and order food through natural language. Instead of scrolling through endless menus, you just talk — *"I'm craving something spicy and cheesy"* — and E finds the best matches across hundreds of restaurants, presents them conversationally, and handles the full checkout flow.

---

## Screenshots

<table>
  <tr>
    <td align="center"><img src="screenshots/main%20app%20ss/WhatsApp%20Image%202026-04-04%20at%2011.06.48%20PM%20%282%29.jpeg" width="180"/><br/><sub>AI Chat Discovery</sub></td>
    <td align="center"><img src="screenshots/main%20app%20ss/WhatsApp%20Image%202026-04-04%20at%2011.06.47%20PM.jpeg" width="180"/><br/><sub>Deals Store</sub></td>
    <td align="center"><img src="screenshots/main%20app%20ss/WhatsApp%20Image%202026-04-04%20at%2011.06.48%20PM.jpeg" width="180"/><br/><sub>Today's Deals</sub></td>
    <td align="center"><img src="screenshots/main%20app%20ss/WhatsApp%20Image%202026-04-04%20at%2011.06.48%20PM%20%281%29.jpeg" width="180"/><br/><sub>Restaurant Discovery</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="screenshots/main%20app%20ss/WhatsApp%20Image%202026-04-04%20at%2011.06.49%20PM.jpeg" width="180"/><br/><sub>Restaurant Menu</sub></td>
    <td align="center"><img src="screenshots/main%20app%20ss/WhatsApp%20Image%202026-04-04%20at%2011.06.49%20PM%20%281%29.jpeg" width="180"/><br/><sub>Pure Veg Options</sub></td>
    <td align="center"><img src="screenshots/main%20app%20ss/Screenshot%202026-04-04%20232406.png" width="180"/><br/><sub>Live Order Tracking</sub></td>
    <td align="center"><img src="screenshots/main%20app%20ss/Screenshot%202026-04-04%20232420.png" width="180"/><br/><sub>Delivery Confirmed</sub></td>
  </tr>
</table>

---

## System Architecture

```
User (React SPA)
    │
    ▼
┌─────────────────────────────────────────────────────────┐
│                    FastAPI Backend                      │
│                                                         │
│  ┌───────────────┐     ┌──────────────┐                 │
│  │   Domain      │───▶ │   Cuisine    │                 │
│  │  Classifier   │     │  Classifier  │                 │
│  │ (2-tier:      │     │ (sub-intent  │                 │
│  │  keyword →    │     │  routing)    │                 │
│  │  LLM fallback)│     └──────┬───────┘                 │
│  └──────┬────────┘           │                          │
│         ▼                    ▼                          │
│  ┌─────────────────────────────────────┐                │
│  │         DECIDER (LLM Call #1)       │                │
│  │  Analyzes intent + history →        │                │
│  │  outputs structured JSON action     │                │
│  │  (which tool to call + args)        │                │
│  └──────────────┬──────────────────────┘                │
│                 ▼                                       │
│  ┌─────────────────────────────────────┐                │
│  │           TOOL EXECUTION            │                │
│  │                                     │                │
│  │  ┌─────────┐    ┌────────────────┐  │                │
│  │  │  BM25   │    │   ChromaDB     │  │                │
│  │  │ Keyword │    │   Vector       │  │                │
│  │  │ Search  │    │   Similarity   │  │                │
│  │  └────┬────┘    └───────┬────────┘  │                │
│  │       └────────┬────────┘           │                │
│  │                ▼                    │                │
│  │     Reciprocal Rank Fusion          │                │
│  │     + MMR Diversity Re-ranking      │                │
│  └──────────────┬──────────────────────┘                │
│                 ▼                                       │
│  ┌─────────────────────────────────────┐                │
│  │      SYNTHESIZER (LLM Call #2)      │                │
│  │  Takes tool results → generates     │                │
│  │  warm, persona-driven response      │                │
│  └─────────────────────────────────────┘                │
│                                                         │
│  Session State Machine                                  │
│  discovery → refinement → checkout → completed          │
│                                                         │
└─────────────────────────────────────────────────────────┘
    │                           │
    ▼                           ▼
PostgreSQL / SQLite         ChromaDB
(sessions, orders,          (vector embeddings
 users, auth)               for semantic search)
```

### Pipeline Flow (Mermaid)

```mermaid
graph TD
    A[User Query] --> B{Domain Classifier}
    B -->|Food| C[Cuisine Classifier]
    B -->|Grocery| D[Grocery Pipeline]
    C --> E[Decider LLM]
    E -->|"JSON Action"| F{Tool Router}
    F -->|search| G[Hybrid Search]
    F -->|add_to_cart| H[Cart Manager]
    F -->|checkout| I[Order Flow]
    G --> G1[BM25 Keyword]
    G --> G2[ChromaDB Vectors]
    G1 --> G3[Score Fusion + MMR]
    G2 --> G3
    G3 --> J[Synthesizer LLM]
    H --> J
    I --> J
    J --> K[Streaming Response to UI]

    style A fill:#f97316,stroke:#ea580c
    style E fill:#3b82f6,stroke:#2563eb
    style J fill:#3b82f6,stroke:#2563eb
    style G fill:#8b5cf6,stroke:#7c3aed
    style K fill:#10b981,stroke:#059669
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| **Frontend** | React 19, Vite 7, Tailwind CSS v4 |
| **Backend** | Python, FastAPI, SQLAlchemy |
| **LLM** |  Local Llama3 8b via GGUF / Google Gemini (swappable) |
| **Vector DB** | ChromaDB with gemini embedding 2 for text/audio/video with a fallback to sentence-transformer embeddings |
| **Keyword Search** | BM25 (rank-bm25) with custom food ontology tokenizer |
| **Database** | PostgreSQL (prod) / SQLite (dev) |
| **Auth** | JWT (email/password) + OTP (phone) |
| **Real-time** | Server-Sent Events for streaming LLM responses |
| **Deployment** | Docker Compose (backend, frontend, ChromaDB, Postgres) |
| **Icons** | Lucide React |

---

## Key Technical Decisions

### Why Two LLM Calls Instead of One?

The **Decider-Synthesizer** split gives us:

1. **Deterministic tool routing** — The Decider outputs structured JSON (`{"action": "search", "query": "spicy paneer"}`), making it easy to test, debug, and audit which tool was called and why.
2. **Grounded responses** — The Synthesizer only sees real search results, never hallucinates menu items. It can't recommend a dish that doesn't exist in our data.
3. **Independent optimization** — We tune the Decider for precision (low temperature, strict schema) and the Synthesizer for personality (higher temperature, creative prose).

### Why Hybrid Search?

Neither keyword search nor semantic search works well alone for food:

- **BM25 alone** misses *"something spicy and comforting"* (no exact keyword match)
- **Vectors alone** miss *"paneer butter masala"* (exact dish name — keyword is king)

Our hybrid approach dynamically weights the two signals based on classified intent:
- Specific dish query → 90% BM25, 10% semantic
- Cuisine/vibe query → 30% BM25, 70% semantic
- General exploration → 50/50

### Why a Domain Classifier?

Users naturally switch contexts mid-conversation: *"Order me a biryani... actually, I'll cook at home — get me basmati rice and spices."* The two-tier classifier (fast keyword path → LLM fallback for ambiguous terms like "rice" or "butter") routes to the correct pipeline without re-prompting.

---

## Code Samples

These are simplified, annotated excerpts from the actual codebase. They show the core algorithms — not the full production code (which includes error handling, logging, caching, etc.).

### 1. Hybrid Search — BM25 + Vector Fusion

> [`code-samples/hybrid_search.py`](code-samples/hybrid_search.py)

The core of how E finds relevant menu items. Combines keyword matching (BM25) with semantic similarity (ChromaDB vectors), dynamically weighted by query intent.

### 2. Two-Tier Domain Classifier

> [`code-samples/domain_classifier.py`](code-samples/domain_classifier.py)

Routes user queries to the correct pipeline (food ordering vs. grocery shopping). Fast keyword path handles 90%+ of queries instantly; LLM fallback resolves ambiguous terms like "rice" or "butter."

### 3. Decider-Synthesizer Agent Pipeline

> [`code-samples/agent_pipeline.py`](code-samples/agent_pipeline.py)

The two-stage LLM orchestration that powers every conversation turn. The Decider chooses what to do; the Synthesizer explains the results.

---

## What's Not in This Repo

This is a showcase repo — the full production codebase is private. Excluded:

- Restaurant/menu dataset (proprietary partner data)
- API keys, environment configs, secrets
- Full business logic (pricing, coupons, merchant dashboard)
- Database schemas and migrations
- Deployment configs

---

## Local Development

The full app runs with Docker Compose:

```bash
docker-compose up --build
# Backend:  localhost:8000
# Frontend: localhost:5173
# ChromaDB: localhost:8002
# Postgres: localhost:5432
```

Or individually:

```bash
# Backend
python -m backend.app

# Frontend
cd frontend && npm run dev
```

---

## Status

Actively developed. Current features:
- Conversational food discovery and ordering
- Multi-restaurant search across 200+ restaurants
- Real-time streaming responses
- Cart management with quantity controls
- Coupon system and checkout flow
- Order tracking with merchant notifications
- Dark mode with dual brand color system
- Grocery shopping pipeline
- Phone OTP + email/password auth
- Merchant dashboard (separate app)
- Rider dashboard (separate app)

---

Built by a solo developer shipping real products.
