# TCS Financial Forecasting Agent

An AI-powered FastAPI application that generates business outlook forecasts for Tata Consultancy Services (TCS) by automatically analyzing financial documents and earnings call transcripts using Agents and advanced tools with RAG (Retrieval-Augmented Generation), multi-step reasoning workflows.

## 🎯 Project Overview

Forecasting Agent:

- **Automatically extracts financial metrics** from quarterly and annual reports (revenue, profit, margins, EPS)
- **Performs semantic analysis** across earnings call transcripts to identify management sentiment, recurring themes, and forward-looking statements
- **Synthesizes quantitative and qualitative insights** into structured JSON forecasts
- **Uses deep research workflows** with iterative refinement to ensure comprehensive analysis
- **Provides real-time status updates** via WebSocket connections
- **Logs all requests and responses** to MySQL for audit and analysis
- **Tracking and observability of all requests and responses** to Langfuse for tracing and analysis (Monitoring and Observability)

### Key Features

- **Smart Document Selection**: Automatically selects relevant documents based on quarter/ years requirements
- **Multi-Step Reasoning**: Uses LangGraph workflows for iterative research and refinement
- **RAG-Based Analysis**: Semantic search across vectorized document collections
- **Structured Output**: Generates readable JSON forecasts with citations
- **Comprehensive Logging**: All operations logged to MySQL database

---


## ⚙️ Setup Instructions

### Prerequisites

- **Python**: 3.11 or higher
- **MySQL**: 8.0 or higher
- **Operating System**: Windows, macOS, or Linux
- **API Key**: NVIDIA API key (or compatible OpenAI API)

### Step 1: Clone the Repository

```bash
git clone <repository-url>
cd s7works
```

### Step 2: Create Virtual Environment

#### Windows

```powershell
# Create virtual environment
python -m venv venv

# Activate virtual environment
venv\Scripts\activate

# Verify activation (you should see (venv) in prompt)
python --version
```

#### macOS / Linux

```bash
# Create virtual environment
python3 -m venv venv

# Activate virtual environment
source venv/bin/activate

# Verify activation (you should see (venv) in prompt)
python --version
```

### Step 3: Install Dependencies

```bash
# Upgrade pip first
pip install --upgrade pip

# Install all dependencies
pip install -r requirements.txt
```

**Note**: The first installation may take several minutes as it downloads:
- Sentence Transformers model (~90MB)
- ChromaDB dependencies
- LangChain and related packages

### Step 4: Set Up MySQL Database

#### Windows

