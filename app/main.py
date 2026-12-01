from fastapi import FastAPI
from fastapi.responses import HTMLResponse

app = FastAPI(
    title="DisasterAI",
    description="AI-powered disaster assessment and emergency response",
    version="1.0.0",
)

@app.get("/health")
def health():
    return {"status": "healthy", "application": "DisasterAI"}

@app.get("/", response_class=HTMLResponse)
def dashboard():
    return """
    <!DOCTYPE html>
    <html>
    <head>
      <title>DisasterAI | Emergency Response</title>
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <style>
        body { margin:0; font-family:Arial,sans-serif; background:#101827; color:#f1f5f9; }
        header { padding:24px 7%; background:#172338; border-bottom:1px solid #334155; }
        h1 { margin:0; color:#38bdf8; }
        main { max-width:950px; margin:40px auto; padding:20px; }
        .panel { background:#1e293b; padding:24px; border-radius:12px; margin:18px 0; }
        .status { color:#4ade80; font-weight:bold; }
        .tag { display:inline-block; background:#164e63; padding:8px 12px; border-radius:6px; margin:5px; }
        p { line-height:1.6; color:#cbd5e1; }
      </style>
    </head>
    <body>
      <header>
        <h1>DisasterAI</h1>
        <p>Agentic AI-Powered Disaster Assessment & Emergency Response</p>
      </header>
      <main>
        <section class="panel">
          <h2>Disaster Monitoring Dashboard</h2>
          <p class="status">● API is online</p>
          <p>Platform for analysing disaster imagery, assessing damage,
          mapping affected areas and supporting emergency response teams.</p>
        </section>
        <section class="panel">
          <h2>Core Modules</h2>
          <span class="tag">Image Analysis</span>
          <span class="tag">Object Detection</span>
          <span class="tag">Damage Assessment</span>
          <span class="tag">Geospatial Analysis</span>
          <span class="tag">Response Planning</span>
        </section>
        <section class="panel">
          <h2>System Status</h2>
          <p>Backend: Operational</p>
          <p>Security validation: Tests passed</p>
          <p>AI inference: Not yet connected</p>
          <p>Geospatial analysis: Not yet connected</p>
        </section>
        <section class="panel">
          <h2>API Documentation</h2>
          <p>Explore the backend endpoints at <a href="/docs" style="color:#38bdf8">/docs</a>.</p>
          <p>Health check: <a href="/health" style="color:#38bdf8">/health</a></p>
        </section>
      </main>
    </body>
    </html>
    """
