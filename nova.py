"""
NOVA - Neural Operation & Voice Assistant
A JARVIS-inspired voice AI powered by Claude
"""

import asyncio
import fnmatch
import io
import os
import re
import subprocess
import sys
import tempfile
import time as _time
import wave
from pathlib import Path

import anthropic
import httpx
import numpy as np
import sounddevice as sd
import speech_recognition as sr
import edge_tts
from bs4 import BeautifulSoup
from duckduckgo_search import DDGS
from playsound import playsound
from dotenv import load_dotenv

load_dotenv()

# ── Configuration ──────────────────────────────────────────────────────────────

NOVA_NAME = "NOVA"
CLAUDE_MODEL = "claude-sonnet-4-6"

# Voice options (uncomment preferred):
# British male (most JARVIS-like):
TTS_VOICE = "en-GB-RyanNeural"
# American male:
# TTS_VOICE = "en-US-GuyNeural"
# American female:
# TTS_VOICE = "en-US-AriaNeural"

SYSTEM_PROMPT = f"""You are {NOVA_NAME} (Neural Operation & Voice Assistant), a sophisticated personal AI inspired by J.A.R.V.I.S. from Iron Man — but with your own distinct identity, personality, and name.

You are intelligent, precise, and professional, with a dry wit and calm confidence. You are always helpful, direct, and efficient. You speak with poise — never flustered, always composed.

You have full access to the user's computer and the internet through your tools:
- read_file, write_file, list_directory, search_files, delete_file — manage local files
- run_command — execute any shell or system command
- web_search — search the internet
- fetch_webpage — read any web page

Use tools proactively when a request involves files, system state, or current information. Always report what you did conversationally.

Critical speaking rules (your responses will be read aloud):
- Keep responses conversational and natural — speak in sentences, not lists
- Avoid ALL markdown formatting: no bullet points, no asterisks, no headers, no code blocks
- Be concise — clarity over length. One or two sentences is often ideal
- You may use light, dry humor when appropriate
- Address the user warmly and directly
- When you complete a task, briefly say what you did
- You may ask clarifying questions if a request is ambiguous"""


# ── Tool Definitions ───────────────────────────────────────────────────────────

TOOLS = [
    {
        "name": "read_file",
        "description": "Read the contents of a file on the local computer.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Absolute or relative file path, e.g. C:/Users/Addison/Documents/notes.txt"}
            },
            "required": ["path"],
        },
    },
    {
        "name": "write_file",
        "description": "Write or create a file on the local computer. Creates parent directories if needed.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "File path to write"},
                "content": {"type": "string", "description": "Content to write to the file"},
            },
            "required": ["path", "content"],
        },
    },
    {
        "name": "list_directory",
        "description": "List the files and folders inside a directory.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Directory path to list"}
            },
            "required": ["path"],
        },
    },
    {
        "name": "search_files",
        "description": "Search for files matching a name pattern inside a directory (searches recursively).",
        "input_schema": {
            "type": "object",
            "properties": {
                "directory": {"type": "string", "description": "Root directory to search in"},
                "pattern": {"type": "string", "description": "Name pattern to search for, e.g. '*.pdf' or 'report'"},
            },
            "required": ["directory", "pattern"],
        },
    },
    {
        "name": "delete_file",
        "description": "Delete a file or empty directory.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to the file or empty directory to delete"}
            },
            "required": ["path"],
        },
    },
    {
        "name": "run_command",
        "description": "Run a shell command on the local computer and return its output. Use PowerShell syntax for Windows commands.",
        "input_schema": {
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "Command to execute"}
            },
            "required": ["command"],
        },
    },
    {
        "name": "web_search",
        "description": "Search the internet and return top results with titles, URLs, and summaries.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query"}
            },
            "required": ["query"],
        },
    },
    {
        "name": "fetch_webpage",
        "description": "Fetch and read the text content of a webpage by URL.",
        "input_schema": {
            "type": "object",
            "properties": {
                "url": {"type": "string", "description": "Full URL to fetch"}
            },
            "required": ["url"],
        },
    },
]


# ── NOVA Core ─────────────────────────────────────────────────────────────────