1. **Install MySQL** (if not already installed):
   - Download from [MySQL Downloads](https://dev.mysql.com/downloads/mysql/)
   - Install MySQL Server 8.0+
   - Note your root password during installation

2. **Create Database**:
   ```powershell
   # Connect to MySQL (replace 'root' and 'your_password' with your credentials)
   mysql -u root -p
   ```

   Then run:
   ```sql
   CREATE DATABASE IF NOT EXISTS tcs_forecast CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   USE tcs_forecast;
   ```

   Or use the provided script:
   ```powershell
   mysql -u root -p < setup_db.sql
   ```

#### macOS (Homebrew)

```bash
# Install MySQL if not present
brew install mysql

# Start MySQL service
brew services start mysql

# Create database
mysql -u root -p < setup_db.sql
```

#### Linux (Ubuntu/Debian)

```bash
# Install MySQL
sudo apt-get update
sudo apt-get install mysql-server

# Start MySQL service
sudo systemctl start mysql
sudo systemctl enable mysql

# Create database
mysql -u root -p < setup_db.sql
```

**Note**: If MySQL is in recovery mode or uses socket connections, the application will automatically detect and use the appropriate connection method (TCP or Unix socket).

### Step 5: Configure Environment Variables

Create a `.env` file in the project root:

```bash
# Windows
copy .env.example .env
# Or create manually

# macOS / Linux
cp .env.example .env
# Or create manually
```

Edit `.env` with your configuration:

```env
# LLM Configuration
API_KEYS=["your-api-key-1", "your-api-key-2"]  # Can provide multiple for rotation
MODEL_NAME=openai/gpt-oss-120b
BASE_URL=https://integrate.api.nvidia.com/v1
REASONING_EFFORT=high

# Database Configuration
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_NAME=tcs_forecast

# Embedding Model Configuration
EMBEDDING_MODEL_NAME=sentence-transformers/all-MiniLM-L6-v2
EMBEDDING_MODEL_DEVICE=cpu
EMBEDDING_MODEL_CACHE_FOLDER=./models

# Application Settings
DOCUMENTS_DIR=documents
CHROMA_DB_PATH=chroma_financial_db

# Chroma Collection Names
ANNUAL_COLLECTION_NAME=annual_reports
QUARTERLY_COLLECTION_NAME=quarterly_reports
CONFERENCE_MEET_PPT_COLLECTION_NAME=conference_meet_ppt
CONFERENCE_MEET_TRANSCRIPT_COLLECTION_NAME=conference_meet_transcript

Langfuse Tracing (set to false to disable)
LANGFUSE_TRACING_ENABLED=false
LANGFUSE_PUBLIC_KEY=public_key
LANGFUSE_SECRET_KEY=secret_key
LANGFUSE_ENDPOINT=https://cloud.langfuse.com
```

**Important Notes**:
- `API_KEYS` must be a JSON array string, even for a single key: `["key1"]`
- Because of the rate limiting of the API, it is recommended to use multiple API keys to avoid rate limiting.
- For multiple API keys, use: `["key1", "key2", "key3"]`
- The application will rotate through API keys automatically
- MySQL password should match your MySQL root password

### Step 6: Prepare Documents

Place your financial documents in the following directory structure:

```
documents/
├── annual_reports/
│   ├── Financial Year 2022.pdf
│   ├── Financial Year 2023.pdf
│   └── Financial Year 2024.pdf
├── quarterly_reports/
│   ├── Dec 2022.pdf
│   ├── Mar 2023.pdf
│   ├── Jun 2023.pdf
│   └── Sep 2023.pdf
├── conference_meet_ppt/
│   ├── Apr 2023.pdf
│   ├── Jul 2023.pdf
│   └── Oct 2023.pdf
└── conference_meet_transcript/
    ├── Apr 2023.pdf
    ├── Jul 2023.pdf
    └── Oct 2023.pdf
```

**Filename Format Requirements**:
- **Annual Reports**: `Financial Year YYYY.pdf` (e.g., `Financial Year 2024.pdf`)
- **Quarterly Reports**: `MMM YYYY.pdf` (e.g., `Dec 2024.pdf`, `Mar 2025.pdf`)
- **Conference PPT/Transcript**: `MMM YYYY.pdf` (e.g., `Apr 2024.pdf`)

**Quarter Mapping**:
- Q1: Apr, May, Jun
- Q2: Jul, Aug, Sep
- Q3: Oct, Nov, Dec
- Q4: Jan, Feb, Mar

### Step 7: Ingest Documents into Vector Database

Run the ingestion script to process and index all documents:

```bash
python ingestion.py
```

This will:
1. Parse all PDF files in the documents directory
2. Extract text and tables from each page
3. Generate embeddings using Sentence Transformers
4. Store in ChromaDB with metadata (year, quarter, page number, etc.)
5. Display statistics about ingested documents

**Expected Output**:
```
Processing 4 annual reports...
  Processing: Financial Year 2022.pdf
  ✓ Ingested 120 pages from Financial Year 2022.pdf
  ...
  
📊 COLLECTION STATISTICS
======================================================================
Annual Reports:             480 documents
Quarterly Reports:          240 documents
Conference Meet PPT:       180 documents
Conference Meet Transcript: 200 documents
Total Documents:           1100
======================================================================

✅ Ingestion complete!
📁 ChromaDB stored at: chroma_financial_db
```

**Note**: First ingestion may take 10-30 minutes depending on document count and size.

---

## 🔧 Configuration

### Environment Variables Reference

All configuration is done via `.env` file. Key variables:

| Variable | Description | Default |
|----------|-------------|---------|
| `API_KEYS` | JSON array of API keys | Required |
| `MODEL_NAME` | LLM model identifier | `openai/gpt-oss-120b` |
| `BASE_URL` | API endpoint URL | `https://integrate.api.nvidia.com/v1` |
| `REASONING_EFFORT` | Reasoning effort level | `high` |
| `DB_HOST` | MySQL host | `localhost` |
| `DB_PORT` | MySQL port | `3306` |
| `DB_USER` | MySQL username | `root` |
| `DB_PASSWORD` | MySQL password | Required |
| `DB_NAME` | Database name | `tcs_forecast` |
| `EMBEDDING_MODEL_NAME` | Embedding model | `sentence-transformers/all-MiniLM-L6-v2` |
| `EMBEDDING_MODEL_DEVICE` | Device for embeddings | `cpu` |
| `DOCUMENTS_DIR` | Documents directory | `documents` |
| `CHROMA_DB_PATH` | ChromaDB storage path | `chroma_financial_db` |

### Configuration File

Configuration is managed in `src/configuration.py` using Pydantic Settings, which automatically loads from `.env` file.

---

## 🚀 Running the Application

### Start the FastAPI Server

#### Windows

```powershell
# Make sure virtual environment is activated
venv\Scripts\activate

# Run the application
python main.py
```

#### macOS / Linux

```bash
# Make sure virtual environment is activated
source venv/bin/activate

# Run the application
python main.py
```

**Alternative using uvicorn directly**:

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 9090
```

### Verify Server is Running

1. **Health Check**:
   ```bash
   curl http://localhost:9090/health
   ```
   Expected response:
   ```json
   {"status": "healthy", "service": "TCS Financial Forecasting Agent"}
   ```

2. **API Documentation**:
   - Open browser: http://localhost:9090/docs
   - Swagger UI will show all available endpoints
   - ReDoc: http://localhost:9090/redoc

### Server Defaults

- **Host**: `127.0.0.1` (localhost)
- **Port**: `9090`
- **Auto-reload**: Enabled (for development)

---

## 📡 API Documentation

### Base URL

```
http://localhost:9090
```

### Endpoints

#### 1. Generate Forecast

**POST** `/forecast`

Generate a financial forecast for TCS. Returns immediately with a `request_id`. Processing happens in the background.

**Request Body**:
```json
{
    "task": "Analyze the financial reports and transcripts for the last three quarters and provide a qualitative forecast for the upcoming quarter. Your forecast must identify key financial trends (e.g., revenue growth, margin pressure), summarize management's stated outlook, and highlight any significant risks or opportunities mentioned."
}
```

**Response** (202 Accepted):
```json
{
    "request_id": 1,
    "status": "processing",
    "forecast": null,
    "error_message": null,
    "processing_time_seconds": null,
    "timestamp": "2024-01-15T10:30:00",
    "message": "Forecast request 1 is being processed. Check status at /requests/1/status or connect to WebSocket at /ws/1 for real-time updates."
}
```

**Example cURL**:
```bash
curl -X POST "http://localhost:9090/forecast" \
  -H "Content-Type: application/json" \
  -d '{
    "task": "Analyze the financial reports and transcripts for the last three quarters and provide a qualitative forecast for the upcoming quarter."
  }'
