"""
D&D Session Pipeline - run.py
------------------------------
Automates the full workflow:
1. Transcribes .aac speaker files using Whisper
2. Merges transcripts into a single session file
3. Sends transcript to Claude API for summarization
4. Saves recap to summaries folder
5. Appends a short entry to the campaign log for future session context

Folder structure expected:
    dnd_transcribe/
        audio/          <- place .aac files here before running
        transcripts/    <- individual speaker transcripts saved here
        summaries/      <- full session recaps saved here
        campaign_log/   <- running campaign history stored here
        run.py          <- this file
"""

import os
import glob # finds files matching a pattern
import sys
import subprocess
import anthropic
from datetime import datetime
import yt_dlp


# ─────────────────────────────────────────────
# CONFIGURATION — edit these if anything changes
# ─────────────────────────────────────────────

# Base Folder - update this if you move the project
BASE_DIR = os.path.join(os.environ["USERPROFILE"], "OneDrive", "Documents", "dnd_transcribe")

AUDIO_DIR = os.path.join(BASE_DIR, "audio")
TRANSCRIPT_DIR = os.path.join(BASE_DIR, "transcripts")
SUMMARY_DIR = os.path.join(BASE_DIR, "summaries")
SUMMARY_DIR2 = os.path.join(BASE_DIR, "mini_campaign3_summaries")

# Whisper model - medium recommended for fantasy/DND vocabulary
WHISPER_MODEL = "medium"

# Minimum transcript length to be considered valid (in characters)
# Scripts shorter than this will be flagged and skipped
MIN_TRANSCRIPT_LENGTH = 100

CAMPAIGN_LOG = os.path.join(BASE_DIR, "campaign_log", "campaign_history.txt")
CAMPAIGN_LOG2 = os.path.join(BASE_DIR, "mini_campaign3_log", "campaign_history.txt")
HISTORY_SESSIONS_TO_INCLUDE = 5



# ─────────────────────────────────────────────
# STEP 1 — TRANSCRIBE AUDIO FILES
# ─────────────────────────────────────────────

def transcribe_audio():
    """
    Finds all .aac files in the audio folder and runs Whisper on each one.
    Skips files that already have a transcript so you can safely stop and resume.
    Saves .txt transcripts to the transcripts folder.
    """
    print("\n" + "="*50)
    print("STEP 1 — Transcribing audio files")
    print("="*50)

    aac_files = glob.glob(os.path.join(AUDIO_DIR, "*.aac")) + glob.glob(os.path.join(AUDIO_DIR, "*.m4a"))# glob.glob() puts all matching files into a list


    if not aac_files:
        print("No .aac files found in audio folder, Exiting.")
        sys.exit(1)
        

    print(f"Found {len(aac_files)} audio file(s): {[os.path.basename(f) for f in aac_files]}\n")

    for index, audio_file in enumerate(aac_files, 1):
        speaker_name = os.path.splitext(os.path.basename(audio_file))[0] # grab base name from audio file, split text ("dm", ".aac") grab[0]
        output_txt = os.path.join(TRANSCRIPT_DIR, f"{speaker_name}.txt")

        # Skip if transcript already exists
        if os.path.exists(output_txt):
            print(f"[{index}/{len(aac_files)}] Skipping {speaker_name.upper()} - transcript already exists")
            continue


        print(f"[{index}/{len(aac_files)}] Processing {speaker_name.upper()}....")

        # Run Whisper on each file, outputting to transcripts folder
        result = subprocess.run(
            [
                "whisper", audio_file,
                "--model", WHISPER_MODEL,
                "--output_dir", TRANSCRIPT_DIR,
                "--output_format", "txt",
                "--initial_prompt", "Character names: Knock, Moe, Olm, Sam, Torren, Mock.",
                "--language", "English",
            ],
            capture_output = False
        )
        

        if result.returncode != 0:
            print(f"    WARNING: Whisper had an error on {speaker_name.upper()}")
        else:
            print(f"   Done - saved to transcripts/{speaker_name}.txt")   

    print("\nTranscription complete.")



# ─────────────────────────────────────────────
# STEP 2 — MERGE TRANSCRIPTS
# ─────────────────────────────────────────────

