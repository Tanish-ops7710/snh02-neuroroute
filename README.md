# NeuroRoute — Phase 1 Foundation (SNH'26)

NeuroRoute is a modular AI inference routing platform. This repository contains the **Phase 1** foundation: a dark-themed React + TypeScript + Tailwind CSS dashboard connected to a Python + FastAPI backend.

## Project Structure

```text
SNH-AI-02/
├── .env.example
├── .gitignore
├── README.md
├── backend/
│   ├── .env.example
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   └── exceptions.py
│   │   └── api/
│   │       └── v1/
│   │           ├── health.py
│   │           └── router.py
│   └── tests/
│       └── test_health.py
└── frontend/
    ├── .env.example
    ├── index.html
    ├── package.json
    ├── vite.config.ts
    └── src/
        ├── App.tsx
        ├── index.css
        ├── main.tsx
        ├── components/
        ├── hooks/
        ├── pages/
        ├── services/
        └── types/
```

## Quick Start

### 1. Backend (FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Run backend tests:

```powershell
cd backend
.\.venv\Scripts\pytest.exe
```

### 2. Frontend (React + Vite)

```powershell
cd frontend
npm install
copy .env.example .env
npm run dev
```

Open `http://localhost:5173` in your browser. The top bar and Overview page will display live backend connectivity from `GET /api/v1/health`.