```

#### 2. Get Request Status

**GET** `/requests/{request_id}/status`

Lightweight endpoint for polling request status. Returns quickly without full response data.

**Response**:
```json
{
    "request_id": 1,
    "status": "completed",  // or "processing", "error"
    "is_complete": true,
    "has_result": true,
    "error_message": null,
    "timestamp": "2024-01-15T10:30:00",
    "processing_time_seconds": 45
}
```

**Example cURL**:
```bash
curl "http://localhost:9090/requests/1/status"
```

#### 3. Get Request with Full Response

**GET** `/requests/{request_id}`

Get the complete request including the full forecast JSON.

**Response**:
```json
{
    "id": 1,
    "request_text": "Analyze the financial reports...",
    "timestamp": "2024-01-15T10:30:00",
    "status": "completed",
    "response_json": {
        "financial_trends": {
            "revenue_growth": "Revenue grew 8.5% YoY in Q3...",
            "margin_pressure": "Operating margin declined 50 bps...",
            "key_metrics": {
                "revenue": 55000.0,
                "net_profit": 12000.0,
                "operating_margin": 24.5
            },
            "other_trends": "..."
        },
        "management_outlook": "Management expects continued growth...",
        "risks": [
            "Geopolitical uncertainties",
            "Currency volatility"
        ],
        "opportunities": [
            "Digital transformation demand",
            "Cloud migration"
        ],
        "forecast_summary": "Overall positive outlook with moderate growth expected..."
    },
    "error_message": null,
    "processing_time_seconds": 45
}
```

**Example Response**:
```json
{
    "id": 10,
    "request_text": "Analyze the financial reports and transcripts for the last three quarters and provide a qualitative forecast for the upcoming quarter. Your forecast must identify key financial trends (e.g., revenue growth, margin pressure), summarize management's stated outlook, and highlight any significant risks or opportunities mentioned.",
    "timestamp": "2025-11-08T16:34:16",
    "status": "success",
    "response_json": {
        "forecast_summary": "Given the solid order‑book, ongoing AI‑driven wins, and management’s confidence in margin improvement, we anticipate modest revenue growth in Q3 FY2025, likely in line with FY2024 growth rates, while operating margin may edge higher toward the 25‑26 % range as cost‑optimization measures take effect. However, macro‑driven discretionary‑spend headwinds remain a downside risk that could temper top‑line performance. Overall, the outlook for the next quarter is cautiously positive, with upside potential from AI services and margin expansion, balanced against external economic uncertainties. [\"Financial Year 2024.pdf, p.57\", \"Financial Year 2024.pdf, p.76\", \"Earnings Call Transcript, Apr 2024.pdf, p.13\", \"Earnings Call Transcript, Aug 2024.pdf, p.4\", \"Earnings Call Transcript, Oct 2024.pdf, p.5\"]",
        "management_outlook": "Across the three most recent earnings calls, management expressed cautious optimism. In the Q4 FY2024 call (April 2024) they emphasized a robust short‑duration order‑book but did not issue explicit guidance. In the Q1 FY2025 call (July 2024) they highlighted wins for AI platforms (ignio™ and TCS BaNCS™), noted margin‑leverage actions, and reaffirmed confidence in deal flow despite macro uncertainty. By the Q2 FY2025 call (October 2024) they reiterated that discretionary spend remains under scrutiny but projected that macro headwinds would ease, positioning TCS to help clients adapt and targeting a 26‑28 % operating‑margin beacon. The consistent themes of order‑book strength, AI focus, and margin improvement underpin a forward‑looking stance. [\"Earnings Call Transcript, Apr 2024.pdf, p.13\", \"Earnings Call Transcript, Aug 2024.pdf, p.4\", \"Earnings Call Transcript, Oct 2024.pdf, p.5\"]",
        "risks": [
            "Continued slowdown in discretionary client spending could lead to project cancellations and pressure on top‑line growth. [\"Earnings Call Transcript, Apr 2024.pdf, p.13\"]",
            "Macro‑economic uncertainty may affect client budgets and delay decision‑making. [\"Earnings Call Transcript, Oct 2024.pdf, p.5\"]",
            "Margin expansion targets depend on successful cost‑optimization and scaling of higher‑margin AI services; execution risk remains. [\"Earnings Call Transcript, Aug 2024.pdf, p.4\"]"
        ],
        "opportunities": [
            "Scaling AI/GenAI platforms such as ignio™ and TCS BaNCS™ to capture higher‑margin digital transformation contracts. [\"Earnings Call Transcript, Aug 2024.pdf, p.4\"]",
            "Leveraging a strong order‑book and pipeline to convert short‑duration deals into revenue in the upcoming quarter. [\"Earnings Call Transcript, Apr 2024.pdf, p.13\"]",
            "Targeting clients seeking perpetual adaptability and cloud‑native solutions, aligning with TCS’s strategic focus on AI‑driven services. [\"Earnings Call Transcript, Oct 2024.pdf, p.5\"]"
        ],
        "financial_trends": {
            "key_metrics": {
                "FY2024_net_profit": "₹46,099 crore",
                "FY2024_total_revenue": "₹2,40,893 crore",
                "FY2024_operating_margin": "24.6 %"
            },
            "other_trends": "Management repeatedly highlighted strong order‑book strength and an increasing contribution from AI‑driven platforms, suggesting a shift toward higher‑margin digital services. [\"Earnings Call Transcript, Apr 2024.pdf, p.13\", \"Earnings Call Transcript, Aug 2024.pdf, p.4\", \"Earnings Call Transcript, Oct 2024.pdf, p.5\"]",
            "revenue_growth": "TCS reported total revenue of ₹2,40,893 crore for FY2024. The FY2024 report does not provide quarter‑by‑quarter breakdowns, limiting precise revenue‑growth analysis for the last three quarters. [\"Financial Year 2024.pdf, p.57\"]",
            "margin_pressure": "Operating margin was 24.6 % for FY2024, which is below the 26‑28 % operating‑margin target range cited by management for future periods, indicating ongoing margin pressure and the need for cost‑optimization. [\"Financial Year 2024.pdf, p.76\", \"Earnings Call Transcript, Oct 2024.pdf, p.5\"]"
        }
    },
    "error_message": null,
    "processing_time_seconds": 842
}
```



**Example cURL**:
```bash
curl "http://localhost:9090/requests/1"
```

#### 4. Get Recent Requests

**GET** `/requests?limit=10`

Get a list of recent forecast requests.

**Query Parameters**:
- `limit` (optional): Number of requests to return (default: 10)

**Response**:
```json
[
    {
        "id": 1,
        "request_text": "Analyze the financial reports...",
        "timestamp": "2024-01-15T10:30:00",
        "status": "completed",
        "processing_time_seconds": 45
    },
    {
        "id": 2,
        "request_text": "What was the revenue trend...",
        "timestamp": "2024-01-15T11:00:00",
        "status": "processing",
        "processing_time_seconds": null
    }
]
```

**Example cURL**:
```bash
curl "http://localhost:9090/requests?limit=5"
```

#### 5. Health Check

**GET** `/health`

Check if the service is running.

**Response**:
```json
{
    "status": "healthy",
    "service": "TCS Financial Forecasting Agent"
}
```

### Response Status Codes

- `200 OK`: Successful request
- `202 Accepted`: Forecast request accepted (processing in background)
- `404 Not Found`: Request ID not found
- `503 Service Unavailable`: Database not available

### Forecast JSON Structure

The final forecast follows this structure:

```json
{
    "financial_trends": {
        "revenue_growth": "Description with citations [\"FY2024 Annual Report, p.10\"]",
        "margin_pressure": "Description with citations [\"Q2 2024 Quarterly Report, p.20\"]",
        "key_metrics": {
            "revenue": 55000.0,
            "net_profit": 12000.0,
            "operating_margin": 24.5
        },
        "other_trends": "Description with citations"
    },
    "management_outlook": "Summary with citations [\"Earnings Call Transcript, Q3 2024, p.10\"]",
    "risks": [
        "Risk 1 with citations [\"Earnings Call Transcript, Q3 2024, p.15\"]",
        "Risk 2 with citations"
    ],
    "opportunities": [
        "Opportunity 1 with citations [\"Earnings Call PPT's, Q3 2024, p.6\"]",
        "Opportunity 2 with citations"
    ],
    "forecast_summary": "Overall forecast with integrated citations"
}
```

**Citation Format**: `["<Document Type> <filename>, p.<page_number>"]`

---

## 🔌 WebSocket Real-Time Updates

### WebSocket Endpoint

**WebSocket** `/ws/{request_id}`

Connect to receive real-time status updates for a specific request.

### Connection

**JavaScript Example**:
```javascript
const ws = new WebSocket('ws://localhost:9090/ws/1');

