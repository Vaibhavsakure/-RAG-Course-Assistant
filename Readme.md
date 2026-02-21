# WhereTFIsThatTopic AI 🔍🎯

An AI-powered teaching assistant that finds exactly **where** a topic is taught in your course videos — down to the exact video number and timestamp.
<img width="1124" height="901" alt="image" src="https://github.com/user-attachments/assets/8fbd092c-d985-4158-97c0-9eebb38a6fbd" />

Built using **RAG (Retrieval-Augmented Generation)** with local LLMs via Ollama.

![Python](https://img.shields.io/badge/Python-3.11-blue)
![Flask](https://img.shields.io/badge/Flask-Backend-green)
![Ollama](https://img.shields.io/badge/Ollama-LLM-orange)

## ✨ Features

- 🔍 **Semantic Search** — Ask questions in natural language and find relevant video segments
- 🤖 **AI-Powered Answers** — Get friendly, beginner-level explanations pointing to exact videos & timestamps
- ⚡ **Streaming Responses** — Words appear in real-time as the AI generates them
- 💬 **Chat History** — Follow-up questions use conversation context
- 📚 **Video Sidebar** — Browse all indexed course videos with chunk counts
- 📤 **Video Upload** — Drag-and-drop new videos to process through the full pipeline
- 🌙 **Dark/Light Theme** — Toggle with saved preference

## 🏗️ How It Works

```
📹 Videos → 🎵 Audio (ffmpeg) → 📝 Transcripts (Whisper) → 🧩 Chunks → 🔢 Embeddings (bge-m3) → 🔍 Semantic Search → 🤖 LLM Answer (gemma3:12b)
```

## 🚀 Setup

### Prerequisites
- Python 3.11+
- [Ollama](https://ollama.ai) installed and running
- ffmpeg installed

### 1. Install Dependencies
```bash
pip install flask requests pandas numpy scikit-learn joblib
```

### 2. Download Ollama Models
```bash
ollama pull bge-m3
ollama pull gemma3:12b
```

### 3. Prepare Your Data

**Step 1** — Place your course videos in a `video/` folder

**Step 2** — Convert videos to MP3:
```bash
python video_to_mp3.py
```

**Step 3** — Transcribe audio to JSON chunks:
```bash
python mp3_to_jsons.py
```

**Step 4** — Create vector embeddings:
```bash
python preprocess_json.py
```

### 4. Run the App
```bash
python app.py
```
Open **http://localhost:5000** in your browser 🎉

## 📁 Project Structure

```
├── app.py                 # Flask backend with streaming SSE, chat history, upload
├── preprocess_json.py     # Creates embeddings from JSON chunks (batch processing)
├── process_incoming.py    # Standalone RAG query script (CLI version)
├── video_to_mp3.py        # Converts video files to MP3
├── mp3_to_jsons.py        # Transcribes MP3 to JSON chunks using Whisper
├── prompt.txt             # Base prompt template
├── templates/
│   └── index.html         # Chat UI with sidebar, upload modal, theme toggle
├── static/
│   ├── style.css          # Dark/light glassmorphic theme
│   └── script.js          # Streaming, chat history, theme, upload logic
├── .gitignore
└── README.md
```

## 🛠️ Tech Stack

| Component | Technology |
|---|---|
| Backend | Flask (Python) |
| LLM | Ollama (gemma3:12b) |
| Embeddings | bge-m3 via Ollama |
| Transcription | Whisper |
| Search | Cosine Similarity (scikit-learn) |
| Frontend | Vanilla HTML/CSS/JS |
| UI Theme | Glassmorphism, dark/light modes |

## 📝 License

MIT