def merge_transcripts():
    """
    Reads all speaker .txt files from the transcripts folder.
    Flags near_empty tracks rather than silently including garbage.
    Returns a single merged transcript string labeled by speaker.
    """

    print("\n" + "="*50)
    print("STEP 2 — Merging transcripts")
    print("="*50)

    txt_files = glob.glob(os.path.join(TRANSCRIPT_DIR, "*.txt"))

    if not txt_files:
        print("no .txt files found in transcripts folder, Exiting")
        sys.exit(1)

    merged = []

    for txt_file in sorted(txt_files):
        speaker_name = os.path.splitext(os.path.basename(txt_file))[0] # grab base name from split [0]

        with open(txt_file, "r", encoding="utf-8") as f:
            content = f.read().strip()

        if len(content) < MIN_TRANSCRIPT_LENGTH:
            print(f" SKIPPED {speaker_name.upper()} - transcript too short ({len(content)} chars)")
            continue

        print(f"    Merged {speaker_name.upper()} ({len(content)} chars)")
        merged.append(f"[{speaker_name.upper()}]\n{content}\n")


    full_transcript = "\n\n".join(merged)
    print(f"\nMerge complete — {len(full_transcript)} total characters")
    return full_transcript



# ─────────────────────────────────────────────
# STEP 3 — LOAD CAMPAIGN HISTORY
# ─────────────────────────────────────────────

def load_campaign_history(campaign_log):
    """
    Reads the campaign log and returns the most recent N sessions summaries.
    This gives Claude narrative context so recaps referene past events.
    Returns an empty string if no history exists yet (first session).
    """

    if not os.path.exists(campaign_log):
        print("\nNo campaign history found - this must be the first session!")
        return ""

    with open(campaign_log, "r", encoding="utf-8") as f:
        campaign_history = f.read().strip()

    if not campaign_history:
        return ""
    
    # Split bvby session dividers and take the most recent N sessions
    sessions = campaign_history.split("--- SESSION ")
    sessions = [s for s in sessions if s.strip()] # remove empty entries
    recent = sessions[-HISTORY_SESSIONS_TO_INCLUDE:]
    history_text = "\n\n--- SESSION ".join(recent)
    
    print(f"\nLoaded {len(recent)} previous session(s) for context")
    return history_text


# ─────────────────────────────────────────────
# STEP 4 — SUMMARIZE WITH CLAUDE
# ─────────────────────────────────────────────

def summarize_with_claude(full_transcript, campaign_history, session_number):
    """
    Sends the merged transcript to Claude along with campaign history.
    Returns the full formatted recap as a string
    """

    print("\n" + "="*50)
    print("STEP 3 — Generating recap with Claude")
    print("="*50)

    client = anthropic.Anthropic() # automatically uses ANTHROPIC_API_KEY env variable

    # Build the history section of the prompt
    history_section = ""
    if campaign_history:
        history_section = f"""
CAMPAIGN HISTORY (previous sessions for context):
{campaign_history}

---    
"""


    prompt = f"""You are the official chronicler for a D&D campaign. You have been provided the full transcript of Session {session_number}, along with summaries of previous sessions for narrative context.

{history_section}


SESSION {session_number} TRANSCRIPT:
{full_transcript}

---

Please generate the following, clearly separated by headers:

## Title
An engaging title for the session.

## Full Narrative Recap
A well-written, chronological narrative summary of this session. Write it like a chapter in a book — engaging, clear, and capturing the key events, decisions, and dramatic moments. Reference relevant past events from the campaign history where appropriate.

## NPC Notes
For every NPC encountered or mentioned this session:
- Name
- Role/description
- What was revealed about them
- Potential future relevance

## Character Highlights 
For each player character who had meaningful participation:
- Key actions and decisions
- Roleplay moments
- Combat contributions
- Any character development or progression

## Plot Threads
- What have been the major tasks/plot points that the party has completed 
- What are the open threads throughout the campaign

## Discord Summary
{session_number}:
Title
A brief 3-5 sentence summary suitable for posting in a Discord channel. Should be punchy and readable, capturing the essence of the session without spoilers for absent players.

"""

    message = client.messages.create(
        model="claude-opus-4-5",
        max_tokens=8096,
        messages=[
            {"role": "user", "content": prompt}
        ]
    )

    recap = message.content[0].text
    print("Recap generated successfully.")
    return recap


