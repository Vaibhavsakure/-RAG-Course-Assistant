from flask import Flask, render_template, request, jsonify, Response
import joblib
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np
import requests
import os
import json
import subprocess
import threading
import shutil

app = Flask(__name__)

# Load embeddings once at startup
EMBEDDING_PATH = os.path.join(os.path.dirname(__file__), "embedding.joblib")
df = joblib.load(EMBEDDING_PATH)
print(f"✓ Loaded {len(df)} chunks from embedding.joblib")

# Pipeline status tracking
pipeline_status = {"running": False, "stage": "", "progress": 0, "message": ""}


def create_embedding(text_list):
    r = requests.post("http://localhost:11434/api/embed", json={
        "model": "bge-m3",
        "input": text_list
    })
    data = r.json()
    if "embeddings" not in data:
        raise Exception(f"Embedding error: {data.get('error', 'unknown')}")
    return data["embeddings"]


def search_chunks(query, top_n=5):
    """Embed query and find similar chunks. Returns sources + prompt."""
    question_embedding = create_embedding([query])

    similarities = cosine_similarity(
        np.vstack(df['embedding']), question_embedding
    ).flatten()

    max_index = similarities.argsort()[::-1][0:top_n]
    result_df = df.loc[max_index]

    chunks_json = result_df[["title", "number", "text", "start", "end"]].to_json(orient="records")

    sources = []
    for _, row in result_df.iterrows():
        start_mins = int(row['start'] // 60)
        start_secs = int(row['start'] % 60)
        end_mins = int(row['end'] // 60)
        end_secs = int(row['end'] % 60)
        sources.append({
            "title": row['title'],
            "video_number": str(row['number']),
            "text": row['text'].strip(),
            "start": f"{start_mins}:{start_secs:02d}",
            "end": f"{end_mins}:{end_secs:02d}",
            "similarity": round(float(similarities[row.name]), 3)
        })

    return chunks_json, sources


def build_prompt(query, chunks_json, history=None):
    """Build the LLM prompt with optional chat history."""
    history_text = ""
    if history and len(history) > 0:
        history_text = "\nRecent conversation for context:\n"
        for h in history[-3:]:  # last 3 exchanges
            history_text += f'Student: "{h["question"]}"\nAssistant: {h["answer"]}\n'
        history_text += "\n"

    return f'''You are a friendly teaching assistant called WhereTFIsThatTopic AI. A student asked a question and below are the most relevant video subtitle chunks from the course.

Video chunks (for your reference only, do NOT mention JSON or data format to the student):
{chunks_json}
{history_text}
Student's question: "{query}"

Instructions:
- Answer in simple, friendly language that a beginner can easily understand
- Tell them which video number and name to watch, and at what time (convert seconds to minutes:seconds format like 2:30)
- Keep your answer short and clear (3-5 sentences max)
- Do NOT use any markdown formatting like ** or ## or bullet points. Write plain text only
- Do NOT mention technical terms like embeddings, chunks, JSON, or similarity scores
- If the question is not related to web development or the course, politely say you can only help with course-related questions
- If this is a follow-up question, use the conversation history above for context
'''


# ===== Routes =====

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/ask-stream", methods=["POST"])
def ask_stream():
    """Streaming endpoint using Server-Sent Events"""
    data = request.get_json()
    question = data.get("question", "").strip()
    history = data.get("history", [])

    if not question:
        return jsonify({"error": "Please enter a question"}), 400

    try:
        chunks_json, sources = search_chunks(question)
        prompt = build_prompt(question, chunks_json, history)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    def generate():
        # First, send sources as a JSON event
        yield f"data: {json.dumps({'type': 'sources', 'sources': sources})}\n\n"

        # Stream LLM response
        try:
            r = requests.post("http://localhost:11434/api/generate", json={
                "model": "gemma3:12b",
                "prompt": prompt,
                "stream": True
            }, stream=True)

            for line in r.iter_lines():
                if line:
                    chunk = json.loads(line)
                    token = chunk.get("response", "")
                    if token:
                        yield f"data: {json.dumps({'type': 'token', 'token': token})}\n\n"
                    if chunk.get("done", False):
                        yield f"data: {json.dumps({'type': 'done'})}\n\n"
                        break
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'error': str(e)})}\n\n"

    return Response(generate(), mimetype='text/event-stream',
                    headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'})


@app.route("/api/ask", methods=["POST"])
def ask():
    """Non-streaming fallback endpoint"""
    data = request.get_json()
    question = data.get("question", "").strip()
    history = data.get("history", [])

    if not question:
        return jsonify({"error": "Please enter a question"}), 400

    try:
        chunks_json, sources = search_chunks(question)
        prompt = build_prompt(question, chunks_json, history)

        r = requests.post("http://localhost:11434/api/generate", json={
            "model": "gemma3:12b",
            "prompt": prompt,
            "stream": False
        })
        answer = r.json()["response"]

        return jsonify({"answer": answer, "sources": sources})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/status")
def status():
    try:
        r = requests.get("http://localhost:11434/api/tags", timeout=3)
        ollama_ok = r.status_code == 200
    except Exception:
        ollama_ok = False

    return jsonify({
        "ollama": ollama_ok,
        "chunks_loaded": len(df),
        "pipeline": pipeline_status
    })


@app.route("/api/videos")
def videos():
    """List all indexed videos with chunk counts"""
    video_list = []
    if 'title' in df.columns and 'number' in df.columns:
        grouped = df.groupby(['number', 'title']).size().reset_index(name='chunks')
        for _, row in grouped.iterrows():
            video_list.append({
                "number": str(row['number']),
                "title": row['title'],
                "chunks": int(row['chunks'])
            })
        video_list.sort(key=lambda x: int(x['number']) if x['number'].isdigit() else 0)
    return jsonify({"videos": video_list})


@app.route("/api/upload", methods=["POST"])
def upload_video():
    """Upload a video file and run the full pipeline"""
    global pipeline_status

    if pipeline_status["running"]:
        return jsonify({"error": "Pipeline is already running"}), 409

    if 'video' not in request.files:
        return jsonify({"error": "No video file provided"}), 400

    file = request.files['video']
    if file.filename == '':
        return jsonify({"error": "No file selected"}), 400

    # Save uploaded video
    video_dir = os.path.join(os.path.dirname(__file__), "video")
    os.makedirs(video_dir, exist_ok=True)
    video_path = os.path.join(video_dir, file.filename)
    file.save(video_path)

    # Run pipeline in background
    thread = threading.Thread(target=run_pipeline, args=(video_path, file.filename))
    thread.daemon = True
    thread.start()

    return jsonify({"message": "Upload successful, processing started", "filename": file.filename})


@app.route("/api/pipeline-status")
def get_pipeline_status():
    return jsonify(pipeline_status)


def run_pipeline(video_path, filename):
    """Run the full ingestion pipeline in background"""
    global pipeline_status, df

    pipeline_status = {"running": True, "stage": "Converting to MP3", "progress": 20, "message": f"Processing {filename}..."}

    base_name = os.path.splitext(filename)[0]
    audio_dir = os.path.join(os.path.dirname(__file__), "audios")
    os.makedirs(audio_dir, exist_ok=True)
    audio_path = os.path.join(audio_dir, f"{base_name}.mp3")

    try:
        # Step 1: Video to MP3
        subprocess.run(["ffmpeg", "-i", video_path, "-y", audio_path],
                       capture_output=True, check=True)
        pipeline_status.update({"stage": "Transcribing audio", "progress": 40})

        # Step 2: Transcribe with Whisper
        import whisper
        model = whisper.load_model("large-v2")
        result = model.transcribe(audio_path, language="hi", task="translate", word_timestamps=False)

        chunks = []
        for segment in result["segments"]:
            chunks.append({
                "number": base_name.split("_")[0] if "_" in base_name else "0",
                "title": base_name.split("_")[1] if "_" in base_name else base_name,
                "start": segment["start"],
                "end": segment["end"],
                "text": segment["text"]
            })

        # Save JSON
        json_dir = os.path.join(os.path.dirname(__file__), "jsons")
        os.makedirs(json_dir, exist_ok=True)
        json_path = os.path.join(json_dir, f"{base_name}.mp3.json")
        with open(json_path, "w") as f:
            json.dump({"chunks": chunks, "text": result["text"]}, f)

        pipeline_status.update({"stage": "Creating embeddings", "progress": 70})

        # Step 3: Create embeddings
        texts = [c['text'] for c in chunks]
        embeddings = create_embedding(texts)

        for i, chunk in enumerate(chunks):
            chunk['embedding'] = embeddings[i]
            chunk['chunk_id'] = len(df) + i

        # Step 4: Update dataframe
        new_df = __import__('pandas').DataFrame.from_records(chunks)
        df = __import__('pandas').concat([df, new_df], ignore_index=True)
        joblib.dump(df, os.path.join(os.path.dirname(__file__), "embedding.joblib"))

        pipeline_status = {"running": False, "stage": "Complete", "progress": 100,
                           "message": f"✓ Added {len(chunks)} chunks from {filename}"}

    except Exception as e:
        pipeline_status = {"running": False, "stage": "Error", "progress": 0,
                           "message": f"Error: {str(e)}"}


if __name__ == "__main__":
    app.run(debug=True, port=5000)