ws.onmessage = (event) => {
    const message = JSON.parse(event.data);
    console.log('Status update:', message);
    
    if (message.is_complete) {
        if (message.status === 'completed') {
            console.log('Forecast completed!');
            // Fetch full result from /requests/1
        } else if (message.status === 'error') {
            console.error('Error:', message.error);
        }
    }
};

ws.onerror = (error) => {
    console.error('WebSocket error:', error);
};

ws.onclose = () => {
    console.log('WebSocket closed');
};
```

**Python Example**:
```python
import asyncio
import websockets
import json

async def listen_for_updates(request_id):
    uri = f"ws://localhost:9090/ws/{request_id}"
    async with websockets.connect(uri) as websocket:
        while True:
            message = await websocket.recv()
            data = json.loads(message)
            print(f"Status: {data['status']}, Complete: {data['is_complete']}")
            
            if data['is_complete']:
                break

# Usage
asyncio.run(listen_for_updates(1))
```

### WebSocket Message Format

**Initial Status** (sent immediately on connection):
```json
{
    "request_id": 1,
    "status": "processing",
    "is_complete": false,
    "has_result": false,
    "timestamp": "2024-01-15T10:30:00",
    "message": "Current status: processing"
}
```

**Status Update** (sent when status changes):
```json
{
    "request_id": 1,
    "status": "completed",
    "is_complete": true,
    "has_result": true,
    "timestamp": "2024-01-15T10:35:00",
    "message": "Request 1 status changed to completed"
}
```

**Error Status**:
```json
{
    "request_id": 1,
    "status": "error",
    "is_complete": true,
    "has_result": false,
    "timestamp": "2024-01-15T10:35:00",
    "message": "Request 1 status changed to error"
}
```

---

## 📚 Document Ingestion

### Ingestion Process

The ingestion script (`ingestion.py`) processes documents in the following order:

1. **Annual Reports** (`documents/annual_reports/`)
2. **Quarterly Reports** (`documents/quarterly_reports/`)
3. **Conference Meeting PPTs** (`documents/conference_meet_ppt/`)
4. **Conference Meeting Transcripts** (`documents/conference_meet_transcript/`)

### Ingestion Details

For each document:

1. **Filename Parsing**: Extracts metadata (year, quarter, month) from filename
2. **PDF Processing**: Uses `pymupdf4llm` to extract text and tables
3. **Page-Level Chunking**: Each page becomes a separate document chunk
4. **Embedding Generation**: Generates 384-dimensional vectors using Sentence Transformers
5. **Metadata Storage**: Stores filename, page number, year, quarter, report type, etc.
6. **Vector Storage**: Stores in ChromaDB with embeddings and metadata

### Re-running Ingestion

You can safely re-run ingestion:

- **Incremental**: Only new documents will be processed (based on filename)
- **Updates**: If a document is updated, it will be re-ingested (may create duplicates)

Note: Due to time constraints, I'm not able implementing updation and new docs ingestion in existing collections.

**To clear and re-ingest**:
```bash
# Delete ChromaDB directory
rm -rf chroma_financial_db  # macOS/Linux
# or
rmdir /s chroma_financial_db  # Windows

