# DisasterAI — Multi-Agent Geospatial Disaster Assessment & Response Platform

DisasterAI is a complete, production-ready FastAPI + multi-agent computer vision and geospatial intelligence system for rapid post-disaster damage assessment, flood segmentation, pixel-to-WGS84 georeferencing, critical infrastructure vulnerability scoring, and emergency response prioritization.

## Architecture

```text
disasterai/
├── app/
│   ├── main.py                  # FastAPI app factory, lifespan, /health & page routes
│   ├── api/routes.py            # Upload, assessment, map layers, and export endpoints
│   ├── core/                    # Config, custom exceptions, security & path confinement
│   ├── ai/                      # YOLO object detection, flood segmentation, pre/post change detection
│   ├── geospatial/              # Pixel-to-WGS84 georeferencing & spatial infrastructure analysis
│   ├── agents/                  # Agents 1–5 & central orchestrator
│   ├── response/                # Risk scoring (CRITICAL/HIGH/MEDIUM/LOW) & CSV/GeoJSON exporters
│   ├── templates/index.html     # Accessible 9-section disaster command dashboard
│   └── static/                  # High-contrast CSS & interactive Leaflet/Canvas JS client
├── tests/                       # Comprehensive unit & integration test suite
├── .env.example
├── .gitignore
├── Dockerfile
└── requirements.txt
```

## Quick Start

1. **Create a virtual environment & install dependencies:**
   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Configure environment:**
   ```bash
   cp .env.example .env
   ```

3. **Run the server:**
   ```bash
   uvicorn app.main:app --reload --port 8080
   ```
   Open `http://localhost:8080` to access the DisasterAI Command Dashboard.

4. **Run tests:**
   ```bash
   pytest -v
   ```