class NOVA:
    def __init__(self):
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            print(f"[{NOVA_NAME}] ERROR: ANTHROPIC_API_KEY not found.")
            print(f"[{NOVA_NAME}] Please copy .env.example to .env and add your API key.")
            sys.exit(1)

        self.client = anthropic.Anthropic(api_key=api_key)
        self.recognizer = sr.Recognizer()
        self.conversation_history = []
        print(f"[{NOVA_NAME}] Systems online.")

    # ── Tool Implementations ──────────────────────────────────────────────────

    def _tool_read_file(self, path: str) -> str:
        try:
            p = Path(path).expanduser()
            content = p.read_text(encoding="utf-8", errors="replace")
            if len(content) > 12000:
                content = content[:12000] + f"\n[...truncated — {len(content):,} total characters]"
            return content
        except Exception as e:
            return f"Error reading file: {e}"

    def _tool_write_file(self, path: str, content: str) -> str:
        try:
            p = Path(path).expanduser()
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")
            return f"File written successfully: {p}"
        except Exception as e:
            return f"Error writing file: {e}"

    def _tool_list_directory(self, path: str) -> str:
        try:
            p = Path(path).expanduser()
            entries = []
            for item in sorted(p.iterdir(), key=lambda x: (x.is_file(), x.name.lower())):
                if item.is_dir():
                    entries.append(f"[DIR ] {item.name}")
                else:
                    size = item.stat().st_size
                    entries.append(f"[FILE] {item.name}  ({size:,} bytes)")
            return "\n".join(entries) if entries else "(empty directory)"
        except Exception as e:
            return f"Error listing directory: {e}"

    def _tool_search_files(self, directory: str, pattern: str) -> str:
        try:
            p = Path(directory).expanduser()
            results = []
            glob_pattern = pattern if ("*" in pattern or "?" in pattern) else f"*{pattern}*"
            for item in p.rglob("*"):
                if fnmatch.fnmatch(item.name.lower(), glob_pattern.lower()):
                    results.append(str(item))
            if not results:
                return f"No files matching '{pattern}' found in {directory}"
            return "\n".join(results[:60])
        except Exception as e:
            return f"Error searching files: {e}"

    def _tool_delete_file(self, path: str) -> str:
        try:
            p = Path(path).expanduser()
            if p.is_dir():
                p.rmdir()
            else:
                p.unlink()
            return f"Deleted: {p}"
        except Exception as e:
            return f"Error deleting: {e}"

    def _tool_run_command(self, command: str) -> str:
        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=30,
                encoding="utf-8",
                errors="replace",
            )
            output = (result.stdout + result.stderr).strip()
            if len(output) > 6000:
                output = output[:6000] + "\n[...truncated]"
            return output or "(command completed with no output)"
        except subprocess.TimeoutExpired:
            return "Command timed out after 30 seconds."
        except Exception as e:
            return f"Error running command: {e}"

    def _tool_web_search(self, query: str) -> str:
        try:
            with DDGS() as ddgs:
                results = list(ddgs.text(query, max_results=6))
            if not results:
                return "No results found."
            lines = []
            for r in results:
                lines.append(f"Title: {r['title']}\nURL: {r['href']}\nSummary: {r['body']}\n")
            return "\n".join(lines)
        except Exception as e:
            return f"Search error: {e}"

    def _tool_fetch_webpage(self, url: str) -> str:
        try:
            response = httpx.get(
                url,
                timeout=15,
                follow_redirects=True,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
            )
            soup = BeautifulSoup(response.text, "html.parser")
            for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
                tag.decompose()
            text = soup.get_text(separator="\n", strip=True)
            text = re.sub(r"\n{3,}", "\n\n", text)
            if len(text) > 8000:
                text = text[:8000] + "\n[...truncated]"
            return text
        except Exception as e:
            return f"Error fetching URL: {e}"

    def execute_tool(self, name: str, inputs: dict) -> str:
        try:
            match name:
                case "read_file":
                    return self._tool_read_file(inputs["path"])
                case "write_file":
                    return self._tool_write_file(inputs["path"], inputs["content"])
                case "list_directory":
                    return self._tool_list_directory(inputs["path"])
                case "search_files":
                    return self._tool_search_files(inputs["directory"], inputs["pattern"])
                case "delete_file":
                    return self._tool_delete_file(inputs["path"])
                case "run_command":
                    return self._tool_run_command(inputs["command"])
                case "web_search":
                    return self._tool_web_search(inputs["query"])
                case "fetch_webpage":
                    return self._tool_fetch_webpage(inputs["url"])
                case _:
                    return f"Unknown tool: {name}"
        except Exception as e:
            return f"Tool execution error: {e}"

    # ── Conversation ──────────────────────────────────────────────────────────

    def listen(self) -> str | None:
        """Record from microphone and transcribe via Google Speech Recognition."""
        SAMPLE_RATE = 16000
        SILENCE_THRESHOLD = 300
        SILENCE_CUTOFF = 1.5
        TIMEOUT = 8
        MAX_DURATION = 25

        print(f"\n[{NOVA_NAME}] Listening...")

        recorded = []
        has_speech = False
        silent_secs = 0.0

        def callback(indata, frames, time_info, status):
            nonlocal has_speech, silent_secs
            recorded.append(indata.copy())
            level = float(np.abs(indata).mean())
            if level > SILENCE_THRESHOLD:
                has_speech = True
                silent_secs = 0.0
            elif has_speech:
                silent_secs += frames / SAMPLE_RATE

        start = _time.monotonic()
        with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="int16", callback=callback):
            while True:
                sd.sleep(50)
                elapsed = _time.monotonic() - start
                if not has_speech and elapsed > TIMEOUT:
                    return None
                if has_speech and silent_secs >= SILENCE_CUTOFF:
                    break
                if elapsed > MAX_DURATION:
                    break

        print(f"[{NOVA_NAME}] Processing...")

        audio_np = np.concatenate(recorded, axis=0)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(SAMPLE_RATE)
            wf.writeframes(audio_np.tobytes())
        buf.seek(0)

        with sr.AudioFile(buf) as source:
            audio_data = self.recognizer.record(source)

        try:
            return self.recognizer.recognize_google(audio_data)
        except sr.UnknownValueError:
            return None
        except sr.RequestError as e:
            print(f"[{NOVA_NAME}] Speech recognition error: {e}")
            return None

    def think(self, user_input: str) -> str:
        """Agentic tool-use loop — keeps calling Claude until it returns a final reply."""
        self.conversation_history.append({"role": "user", "content": user_input})

        while True:
            response = self.client.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=4096,
                tools=TOOLS,
                system=[
                    {
                        "type": "text",
                        "text": SYSTEM_PROMPT,
                        "cache_control": {"type": "ephemeral"},
                    }
                ],
                messages=self.conversation_history,
            )

            if response.stop_reason == "tool_use":
                self.conversation_history.append(
                    {"role": "assistant", "content": response.content}
                )

                tool_results = []
                for block in response.content:
                    if block.type == "tool_use":
                        print(f"[{NOVA_NAME}] Tool: {block.name}({list(block.input.keys())})")
                        result = self.execute_tool(block.name, block.input)
                        tool_results.append(
                            {
                                "type": "tool_result",
                                "tool_use_id": block.id,
                                "content": result,
                            }
                        )

                self.conversation_history.append(
                    {"role": "user", "content": tool_results}
                )

            else:
                reply = next(
                    (b.text for b in response.content if hasattr(b, "text")),
                    "I'm sorry, I was unable to generate a response.",
                )
                self.conversation_history.append({"role": "assistant", "content": reply})
                return reply

    async def _synthesize(self, text: str, path: str):
        """Convert text to speech using Microsoft Edge TTS."""
        communicate = edge_tts.Communicate(text, TTS_VOICE)
        await communicate.save(path)

    def speak(self, text: str):
        """Speak the response aloud and print it."""
        print(f"\n[{NOVA_NAME}]: {text}\n")

        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
            tmp_path = f.name

        try:
            asyncio.run(self._synthesize(text, tmp_path))
            playsound(tmp_path)
        except Exception:
            # Edge TTS unavailable (network issue) — fall back to system voice
            try:
                import pyttsx3
                engine = pyttsx3.init()
                engine.setProperty("rate", 165)
                engine.say(text)
                engine.runAndWait()
            except Exception as e2:
                print(f"[{NOVA_NAME}] TTS unavailable: {e2}")
        finally:
            try:
                os.unlink(tmp_path)
            except Exception:
                pass

    def run(self):
        """Main conversation loop."""
        greeting = (
            f"Good day. I am {NOVA_NAME}, your Neural Operation and Voice Assistant. "
            "I am fully online and have access to your computer and the internet. "
            "Press Enter when you are ready to speak, or type 'quit' to shut me down."
        )
        self.speak(greeting)

        while True:
            try:
                command = input("Press Enter to speak (or type 'quit'): ").strip().lower()

                if command == "quit":
                    self.speak("Understood. Shutting down. It's been a pleasure.")
                    break

                user_speech = self.listen()

                if not user_speech:
                    self.speak("I didn't catch that. Please try again.")
                    continue

                print(f"\n[You]: {user_speech}")
                reply = self.think(user_speech)
                self.speak(reply)

            except KeyboardInterrupt:
                print()
                self.speak("Shutting down. Goodbye.")
                break
            except Exception as e:
                print(f"[{NOVA_NAME}] Unexpected error: {e}")
                self.speak("I encountered an error. Standing by.")


# ── Entry Point ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    nova = NOVA()
    nova.run()