# Re-run ingestion
python ingestion.py
```

---


## 🏗️ Architecture & Design

### High-Level Architecture

```
┌─────────────────┐
│   FastAPI App   │
│   (main.py)     │
└────────┬────────┘
         │
         ├───► ForecastAgent (agent.py)
         │         │
         │         ├───► FinancialDataExtractorTool
         │         │         └───► Financial Tool Workflow (LangGraph)
         │         │                   ├───► Query Generation
         │         │                   ├───► Retrieval Agents (Parallel)
         │         │                   ├───► Reflection & Gap Analysis
         │         │                   └───► Answer Finalization
         │         │
         │         └───► QualitativeAnalysisTool
         │                   └───► Qualitative Analysis Workflow
         │                             ├───► Filter Extraction
         │                             ├───► Follow-up Generation
         │                             ├───► Multi-Collection Retrieval
         │                             └───► Synthesis
         │
         ├───► MySQL Database (Logging)
         │         
         ├───► Langfuse (Optional: Monitoring and Observability)
         │
         ├───► ChromaDB (Vector Store Collections)
         │         ├───► annual_reports
         │         ├───► quarterly_reports
         │         ├───► conference_meet_ppt
         │         └───► conference_meet_transcript
         └───► Documments          
                   ├───► annual_reports
                   ├───► quarterly_reports
                   ├───► conference_meet_ppt
                   └───► conference_meet_transcript
