# Agent Instructions

## Tech Stack
- **Backend**: Python 3 (pywebview)
- **Frontend**: HTML5, CSS3, Vanilla JavaScript (Web Component-free)
- **Packaging**: PyInstaller

## Commands
| Task | Command |
|------|---------|
| Install deps | `pip install -r requirements.txt` |
| Run app | `python main.py` |
| Build exe | `pyinstaller build.spec` |

## Code Conventions
- UTF-8 file encoding with LF line endings.
- Simplified Chinese for UI text.
- Follow system preference for UI theme (Light/Dark via CSS variables).
- Configuration stored in `config.json` in exe directory.
- `main.py` handles I/O; `web/` contains static HTML/CSS/JS.
