# NOVA - Neural Operation & Voice Assistant

A JARVIS-inspired AI voice assistant with a holographic GUI, powered by Claude and built entirely in Python. NOVA listens to natural speech, executes tasks on your computer, searches the web, manages files, and responds with natural text-to-speech — all through an animated cyberpunk-style interface.

![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)
![Claude API](https://img.shields.io/badge/Claude-Sonnet_4.6-6B4FBB?logo=anthropic&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Windows-0078D6?logo=windows&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

---

## Demo

```
┌──────────────────────────────────┬──────────────────────────┐
│                                  │   CONVERSATION LOG       │
│        ┌──────────────┐          │                          │
│        │  ╔══════╗    │          │   You                    │
│        │  ║ ●  ● ║    │          │   What's the weather     │
│        │  ║  ──  ║    │          │   in New York today?     │
│        │  ╚══════╝    │          │                          │
│        └──────────────┘          │   NOVA                   │
│                                  │   It's currently 72°F    │
│         N  O  V  A               │   and partly cloudy in   │
│  NEURAL OPERATION & VOICE ASST.  │   Manhattan...           │
│                                  │                          │
│     ◉  LISTENING                 │  ┌──────────────────┐    │
│                                  │  │   ◉  SPEAK       │    │
└──────────────────────────────────┴──────────────────────────┘
```

---

## Features

### Voice Interaction
- **Wake word activation** — say "NOVA" to trigger hands-free, or press `Space` for manual mode
- **Real-time speech recognition** via Google Speech API with silence detection and auto-cutoff
- **Natural text-to-speech** using Microsoft Edge TTS (British male voice by default) with pyttsx3 fallback

### Agentic AI Core
- **Powered by Claude (Sonnet 4.6)** — full conversational AI with tool-use capabilities
- **Agentic tool loop** — NOVA autonomously decides which tools to call, chains multiple tool calls, and synthesizes results into a natural spoken response
- **Prompt-cached system prompt** for low-latency multi-turn conversations

### Computer Control (8 Built-in Tools)
| Tool | Description |
|------|-------------|
| `read_file` | Read any file on the local filesystem |
| `write_file` | Create or overwrite files, auto-creating directories |
| `list_directory` | Browse folder contents with file sizes |
| `search_files` | Recursive glob search across directories |
| `delete_file` | Remove files or empty directories |
| `run_command` | Execute any shell/PowerShell command |
| `web_search` | Search the internet via DuckDuckGo |
| `fetch_webpage` | Scrape and extract text from any URL |

### Holographic GUI
- **Animated cyberpunk interface** built with Tkinter — no external UI framework required
- **Reactive state visualization** — the central "eye" animates differently for each state: wake, standby, listening, processing, speaking
- **Conversation log panel** with color-coded user/NOVA messages
- **Scanline, pulsing rings, and rotating arc segments** that respond to assistant state

---

## Architecture

```
                    ┌─────────────────────────────────────────┐
                    │              nova_gui.py                 │
                    │   Tkinter GUI  •  Wake Word Loop         │
                    │   Animation Engine  •  State Machine     │
                    └──────────────────┬──────────────────────┘
                                       │
                    ┌──────────────────▼──────────────────────┐
                    │               nova.py                    │
                    │          NOVA Core Engine                │
                    ├─────────────────────────────────────────┤
                    │                                         │
                    │  ┌───────────┐    ┌──────────────────┐  │
                    │  │  listen() │    │     think()       │  │
                    │  │ Mic → WAV │    │  Agentic Loop:    │  │
                    │  │  → STT   │    │  Claude API call  │  │
                    │  └───────────┘    │  → tool_use?      │  │
                    │                   │    → execute tool  │  │
                    │  ┌───────────┐    │    → feed result   │  │
                    │  │  speak()  │    │    → repeat        │  │
                    │  │ Text →    │    │  → end_turn?       │  │
                    │  │ Edge TTS  │    │    → return reply   │  │
                    │  │  → MP3   │    └──────────────────┘  │
                    │  └───────────┘                          │
                    │                                         │
                    │  ┌──────────────────────────────────┐   │
                    │  │         Tool Implementations      │   │
                    │  │  File I/O • Shell • Web Search    │   │
                    │  │  Web Scraping • Directory Ops     │   │
                    │  └──────────────────────────────────┘   │
                    └─────────────────────────────────────────┘
                                       │
                    ┌──────────────────▼──────────────────────┐
                    │           External Services              │
                    │  Claude API  •  Google STT  •  Edge TTS  │
                    │  DuckDuckGo  •  Target Websites          │
                    └─────────────────────────────────────────┘
```

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| **AI Engine** | Anthropic Claude API (Sonnet 4.6) with tool use |
| **Speech-to-Text** | Google Speech Recognition via `SpeechRecognition` |
| **Text-to-Speech** | Microsoft Edge TTS (`edge-tts`) with `pyttsx3` fallback |
| **Audio I/O** | `sounddevice` + `numpy` for real-time mic capture |
| **Web Search** | DuckDuckGo Search API (`duckduckgo-search`) |
| **Web Scraping** | `httpx` + `BeautifulSoup4` |
| **GUI** | Tkinter (Python standard library) |
| **Build** | PyInstaller → standalone `.exe` |

---

## Getting Started

### Prerequisites
- Python 3.12+
- An [Anthropic API key](https://console.anthropic.com/)
- A working microphone

### Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/nova.git
cd nova

# Install dependencies
pip install -r requirements.txt

# Configure your API key
cp .env.example .env
# Edit .env and paste your Anthropic API key
```

### Running NOVA

```bash
# Launch with the holographic GUI (recommended)
python nova_gui.py

# Or run in terminal-only mode (no GUI)
python nova.py
```

### Building a Standalone Executable

```bash
# Windows only — produces dist/NOVA.exe
build.bat
```

> **Note:** Copy your `.env` file into the same directory as `NOVA.exe` before running.

---

## Project Structure

```
nova/
├── nova.py            # Core engine — Claude integration, tools, voice I/O
├── nova_gui.py        # Holographic GUI with wake-word detection
├── requirements.txt   # Python dependencies
├── .env.example       # API key template
├── build.bat          # PyInstaller build script for Windows
├── NOVA.spec          # PyInstaller spec (auto-generated)
├── dist/
│   └── NOVA.exe       # Compiled standalone executable
└── Logs/
    └── cpu.log        # System resource logs
```

---

## How It Works

### 1. Wake Word Detection
The GUI runs a continuous background thread that records 2.5-second audio chunks, checks energy levels to skip silence, and sends non-silent chunks to Google STT. If the transcription contains "NOVA", it either extracts an inline command ("Nova, what time is it?") or acknowledges and opens a full listening window.

### 2. Speech Recognition
When actively listening, NOVA records from the microphone using `sounddevice`, detecting speech onset via an energy threshold (300) and ending capture after 1.5 seconds of silence. The raw `int16` audio buffer is converted to WAV and transcribed via Google's Speech Recognition API.

### 3. Agentic Reasoning
User input is sent to Claude with the full conversation history and 8 tool definitions. Claude decides whether to respond directly or call tools. If tools are invoked, NOVA executes them locally and feeds results back to Claude in a loop — Claude can chain multiple tool calls before producing a final natural-language response.

### 4. Text-to-Speech
The response is synthesized to an MP3 via Microsoft Edge TTS (neural voice) and played back. If Edge TTS is unavailable (e.g., no internet), it falls back to the local `pyttsx3` SAPI5 engine.

### 5. GUI Animation
The Tkinter canvas renders at ~30 FPS with state-driven animations. Each assistant state (wake, standby, listening, processing, speaking) has unique colors, animation speeds, and visual behaviors — pulsing rings, rotating arc segments, a scanning beam, and an animated iris that responds to the current activity.

---

## Configuration

Voice options can be changed in `nova.py`:

```python
# British male (default — most JARVIS-like)
TTS_VOICE = "en-GB-RyanNeural"

# American male
TTS_VOICE = "en-US-GuyNeural"

# American female
TTS_VOICE = "en-US-AriaNeural"
```

The AI model, system prompt personality, and tool definitions are all configurable in the same file.

---

## License

This project is available under the MIT License.