```

### Design Choices

1. **LangGraph Workflows**: Used for complex multi-step reasoning with state management and conditional routing
2. **Tool-Based Architecture**: Specialized tools for financial extraction and qualitative analysis
3. **Parallel Processing**: Multiple retrieval agents run in parallel for efficiency
4. **Iterative Refinement**: Reflection nodes identify knowledge gaps and trigger follow-up research
5. **Background Processing**: Forecast generation runs asynchronously to avoid blocking API requests
6. **WebSocket Notifications**: Real-time status updates without polling
7. **Monitoring and Observability**: Tracking and observability of all requests and responses to Langfuse for tracing and analysis

---

## 🛠️ Technical Stack

### Core Technologies

- **Programming Language**: Python 3.11
- **Backend Framework**: FastAPI
- **LLM Framework**: LangChain + LangGraph 
- **AI Provider**: NVIDIA API (configurable - supports OpenAI-compatible APIs)
- **Database**: MySQL 8.0+ (via PyMySQL)
- **Vector Database**: ChromaDB 1.0.20 (Persistent)
- **Embeddings**: Sentence Transformers (all-MiniLM-L6-v2)
- **PDF Processing**: Pymupdf4llm 
- **Monitoring and Observability**: Langfuse (Optional)

### Key Libraries

- **LangChain**: Agent orchestration, tool creation, prompt management
- **LangGraph**: Workflow state management, conditional routing, parallel execution
- **ChromaDB**: Vector storage and semantic search
- **Langfuse**: Monitoring and Observability
- **HuggingFace Embeddings**: Document embedding generation
- **FastAPI**: REST API, WebSocket support, async processing
- **SQLAlchemy**: Database ORM and connection management
- **Pymupdf4llm**: Document text and table extraction

### AI Stack Details

1. **LLM Provider**: NVIDIA API (configurable)
   - Model: `openai/gpt-oss-120b` (default, configurable)
   - Reasoning Effort: `high` (for complex reasoning tasks)
   - Function calling enabled for structured responses
   - Open Source, Available on various providers like NVIDIA, OpenAI, Together AI etc.
   - Self Hosted, Private and Secure

2. **Embedding Model**: Sentence Transformers
   - Model: `sentence-transformers/all-MiniLM-L6-v2`
   - Dimensions: 384
   - Device: CPU (configurable to GPU)
   - Cached locally in `./models/`
   - Small model, Fast inference, Low resource usage
   - For better results, you can use better embeddings models like bge-m3 etc

3. **Vector Database**: ChromaDB
   - Persistent storage in `./chroma_financial_db/`
   - Four collections:
     - `annual_reports`: Yearly financial reports
     - `quarterly_reports`: Quarterly financial reports
     - `conference_meet_ppt`: Earnings call presentations
     - `conference_meet_transcript`: Earnings call transcripts
   - Cosine similarity search
   - Metadata filtering (year, quarter, month)

4. **Document Processing**:
   - **PDF Parsing**: `pymupdf4llm` for text and table extraction
   - **Chunking**: Page-level chunks with metadata
   - **Table Detection**: Automatic detection of tabular data

---


## 🔬 Tool Workflows

### Financial Data Extractor Tool Workflow

The `FinancialDataExtractorTool` uses a sophisticated LangGraph workflow for deep research:

#### Financial Data Extractor Tool Workflow Graph Structure

```
START
  │
  ▼
[generate_query] ──► Generate 6 initial search queries from topic
  │
  ▼
[continue_to_retrieval_agent] ──► Distribute queries to parallel retrieval agents
  │
  ├───► [retrieval_agent_1] ──► Query annual_reports + quarterly_reports
  ├───► [retrieval_agent_2] ──► Query annual_reports + quarterly_reports
  ├───► [retrieval_agent_3] ──► Query annual_reports + quarterly_reports
  └───► ... (up to 6 parallel agents)
  │
  ▼
[reflection] ──► Analyze research results, identify knowledge gaps
  │
  ├───► [evaluate_research] ──► Decision point
  │     │
  │     ├───► If sufficient OR max loops reached ──► [finalize_answer]
  │     │
  │     └───► If gaps found ──► Generate follow-up queries ──► [retrieval_agent] (loop)
  │
  ▼
[finalize_answer] ──► Synthesize all research into final answer
  │
  ▼
 END
```

#### Workflow Steps

1. **Query Generation** (`generate_query`):
   - Takes a topic title (e.g., "total revenue for last three quarters")
   - Uses LLM to generate 6 distinct, detailed search queries
   - Each query approaches the topic from a different angle
   - Returns a list of optimized queries

2. **Parallel Retrieval** (`retrieval_agent`):
   - Each query spawns a separate retrieval agent
   - Agents run in parallel for efficiency
   - Each agent:
     - Queries both `annual_reports` and `quarterly_reports` collections
     - Uses semantic search with metadata filtering (year, quarter)
     - Makes multiple tool calls with varied query formulations
     - Extracts relevant information with source citations
     - Returns structured JSON: `{"answer": "...", "grounding": [...]}`

3. **Reflection & Gap Analysis** (`reflection`):
   - Analyzes all research results from parallel agents
   - Uses LLM to identify knowledge gaps
   - Determines if sufficient information has been gathered
   - Generates follow-up queries if gaps exist
   - Tracks research loop count (max 3 loops by default)

4. **Iterative Refinement** (`evaluate_research`):
   - Routes to follow-up retrieval if gaps found
   - Continues until:
     - Sufficient information gathered, OR
     - Maximum research loops reached (default: 3)
   - Each iteration refines and deepens the analysis

5. **Answer Finalization** (`finalize_answer`):
   - Synthesizes all research results into a comprehensive answer
   - Combines information from all retrieval agents
   - Includes proper citations with source documents and page numbers
   - Returns final formatted response

### Qualitative Analysis Tool Workflow

The `QualitativeAnalysisTool` performs semantic analysis across earnings call transcripts:

#### Qualitative Analysis Tool Workflow Graph Structure

```
START
  │
  ▼
[generate_followups] ──► Generate 6 distinct follow-up questions
  │
  ▼
[retrieve_chunks] ──► Retrieve chunks from conference_meet_ppt and conference_meet_transcript collections
  │
  ▼
[deduplicate_and_cap] ──► Deduplicate and cap chunks to a reasonable synthesis size
  │
  ▼
[synthesize] ──► Synthesize all retrieved evidence into a comprehensive answer with citations
  │
  ▼
 END
