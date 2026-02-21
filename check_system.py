import requests
import os
import json
import sys

def check_ollama_running():
    """Check if Ollama service is running"""
    print("1. Checking if Ollama is running...")
    try:
        response = requests.get("http://localhost:11434", timeout=5)
        if response.status_code == 200:
            print("   ✓ Ollama is running")
            return True
        else:
            print(f"   ✗ Unexpected status code: {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("   ✗ Ollama is NOT running")
        print("   → Start it with: ollama serve")
        return False
    except Exception as e:
        print(f"   ✗ Error: {e}")
        return False


def check_model_available():
    """Check if bge-m3 model is available"""
    print("\n2. Checking if bge-m3 model is available...")
    try:
        # Try to create a test embedding
        response = requests.post(
            "http://localhost:11434/api/embed",
            json={"model": "bge-m3", "input": ["test"]},
            timeout=30
        )
        
        if response.status_code == 200:
            print("   ✓ bge-m3 model is available")
            return True
        elif response.status_code == 404:
            print("   ✗ Model not found")
            print("   → Download it with: ollama pull bge-m3")
            return False
        else:
            print(f"   ✗ Error: Status {response.status_code}")
            print(f"   Response: {response.text}")
            return False
    except Exception as e:
        print(f"   ✗ Error: {e}")
        return False


def check_json_directory():
    """Check if jsons directory exists and has files"""
    print("\n3. Checking jsons directory...")
    
    if not os.path.exists("jsons"):
        print("   ✗ 'jsons' directory does NOT exist")
        print("   → Create it and add your JSON files")
        return False
    
    print("   ✓ 'jsons' directory exists")
    
    json_files = [f for f in os.listdir("jsons") if f.endswith('.json')]
    
    if not json_files:
        print("   ✗ No JSON files found in 'jsons' directory")
        return False
    
    print(f"   ✓ Found {len(json_files)} JSON file(s)")
    
    # Check first JSON file structure
    first_file = json_files[0]
    print(f"\n   Checking structure of: {first_file}")
    
    try:
        with open(f"jsons/{first_file}", 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        if 'chunks' not in data:
            print("   ✗ JSON missing 'chunks' key")
            print(f"   Available keys: {list(data.keys())}")
            return False
        
        chunks = data['chunks']
        print(f"   ✓ Has 'chunks' key with {len(chunks)} chunks")
        
        if len(chunks) > 0:
            first_chunk = chunks[0]
            print(f"   Chunk keys: {list(first_chunk.keys())}")
            
            if 'text' not in first_chunk:
                print("   ✗ Chunks missing 'text' field")
                return False
            
            print(f"   ✓ Chunks have 'text' field")
            print(f"   Sample text: {first_chunk['text'][:60]}...")
        
        return True
        
    except json.JSONDecodeError as e:
        print(f"   ✗ Invalid JSON: {e}")
        return False
    except Exception as e:
        print(f"   ✗ Error reading file: {e}")
        return False


def test_embedding_api():
    """Test the actual embedding API with sample text"""
    print("\n4. Testing embedding API with sample text...")
    
    try:
        test_texts = ["Hello world", "This is a test"]
        
        response = requests.post(
            "http://localhost:11434/api/embed",
            json={"model": "bge-m3", "input": test_texts},
            timeout=30
        )
        
        if response.status_code != 200:
            print(f"   ✗ API returned status {response.status_code}")
            print(f"   Response: {response.text}")
            return False
        
        data = response.json()
        print(f"   Response keys: {list(data.keys())}")
        
        # Check for embeddings
        embedding_key = None
        if "embeddings" in data:
            embedding_key = "embeddings"
        elif "embedding" in data:
            embedding_key = "embedding"
        
        if embedding_key:
            embeddings = data[embedding_key]
            if isinstance(embeddings, list) and len(embeddings) > 0:
                if isinstance(embeddings[0], list):
                    print(f"   ✓ Found embeddings in '{embedding_key}' key")
                    print(f"   Number of embeddings: {len(embeddings)}")
                    print(f"   Embedding dimension: {len(embeddings[0])}")
                    print(f"   Sample (first 5 values): {embeddings[0][:5]}")
                    return True
        
        print("   ✗ Could not find embeddings in response")
        print(f"   Response structure: {json.dumps(data, indent=2)[:500]}")
        return False
        
    except Exception as e:
        print(f"   ✗ Error: {e}")
        return False


def check_dependencies():
    """Check if required Python packages are installed"""
    print("\n5. Checking Python dependencies...")
    
    required = ['requests', 'pandas']
    missing = []
    
    for package in required:
        try:
            __import__(package)
            print(f"   ✓ {package} is installed")
        except ImportError:
            print(f"   ✗ {package} is NOT installed")
            missing.append(package)
    
    if missing:
        print(f"\n   Install missing packages:")
        print(f"   pip install {' '.join(missing)}")
        return False
    
    return True


def main():
    print("="*60)
    print("RAG Teaching AI Assistant - System Check")
    print("="*60)
    
    checks = [
        ("Ollama Running", check_ollama_running),
        ("Model Available", check_model_available),
        ("JSON Files", check_json_directory),
        ("Embedding API", test_embedding_api),
        ("Dependencies", check_dependencies)
    ]
    
    results = []
    for name, check_func in checks:
        try:
            result = check_func()
            results.append((name, result))
        except Exception as e:
            print(f"\n   ✗ Unexpected error: {e}")
            results.append((name, False))
    
    print("\n" + "="*60)
    print("Summary:")
    print("="*60)
    
    all_passed = True
    for name, passed in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"{status:8} - {name}")
        if not passed:
            all_passed = False
    
    print("="*60)
    
    if all_passed:
        print("\n✓ All checks passed! You can now run: python read_chunks.py")
        return 0
    else:
        print("\n✗ Some checks failed. Please fix the issues above.")
        print("\nQuick fixes:")
        print("  1. Start Ollama:     ollama serve")
        print("  2. Pull model:       ollama pull bge-m3")
        print("  3. Install packages: pip install requests pandas")
        print("  4. Create 'jsons' folder and add JSON files")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)