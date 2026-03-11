# 🎲 DND Recording Pipeline

> *Transcribe. Summarize. Remember everything.*

An automated pipeline that transforms raw D&D session audio into rich, narrative session recaps — complete with NPC notes, character highlights, and a Discord-ready summary. Every recap is stored as campaign history, giving future summaries deeper narrative context over time.

---

## The Problem

After every session, someone has to write the recap. It takes time, details get missed, and after 16+ sessions the lore is impossible to track manually. The DM needs clean notes to plan future sessions. The players want to remember what actually happened. Nobody wants to spend Sunday night writing it all up by hand.

This pipeline does it automatically.

---

## How It Works

```
Craig Bot (Discord)
    ↓ per-speaker .aac audio files
OpenAI Whisper + PyTorch
    ↓ converts audio → spectrograms → text transcripts
Python (merge + clean)
    ↓ combines speaker transcripts into one session file
Claude API (Anthropic)
    ↓ summarizes transcript using campaign history for context
Markdown Recap
    ↓ saved locally with full narrative, NPC notes, character highlights, Discord summary
Campaign Log
    ↓ narrative appended for future session context
```

---

## Features

- **Automatic transcription** — runs OpenAI Whisper locally on GPU via PyTorch for fast, accurate speech-to-text
- **Per-speaker labeling** — Craig Bot records separate audio tracks per player, so each speaker is identified in the transcript
- **Smart skip logic** — safely stop and resume mid-transcription without re-processing completed files
- **Near-empty track detection** — flags mic issues rather than silently polluting the summary
- **Campaign memory** — stores the last 5 session narratives and passes them as context to Claude, so recaps reference past events naturally
- **Structured output** — every recap includes a full narrative, NPC notes, character highlights, and a short Discord-ready summary
- **Auto-dated files** — recaps saved as `session_16_2026-03-11.md` for clean organization

---

## Tech Stack

| Tool | Role |
|------|------|
| [Craig Bot](https://craig.chat) | Records Discord sessions as per-speaker AAC audio tracks |
| [OpenAI Whisper](https://github.com/openai/whisper) | Converts audio into text via spectrogram analysis |
| [PyTorch](https://pytorch.org) | ML framework that runs Whisper inference on GPU |
| [FFmpeg](https://ffmpeg.org) | Decodes audio files into raw waveform data for Whisper |
| [Anthropic Claude API](https://www.anthropic.com) | Generates narrative recaps from merged transcripts |
| Python | Orchestrates the full pipeline |

---

## Folder Structure

```
dnd-recording-pipeline/
├── audio/              ← place .aac files here before running
├── transcripts/        ← individual speaker transcripts (auto-generated)
├── summaries/          ← full session recaps (auto-generated)
├── campaign_log/       ← running campaign history (auto-generated)
├── run.py              ← the one script you run
├── .gitignore
└── README.md
```

---

## Setup

### Prerequisites

- Python 3.11+
- NVIDIA GPU recommended (runs on CPU but slower)
- [FFmpeg](https://ffmpeg.org) installed and added to PATH
- [Anthropic API key](https://console.anthropic.com)

### Install dependencies

```bash
pip install openai-whisper anthropic torch
```

### Set your API key

```bash
# Windows
[Environment]::SetEnvironmentVariable("ANTHROPIC_API_KEY", "your-key-here", "User")

# Mac/Linux
export ANTHROPIC_API_KEY="your-key-here"
```

### Configure

Edit the config section at the top of `run.py` if your folder path differs:

```python
BASE_DIR = os.path.join(os.environ["USERPROFILE"], "OneDrive", "Documents", "dnd_transcribe")
WHISPER_MODEL = "medium"  # tiny, base, small, medium, large
MIN_TRANSCRIPT_LENGTH = 100
HISTORY_SESSIONS_TO_INCLUDE = 5
```

---

## Usage

Every Sunday after your session:

1. Download your Craig Bot audio files (`.aac`) into `audio/`
2. Run the pipeline:

```bash
python run.py
```

3. Enter your session number when prompted
4. Walk away — come back to a finished recap in `summaries/`

---

## Example Output

Each session generates a structured markdown file:

```
## Full Narrative Recap
The party arrived in Rexxentrum as the execution clock ticked down...

## NPC Notes
**High Priestess Solmara** — Powerful divine caster at the Chantry of the Dawn Father.
Cannot see through the shadow obscuring Moe's true nature. Potential key ally...

## Character Highlights
**Moe** — Entered the Dawn Father's sacred light and experienced catastrophic visions
of the Calamity. Took 22 electrical damage. May be far older than anyone realized...

## Discord Summary
The party reached Rexxentrum's inner wards and met High Priestess Solmara —
turns out she can't see whatever is hiding inside Moe. Speaking of Moe, he walked
into sacred light and got hit with memories of the CALAMITY. Session ended with
Knock and Moe surrounded by bounty hunters in an alley. "Where is your brother?"
```

---

## Why This Project

Built to solve a real problem for a real campaign. What started as a manual copy-paste workflow evolved into a local ML inference pipeline running transformer-based speech recognition on a consumer GPU, connected to a cloud LLM API for narrative generation — all orchestrated in Python.

The same architecture could be adapted for any recurring meeting, podcast, or long-form audio that needs automated summarization with persistent memory.

---

*Currently used every Sunday. Campaign ongoing.*