```

#### Workflow Steps

1. **Filter Extraction**:
   - Analyzes user query to extract time-based filters (year, quarter)
   - Uses LLM to determine which collections to query
   - Returns metadata filters for ChromaDB queries

2. **Follow-up Generation**:
   - Generates 6 distinct follow-up questions
   - Each question explores different aspects like management sentiment, forward-looking statements, recurring themes, risks and opportunities, competitive positioning, cost and margin trends etc.

3. **Multi-Collection Retrieval**:
   - For each follow-up question:
     - Queries `conference_meet_ppt` collection
     - Queries `conference_meet_transcript` collection
     - Retrieves top 10 chunks per collection per question
     - Applies metadata filters (year, quarter)

4. **Deduplication & Capping**:
   - Removes duplicate chunks (same filename, page, content)
   - Caps total chunks to 250 for synthesis efficiency

5. **Synthesis**:
   - Uses LLM to synthesize all retrieved evidence
   - Generates comprehensive answer with citations
   - Returns structured JSON: `{"answer": "...", "grounding": [...]}`


### Reasoning Approach

1. **Multi-Step Reasoning**: Agent breaks down complex queries into sub-queries
2. **Parallel Exploration**: Multiple retrieval agents explore different angles simultaneously
3. **Iterative Refinement**: Reflection identifies gaps and triggers follow-up research
4. **Evidence Grounding**: All claims must be traceable to source documents
5. **Synthesis**: Final step combines all findings into coherent analysis

---

## 🧩 Main Core Components: Agent & Tool Design

### Forecast Agent

The main `ForecastAgent` orchestrates the entire forecasting process:

**Location**: `agent.py`

**Responsibilities**:
- Receives user task/query
- Invokes specialized tools in sequence
- Synthesizes tool outputs into final forecast
- Returns structured JSON

**Tool Usage Strategy**:
1. First uses `FinancialDataExtractorTool` to extract quantitative metrics
2. Then uses `QualitativeAnalysisTool` to analyze management commentary
3. Synthesizes both into comprehensive forecast

**Middleware**:
- `ToolCallLimitMiddleware`: Limits tool calls to prevent infinite loops
  - FinancialDataExtractorTool: max 1 calls
  - QualitativeAnalysisTool: max 6 calls

### FinancialDataExtractorTool

**Location**: `tools/financial_tool.py`

**Purpose**: Extract financial insights i.e revenue, profit, margins, etc. from annual and quarterly reports

**Input Schema**:
```python
{
    "topic_title": str,  # e.g., "total revenue for last three quarters"
    "initial_search_query_count": int  # Default: 6
}
```

**Workflow**: Uses LangGraph deep research workflow (described above)

**Output**: JSON string with `{"response": "..."}` containing:
- Extracted financial insights (revenue, profit, margins, EPS)
- Source citations (report type, filename, page number)
- Time period context

**Key Features**:
- Parallel retrieval agents for efficiency
- Iterative refinement with gap analysis
- Metadata filtering (year, quarter)
- LLM-based relevance filtering

### QualitativeAnalysisTool

**Location**: `tools/qualitative_analysis_tool.py`

**Purpose**: Analyze earnings call transcripts for themes, sentiment, and forward-looking statements

**Input Schema**:
```python
{
    "search_query": str  # e.g., "management sentiment in 2024 Q3 earnings call"
}
```

**Workflow**: Multi-step semantic search and synthesis

**Output**: JSON string with:
```json
{
    "answer": "comprehensive analysis paragraph",
    "grounding": [
        "Earnings Call Transcript, Q3 2024, p.10",
        "Earnings Call PPT's, Q3 2024, p.6"
    ]
}
```

**Key Features**:
- Generates 6 follow-up questions automatically
- Queries both PPT and transcript collections
- Deduplication and capping for efficiency
- Time-based metadata filtering

### Master Prompt

The agent uses a comprehensive system prompt (`forcast_agent_user_instructions`) in `src/prompts.py` that:

1. **Defines Role**: Expert financial analyst specializing in TCS
2. **Specifies Workflow**:
   - Extract financial insights
   - Analyze qualitative insights
   - Synthesize findings
   - Cite evidence accurately
3. **Output Format**: Structured JSON with specific fields like financial_trends, risks, opportunities, forecast_summary etc.
4. **Guardrails**: Only respond to TCS-related queries
5. **Citation Format**: `["<Report Type> <filename>, p.<page_number>"]`

Refere to prompts.py for more details about other prompts used in the workflow.

---



## 🛡️ Guardrails & Evaluation

### Prompting Strategy

1. **System Prompts**: Clear role definition and task specification
2. **Structured Output**: Explicit JSON schema requirements
3. **Citation Requirements**: All claims must include source citations
4. **Temperature Control**: Low temperature (0.3) for consistent outputs
5. **Tool Usage Limits**: Middleware prevents infinite tool call loops

### Error Handling

1. **Tool Failures**: Try-catch blocks around all tool operations
2. **LLM Failures**: Retry logic (max 2 retries) with API key rotation
3. **Document Parsing**: Graceful handling of unparseable PDFs
4. **Vector Search**: Fallback to content-based filtering if embedding search fails

### Grounding Checks

1. **Source Citations**: All claims must reference source documents
2. **Metadata Validation**: Extracted metadata validated against expected formats
3. **Relevance Filtering**: LLM-based filtering of retrieved chunks
4. **Evidence Requirements**: Agent instructed to return "Insufficient grounded evidence" if no relevant data found

### Evaluation Metrics

1. **Processing Time**: Tracked for each request
2. **Success Rate**: Status tracking (processing, completed, error)
3. **Source Coverage**: Number of unique documents cited
4. **Response Quality**: Structured JSON validation

### Retries & Resilience

- **API Key Rotation**: Automatic rotation through multiple API keys

---

## ⚠️ Limitations & Tradeoffs

### Document Availability

**Issue**: Documents must be manually placed in the `documents/` directory.

**Mitigation**: 
- Clear documentation of required directory structure
- Filename format requirements documented
- Ingestion script provides clear error messages for missing/invalid files

### PDF Parsing Accuracy

**Issue**: Financial reports vary in format; some metrics may be missed.

**Mitigation**:
- Uses `pymupdf4llm` for robust text and table extraction
- Page-level chunking preserves context
- Multiple query variations increase retrieval coverage
- LLM-based relevance filtering improves precision

**Tradeoff**: May require manual verification for critical metrics.

### Embedding Model

**Issue**: Small embedding, Use better embedding model for more relevant data extraction (e.g., OpenAI embeddings).

**Mitigation**:
- Fast inference and low resource usage
- Acceptable quality for this use case
- Can be upgraded to larger models if needed (configurable)

**Tradeoff**: Slightly lower semantic search quality vs. faster, cheaper inference.

### LLM Costs

**Issue**: High reasoning effort and multiple tool calls can be expensive.

**Mitigation**:
- API key rotation for rate limit management
- Tool call limits prevent excessive usage
- Structured outputs reduce token usage
- Can switch to smaller/faster models if needed (configurable)

**Tradeoff**: Quality vs. cost - high reasoning effort provides better analysis but higher costs.

### Processing Time

**Issue**: Deep research workflows can take loger time per request.

**Mitigation**:
- Background processing to prevent API timeouts
- WebSocket notifications to provide real-time updates

**Tradeoff**: Comprehensive analysis vs. speed - this is a POC prioritizing thoroughness.

---

## 📁 Project Structure

```
s7works/
├── main.py                          # FastAPI application entry point
├── agent.py                         # ForecastAgent orchestrator
├── database.py                      # SQLAlchemy models and DB setup
├── ingestion.py                     # Document ingestion script
├── requirements.txt                 # Python dependencies
├── setup_db.sql                     # MySQL database setup script
├── mysql_setup.txt                  # MySQL setup instructions
├── .env                             # Environment variables (create this)
├── .env.example                     # Environment variables template
│
├── src/
│   ├── configuration.py             # Settings and configuration
│   ├── prompts.py                   # All system prompts
│   ├── state.py                     # Financial extraction workflow LangGraph state schemas
│   ├── financial_tool_workflow.py   # Financial extraction workflow
│   ├── qualitative_analysis_tool_workflow.py  # Qualitative analysis workflow
│   ├── retriever_tools.py           # ChromaDB query tools for financial extraction
│   └── logging_helper_function.py   # Workflow logging utilities
│
├── tools/
│   ├── __init__.py
│   ├── financial_tool.py            # FinancialDataExtractorTool
│   └── qualitative_analysis_tool.py # QualitativeAnalysisTool
│
├── documents/                       # Document storage
│   ├── annual_reports/
│   ├── quarterly_reports/
│   ├── conference_meet_ppt/
│   └── conference_meet_transcript/
│
├── chroma_financial_db/             # ChromaDB storage (auto-created)
│   └── ...                          # Vector database files
│
└── models/                          # Cached embedding models (auto-created)
    └── models--sentence-transformers--all-MiniLM-L6-v2/
