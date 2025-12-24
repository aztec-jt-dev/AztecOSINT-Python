
import os
import logging
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
from contextlib import asynccontextmanager

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("nexus_server")

# Global state
SERVER_PORT = 8000
SERVER_HOST = "127.0.0.1"

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("NexusOSINT API Server starting...")
    yield
    logger.info("NexusOSINT API Server shutting down...")

app = FastAPI(
    title="NexusOSINT API",
    description="Backend API for NexusOSINT Web View",
    version="1.0.0",
    lifespan=lifespan
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routes
@app.get("/health", response_class=JSONResponse)
async def health_check():
    """Health check endpoint."""
    return {"status": "online", "service": "NexusOSINT"}

@app.get("/", response_class=HTMLResponse)
async def root():
    """Root web view."""
    return """
    <!DOCTYPE html>
    <html>
        <head>
            <title>NexusOSINT Web View</title>
            <style>
                body { background-color: #0f172a; color: #e2e8f0; font-family: sans-serif; display: flex; justify-content: center; align-items: center; height: 100vh; margin: 0; }
                .container { text-align: center; border: 1px solid #334155; padding: 40px; border-radius: 12px; background-color: #1e293b; box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1); }
                h1 { color: #3b82f6; margin-bottom: 10px; }
                .status { color: #22c55e; font-weight: bold; }
                .logo { font-size: 48px; margin-bottom: 20px; }
                a { color: #38bdf8; text-decoration: none; margin: 0 10px; }
                a:hover { text-decoration: underline; }
            </style>
        </head>
        <body>
            <div class="container">
                <div class="logo">🔮</div>
                <h1>NexusOSINT</h1>
                <p>Web Interface is <span class="status">ONLINE</span></p>
                <p>API running on port 8000</p>
                <div style="margin-top: 20px;">
                    <a href="/graph">Graph View</a>
                    <a href="/docs">API Docs</a>
                </div>
            </div>
        </body>
    </html>
    """

@app.get("/graph", response_class=HTMLResponse)
async def graph_view():
    """Serve the 3D Graph visualization."""
    # In a real app, use Jinja2Templates or read from file. 
    # Hardcoding path relative to this file or using absolute.
    try:
        # Assuming run from project root
        path = "nexus_osint/routes/html/graph.html"
        if not os.path.exists(path):
            # Fallback relative to this file
            path = os.path.join(os.path.dirname(__file__), "routes/html/graph.html")
            
        if os.path.exists(path):
            with open(path, "r") as f:
                return f.read()
        else:
            return "Graph template not found."
    except Exception as e:
        return f"Error loading graph: {str(e)}"

def start_server(host: str = SERVER_HOST, port: int = SERVER_PORT):
    """Start the uvicorn server programmatically."""
    try:
        config = uvicorn.Config(app, host=host, port=port, log_level="info")
        server = uvicorn.Server(config)
        server.run()
    except Exception as e:
        logger.error(f"Failed to start server: {e}")

if __name__ == "__main__":
    start_server()
