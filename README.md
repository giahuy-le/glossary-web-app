# Glossary Runner Web

A web-based tool to generate a finalized glossary file from a CSV input using a multi-phase processing pipeline with AI refinement.

This project consists of:

* **Frontend**: React (Vite)
* **Backend**: FastAPI (Python)
* **Processing Engine**: `glossary.py`

---

# 🚀 Features

* Upload CSV file
* Automatically detect and count input strings
* Run glossary generation pipeline
* Real-time progress tracking (percentage-based)
* Estimated finish time
* Final result summary:

  * Start time
  * Finish time
  * Total runtime
  * Output term count
* Download final glossary file
* Per-run logging for debugging

---

# 🏗️ Project Structure

```
project-root/
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── schemas.py
│   │   ├── routes/
│   │   │   └── runs.py
│   │   ├── services/
│   │   │   ├── file_service.py
│   │   │   ├── run_service.py
│   │   │   └── glossary_runner.py
│   │   └── utils/
│   │       └── time_utils.py
│   │
│   ├── runs/
│   │   ├── uploads/
│   │   ├── outputs/
│   │   ├── status/
│   │   └── logs/
│   │
│   ├── glossary.py
│   ├── .env
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── api/
│   │   ├── utils/
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   └── styles.css
│   │
│   ├── index.html
│   └── package.json
│
└── README.md
```

---

# ⚙️ Prerequisites

Make sure the following are installed:

* Python 3.10+
* Node.js (LTS)
* npm

---

# 🧠 Backend Setup (FastAPI)

## 1. Navigate to backend

```bash
cd backend
```

## 2. Create virtual environment

```bash
python -m venv venv
```

Activate:

**Windows**

```bash
venv\Scripts\activate
```

**Mac/Linux**

```bash
source venv/bin/activate
```

## 3. Install dependencies

```bash
pip install -r requirements.txt
```

## 4. Configure environment variables

Create or edit:

```
backend/.env
```

Example:

```
BASE_URL=YOUR_API_BASE_URL
API_KEY=YOUR_API_KEY
MODEL=gpt-5.1
KEEP_NEED_RECHECK=0
OUTPUT_TAG_COLUMN=1
```

⚠️ `BASE_URL` and `API_KEY` are required.

## 5. Run backend server

```bash
uvicorn app.main:app --reload --port 8000
```

Backend runs at:

```
http://localhost:8000
```

---

# 💻 Frontend Setup (React + Vite)

## 1. Navigate to frontend

```bash
cd frontend
```

## 2. Install dependencies

```bash
npm install
```

## 3. (Optional) Configure API base URL

Create or edit:

```
frontend/.env
```

```
VITE_API_BASE_URL=http://localhost:8000
```

## 4. Run frontend

```bash
npm run dev
```

Open:

```
http://localhost:5173
```

---

# 🔄 How It Works

## 1. Upload CSV

User selects a CSV file.

* File is uploaded automatically
* Backend counts input rows
* Run ID is created

## 2. Confirm Run

Backend starts `glossary.py` as a background process.

A per-run status file is created:

```
backend/runs/status/<run_id>.json
```

## 3. Progress Tracking

Frontend polls:

```
GET /api/runs/{run_id}/status
```

Progress is updated in real time.

## 4. Completion

When finished:

* Final output saved to:

```
backend/runs/outputs/glossary_output_ddmmyyyyhhmmss.csv
```

* Log saved to:

```
backend/runs/logs/<run_id>.log
```

---

# 📄 Output File Naming

Final output format:

```
glossary_output_ddmmyyyyhhmmss.csv
```

Example:

```
glossary_output_10032026174530.csv
```

---

# 🐛 Debugging

If a run fails:

1. Check frontend error message
2. Open log file:

```
backend/runs/logs/<run_id>.log
```

3. Check status file:

```
backend/runs/status/<run_id>.json
```

Common issues:

* Missing `.env` variables
* API timeout
* Invalid CSV format
* AI API returning invalid JSON

---

# 📦 Production Deployment (Basic Notes)

For internal deployment:

* Run backend with:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

* Build frontend:

```bash
npm run build
```

* Serve static files using:

  * Nginx
  * Apache
  * Or FastAPI static mount

---

# 🛠️ Future Improvements

* Authentication
* Run history dashboard
* Database persistence
* Queue system (Celery / Redis)
* Better error visualization
* Deployment with Docker

---

# 📘 License

Internal project – not publicly licensed.

---

# 👥 Maintainers

Project maintained by the internal localization tooling team.

---

If you encounter issues, please create an internal issue or contact the maintainers.