# ─────────────────────────────────────────────
# STEP 5 — SAVE OUTPUTS
# ─────────────────────────────────────────────

def save_outputs(recap, session_number, date_str, summary_dir, campaign_log):
    """
    Saves the full recap to the summaries folder.
    Appends a condensed entry to the campaign log for future sessions.
    """
    print("\n" + "="*50)
    print("STEP 4 — Saving outputs")
    print("="*50)

    # Save full recap
    recap_filename = f"session_{session_number:02d}_{date_str}.md"

    recap_path = os.path.join(summary_dir, recap_filename)

    with open(recap_path, "w", encoding="utf-8") as f:
        f.write(recap)

    print(f"    Full recap saved to: summaries/{recap_filename}")


    # Append condensed entry to campaign log
    # Extract just the narrative recap section for the log to keep history concise
    log_entry = f"\n\n--- SESSION {session_number} ({date_str}) ---\n"

    # Pull out just the narrative section for the log
    if "## Full Narrative Recap" in recap:
        start = recap.index("## Full Narrative Recap") + len("## Full Narrative Recap")
        # End at the next header
        next_section = recap.find("##", start)
        narrative_only = recap[start:next_section].strip() if next_section != -1 else recap[start:].strip()
        log_entry += narrative_only
    else:
        log_entry += recap[:1500] # fallback: first 1500 chars    

    with open(campaign_log, "a", encoding="utf-8") as f:
        f.write(log_entry)

    print(f"  Campaign log updated: campaign_log/campaign_history.txt")
    return recap_path

# ─────────────────────────────────────────────
# YOUTUBE OPTION — accepts YOUTUBE link
# ─────────────────────────────────────────────

def download_youtube_audio(url):

    print("\n" + "="*50)
    print("DOWNLOADING AUDIO FROM YOUTUBE")
    print("="*50)

    ydl_opts = {
        'format': 'bestaudio/best',
        'outtmpl': os.path.join(AUDIO_DIR, '%(title)s.%(ext)s'),
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'm4a',
        }],
        'keepvideo': False
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])

# ─────────────────────────────────────────────
# MAIN — runs all steps in order
# ─────────────────────────────────────────────

def main():
    # Ask for which campaign
    campaign_input = input("Which Campaign?\n"
                           + "1. Lee's\n"
                           + "2. El Paso Group\n"
                           + "Select 1 or 2: "
                           )
    
    if campaign_input == "1":
        active_log = CAMPAIGN_LOG
        active_summary_dir = SUMMARY_DIR
    else:
        active_log = CAMPAIGN_LOG2
        active_summary_dir = SUMMARY_DIR2

    # Ask for session number
    session_input = input("\nEnter session number (e.g. 15): ").strip()

    try:
        session_number = int(session_input)
    except ValueError:
        print("Invalid session number. Please enter a number like 15.")
        sys.exit(1)

    # Ask how audio is provided    
    print("\nHow would you like to provide audio?")
    print("1. Audio files already in audio/ folder")
    print("2. Download from YouTube")

    audio_choice = input("\nEnter 1 or 2: ").strip()

    if audio_choice == "2":
        url = input("Enter YouTube URL: ").strip()
        download_youtube_audio(url)

   
    
    date_str = datetime.now().strftime("%Y-%m-%d")

    print(f"\nRunning pipeline for Session {session_number} ({date_str})")
    print(f"Base directory: {BASE_DIR}")

    # Run all steps
    transcribe_audio()
    transcript = merge_transcripts()
    campaign_history = load_campaign_history(active_log)
    recap = summarize_with_claude(transcript, campaign_history, session_number)
    recap_path = save_outputs(recap, session_number, date_str, active_summary_dir, active_log)

    # Done
    print("\n" + "="*50)
    print("  PIPELINE COMPLETE")
    print("="*50)
    print(f"\nYour recap is ready at:")
    print(f"  {recap_path}")
    print("\nOpen it in VS Code or any text editor to view and copy the Discord summary.")
    print("\nSee you next Sunday! 🎲\n")
            

if __name__ == "__main__":
    main()