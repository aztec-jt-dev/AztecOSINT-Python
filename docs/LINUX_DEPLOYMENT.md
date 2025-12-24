# Linux Deployment Guide (Fedora/KDE)

## Prerequisites
- Fedora Linux (Workstation or KDE Plasma Spin recommended)
- `sudo` access

## Installation

1. **Clone the Repository**
   ```bash
   git clone <repository_url>
   cd AztecOSINT
   ```

2. **Run the Setup Script**
   This script installs `mongodb-server`, `kitty`, and necessary Python libraries.
   ```bash
   ./scripts/setup_fedora.sh
   ```

3. **External Tools**
   The application bridges with the following CLI tools. Ensure they are installed and in your `$PATH`:
   - `recon-ng`
   - `theHarvester`
   - `spiderfoot`
   - `ghunt`
   - `shodan`

   *Example install for tools:*
   ```bash
   pip install recon-ng theHarvester spiderfoot ghunt shodan
   ```

## KDE Plasma Optimization
The application automatically detects the KDE Plasma environment (`XDG_CURRENT_DESKTOP=KDE`) and defaults to the system theme for better integration.

- **Toggle Theme:** You can manually switch between the "System Default" and "Nexus Dark" theme via the `View` menu.
- **Terminal:** The application uses `kitty` for tool execution. Ensure `kitty` is installed (handled by setup script).

## Running the App
```bash
nexus-osint
```
Or directly via Python:
```bash
python3 -m nexus_osint.app
```
