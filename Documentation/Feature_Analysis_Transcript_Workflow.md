# Transcript Feature Analysis: System Architecture and Workflow

This document provides a detailed technical analysis of how the **SpeakStride** platform processes and analyzes transcripts to provide communication coaching.

---

## 1. Overview of the Analysis Flow

The analysis process transforms raw input (audio or text) into a structured set of feedback, scores, and improvement suggestions. This workflow is orchestrated primarily in the backend routes.

### High-Level Sequence:
1. **Input Acquisition**: The user provides text or audio via an API endpoint.
2. **Preprocessing & Transcription**: Audio is converted to text (if necessary); text is normalized and split into sentences.
3. **Deterministic Metric Calculation**: The system performs initial text analysis (filler words, word counts, vocabulary diversity).
4. **AI-Driven Analysis**: An NVIDIA LLM analyzes each sentence for grammar, clarity, and tone.
5. **Scoring & Aggregation**: Deterministic metrics and AI feedback are merged to calculate final performance scores.
6. **Persistence & Modular Formatting**: Results are saved to the database and formatted for the frontend.

---

## 2. Input Handling and Transcription

Transcripts can enter the system through several entry points in `backend/app/routes/transcripts.py`:

- **Text Files**: `.txt`, `.md`, `.docx`, `.vtt`, `.srt`, and `.rtf` files are parsed into plain text.
- **Audio Files**: Supported formats (wav, mp3, mp4, etc.) are transcribed using either:
    - **NVIDIA Riva (STT)**: Integrated through `transcript_generation_module.py`.
    - **Deepgram**: Used for asynchronous audio processing.
- **Direct Text**: Users can provide text directly via JSON payloads.

---

## 3. Core Analysis Logic (`text_analysis_nvidia.py`)

The heart of the "Feature Analysis" logic resides in `backend/app/routes/text_analysis_nvidia.py`. It uses a "hybrid" approach, combining fast deterministic calculations with advanced LLM analysis.

### A. Deterministic Pre-processing
Before calling the AI, the system calculates several base metrics:
- **Sentence Splitting**: Uses regex `(?<=[.!?])\s+` to identify individual sentences.
- **Filler Word Detection**: Scans for specific patterns like "um", "uh", "you know", "literally", "actually", etc.
- **Vocabulary Metrics**: Calculates total word count, unique word count, and the ratio of unique words.
- **Repetition Analysis**: Identifies frequently repeated words and consecutive repetitions.
- **Sentence Metrics**: Measures average, minimum, and maximum sentence lengths (words per sentence).

### B. LLM Processing (NVIDIA Llama 3.3 Nemotron)
The system processes the transcript in **chunks of 12 sentences**. For each chunk, it builds a detailed prompt for the AI model:

- **Prompt Context**: The system instructions tell the AI to act as an "expert spoken-English coach".
- **LLM Task**:
    - Identify grammar, tense, framing, and clarity issues.
    - Provide a **Reason** for the issue.
    - Offer a **Corrected Sentence** (grammatically perfect).
    - Offer a **Natural Version** (how a native speaker would say it).
    - Provide a **Teacher Note** (the rule or explanation for the user).
- **JSON-First Output**: The LLM returns a structured JSON containing a session summary and a sentence-by-sentence analysis array.

### C. Scoring Engine
The system uses deterministic formulas (`calculate_scores`) to ensure consistency. Scores are based on a 0–100 scale:

| Score Category | Basis for Calculation |
| :--- | :--- |
| **Grammar** | Starts at 100; penalizes for each grammar issue found by the LLM. |
| **Fluency** | Penalizes for filler words and repetition ratios. |
| **Vocabulary** | Calculated based on the unique word ratio (vocabulary diversity). |
| **Clarity** | Penalizes for excessive sentence lengths and high filler counts. |
| **Confidence** | Combines filler word usage and repetition patterns. |
| **Overall Score** | Weighted average: Grammar (24%), Clarity (21%), Confidence (20%), Fluency (19%), Vocabulary (16%). |

---

## 4. Module-Specific Outputs

The backend is architected into specific modules that filter the core analysis for different frontend views:

1. **AI Analysis Module** (`ai_analysis_module.py`): The primary orchestrator for the entire analysis sequence.
2. **Sentence Correction Module** (`sentence_correction_module.py`): Extracts the `original_sentence`, `issue`, `correction`, and `explanation` for UI display.
3. **Filler Word Detection Module** (`filler_word_detection_module.py`): Provides the count and exact character positions of filler words for highlighting.
4. **Scoring Module** (`scoring_module.py`): Summarizes the 5 category scores and the overall session score.
5. **Performance Tracking** (`performance_tracking_module.py`): Provides historical-friendly metrics like word count and unique ratio.

---

## 5. Persistence (Database)

When an analysis completes, it is persisted to a MySQL database across multiple tables to support the dashboard:

- `practice_sessions`: Tracks the overall session metadata and status.
- `transcripts`: Stores the full text and provider info.
- `session_scores`: Stores the computed 0–100 scores.
- `session_metrics`: Stores raw counts (grammar issues, fillers, sentence lengths).
- `sentence_analysis`: Stores the detailed per-sentence feedback (fixes, reasons, and notes).

---

## Summary of "What happens after receiving text"

Once text/transcript is received, the system **tokenizes** it, detects **fillers**, and passes chunks to the **NVIDIA LLM** for semantic correction. It then translates these semantic findings into **numerical scores** and **educational notes**, finally **saving** everything to the database and returning a structured JSON response to the user.