```

### Key Files Explained

- **`main.py`**: FastAPI app with endpoints, WebSocket, background processing
- **`agent.py`**: Main agent that orchestrates tools and generates forecasts
- **`database.py`**: Database models, connection management, cross-platform MySQL support
- **`ingestion.py`**: Script to process PDFs and populate ChromaDB
- **`src/financial_tool_workflow.py`**: LangGraph workflow for financial extraction
- **`src/qualitative_analysis_tool_workflow.py`**: Workflow for qualitative analysis
- **`src/retriever_tools.py`**: ChromaDB query tools with relevance filtering
- **`src/prompts.py`**: All system prompts for agents and workflows
- **`tools/financial_tool.py`**: FinancialDataExtractorTool wrapper
- **`tools/qualitative_analysis_tool.py`**: QualitativeAnalysisTool wrapper

---

## 📝 Notes

### Time Constraints

This is a **POC (Proof of Concept)** implementation. The approach prioritizes:

- **Thoroughness over speed**: Deep research workflows ensure comprehensive analysis
- **Quality over optimization**: Multiple retrieval passes and reflection loops
- **Flexibility over performance**: Configurable parameters for different use cases
- **Memory Concepts**: Short term and Long term memory for handling complex queries and responses via agents in various scenarios.

For production deployment, consider:
- Optimizing workflow loops
- Using faster embedding models
- Implementing request queuing
- LSTM (Long Short Term Memory)

### Future Enhancements
- **Market Data Integration**: Optional tool for live stock price data
- **Batch Processing**: Process multiple companies simultaneously
- **Caching Layer**: Cache frequently accessed chunks and queries
- **Analytics**: Viewing forecasts and trends

## 👥 Contributors

- @**Gollapalli Naga Satya Sai Pavan**
- **Portfolio**: https://gnsspavan.pages.dev/
- **LinkedIn**: https://www.linkedin.com/in/saipavan044/

---