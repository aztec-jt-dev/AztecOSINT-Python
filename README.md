# NexusOSINT

A comprehensive, scalable Open Source Intelligence (OSINT) dashboard for Linux (Fedora/KDE).

## Features

*   **Entity Database:** MongoDB-backed storage for People, Organizations, and Objects.
*   **Integrated Toolbox:** seamless execution of 20+ top-tier OSINT tools (Sherlock, Amass, Nuclei, etc.) via an embedded terminal.
*   **Workflow Automation:** "Hunter Macros" for one-click full-spectrum analysis.
*   **Visual Intelligence:**
    *   **Network Graph:** Interactive Node-Link diagrams for relationship mapping.
    *   **GEOINT Dashboard:** Map visualization for location data.
*   **Privacy First:** All data is stored locally.

## Architecture

*   **Frontend:** PySide6 (Qt) with embedded WebEngine and Terminal.
*   **Backend:** Python 3.10+ Controller with Thread-Safe Workers.
*   **Database:** MongoDB.
*   **Drivers:** `ToolExecutor` adapter pattern for CLI tool integration.

## Installation

1.  **Run Setup Script:**
    ```bash
    ./scripts/setup_fedora.sh
    ```
    This installs system dependencies, MongoDB, and all required Python/Go tools.

2.  **Launch:**
    ```bash
    python run.py
    ```

## Usage

1.  **Search:** Use the dashboard search bar to find entities in your database.
2.  **Toolbox:** Select a tool from the "Toolbox & Macros" tab. Output appears in the bottom console panel.
3.  **Graph:** Enter an Entity ID in the "Network Graph" tab to visualize connections.

## Configuration

*   **Database:** `DB_URI` in `.env` (default: `mongodb://localhost:27017`).
*   **Theme:** Toggle Dark/System theme via the `View` menu.

## License

MIT
