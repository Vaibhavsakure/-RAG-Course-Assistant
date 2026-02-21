import requests
import os
import json
import pandas as pd
import numpy as np
import joblib
import time


def clean_text(text):
    """Clean text to avoid NaN errors from the embedding model"""
    if not text or not isinstance(text, str):
        return "empty"
    text = text.strip()
    text = text.replace('\x00', '')  # remove null bytes
    return text if text else "empty"


def create_embedding_batch(text_list):
    """Create embeddings for a batch, with one-by-one fallback for failures"""
    cleaned = [clean_text(t) for t in text_list]
    r = requests.post("http://localhost:11434/api/embed", json={
        "model": "bge-m3",
        "input": cleaned
    })

    data = r.json()
    if "embeddings" in data:
        return data["embeddings"]

    # Batch failed — fallback to one-by-one
    print(f"  Batch failed ({data.get('error', 'unknown')}), trying one-by-one...")
    embeddings = []
    for i, text in enumerate(cleaned):
        r = requests.post("http://localhost:11434/api/embed", json={
            "model": "bge-m3",
            "input": [text]
        })
        d = r.json()
        if "embeddings" in d:
            embeddings.append(d["embeddings"][0])
        else:
            print(f"  Skipping chunk {i} (NaN error)")
            embeddings.append(None)
    return embeddings


# ===== Main Processing =====
BATCH_SIZE = 20  # Process chunks in batches of 20

jsons = [f for f in os.listdir("jsons") if f.endswith('.json')]
my_dicts = []
chunk_id = 0

print(f"Processing {len(jsons)} files (all chunks, batch size {BATCH_SIZE})...\n")
start_time = time.time()

for idx, json_file in enumerate(jsons, 1):
    file_start = time.time()

    with open(f"jsons/{json_file}", encoding='utf-8') as f:
        content = json.load(f)

    all_chunks = content['chunks']
    total_chunks = len(all_chunks)
    print(f"[{idx}/{len(jsons)}] {json_file} ({total_chunks} chunks) ", end='', flush=True)

    # Process in batches
    all_embeddings = []
    for batch_start in range(0, total_chunks, BATCH_SIZE):
        batch_end = min(batch_start + BATCH_SIZE, total_chunks)
        batch_texts = [c['text'] for c in all_chunks[batch_start:batch_end]]
        batch_embeddings = create_embedding_batch(batch_texts)
        all_embeddings.extend(batch_embeddings)
        print(".", end='', flush=True)

    # Add chunks with valid embeddings
    added = 0
    for i, chunk in enumerate(all_chunks):
        if all_embeddings[i] is None:
            continue
        chunk['chunk_id'] = chunk_id
        chunk['embedding'] = all_embeddings[i]
        chunk_id += 1
        my_dicts.append(chunk)
        added += 1

    file_time = time.time() - file_start
    skipped = total_chunks - added
    if skipped > 0:
        print(f" ✓ {added}/{total_chunks} ({skipped} skipped, {file_time:.1f}s)")
    else:
        print(f" ✓ {added} chunks ({file_time:.1f}s)")

total_time = time.time() - start_time

print(f"\n{'='*60}")
print(f"Total chunks embedded: {len(my_dicts)}")
print(f"Total time: {total_time:.1f}s ({total_time/60:.1f} min)")
print(f"{'='*60}")

if my_dicts:
    df = pd.DataFrame.from_records(my_dicts)
    joblib.dump(df, "embedding.joblib")
    print(f"\n✓ Saved {len(df)} embeddings to embedding.joblib")
else:
    print("\n✗ No data to save")