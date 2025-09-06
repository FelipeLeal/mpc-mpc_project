import os
import json
import hashlib
from typing import List, Dict, Set
from datetime import datetime

import sys
import logging
import logging.config
import google.generativeai as genai
from dotenv import load_dotenv
from fastmcp import FastMCP

# Configure logging to be simple and robust, writing to stderr by default.
logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(levelname)s: %(message)s")

# Load environment variables from .env file
load_dotenv()

# Configure Gemini API
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY or GEMINI_API_KEY == "tu_clave_de_api_de_gemini":
    logging.warning(
        "WARNING: GEMINI_API_KEY is not configured in .env file. The /ask_gemini endpoint will fail."
    )
    model = None
else:
    genai.configure(api_key=GEMINI_API_KEY)
    model = genai.GenerativeModel("gemini-1.5-flash-latest")

# Root directory that your MCP server will expose
CONTEXT_ROOT = os.path.abspath("/data/project")

# FastMCP inherits from FastAPI, so the instance is the application itself
server = FastMCP(CONTEXT_ROOT)

# Persistence variables
PROJECT_KNOWLEDGE = ""
ANALYZED_FILES: Set[str] = set()
FILE_HASHES: Dict[str, str] = {}
KNOWLEDGE_CACHE_FILE = os.path.join(CONTEXT_ROOT, ".mcp_knowledge_cache.json")


def load_persistent_knowledge():
    """Load persistent knowledge from file"""
    global PROJECT_KNOWLEDGE, ANALYZED_FILES, FILE_HASHES

    try:
        if os.path.exists(KNOWLEDGE_CACHE_FILE):
            with open(KNOWLEDGE_CACHE_FILE, "r", encoding="utf-8") as f:
                cache_data = json.load(f)
                PROJECT_KNOWLEDGE = cache_data.get("knowledge", "")
                ANALYZED_FILES = set(cache_data.get("analyzed_files", []))
                FILE_HASHES = cache_data.get("file_hashes", {})
                logging.info(
                    f"Persistent knowledge loaded: {len(ANALYZED_FILES)} files analyzed")
    except Exception as e:
        logging.warning(f"Could not load persistent knowledge: {e}")


def save_persistent_knowledge():
    """Save persistent knowledge to file"""
    try:
        cache_data = {
            "knowledge": PROJECT_KNOWLEDGE,
            "analyzed_files": list(ANALYZED_FILES),
            "file_hashes": FILE_HASHES,
            "last_updated": datetime.now().isoformat()
        }
        with open(KNOWLEDGE_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(cache_data, f, indent=2, ensure_ascii=False)
    except Exception as e:
        logging.error(f"Error saving persistent knowledge: {e}")


def get_file_hash(file_path: str) -> str:
    """Calculate MD5 hash of a file"""
    try:
        with open(file_path, "rb") as f:
            return hashlib.md5(f.read()).hexdigest()
    except Exception:
        return ""


def extract_key_insights(question: str, response: str) -> str:
    """Extract key insights from response to store in persistent knowledge"""
    # Simplified - you could improve this with a specific prompt to Gemini
    insights = f"Q: {question[:100]}..."

    # Extract relevant technical information
    if "función" in response.lower() or "class" in response.lower():
        insights += " | Contains: code definitions"
    if "error" in response.lower() or "problema" in response.lower():
        insights += " | Identifies: technical issues"
    if "mejora" in response.lower() or "optimiz" in response.lower():
        insights += " | Suggests: optimizations"

    return insights[:200] + "..." if len(insights) > 200 else insights


def get_relevant_context_files() -> List[str]:
    """Get relevant context files automatically"""
    relevant_files = []

    # Include common main files
    common_files = [
        "README.md", "main.py", "app.py", "index.py",
        "requirements.txt", "package.json", "config.py"
    ]

    for file_name in common_files:
        full_path = os.path.join(CONTEXT_ROOT, file_name)
        if os.path.exists(full_path):
            relevant_files.append(file_name)

    # Add previously analyzed important files
    for analyzed_file in list(ANALYZED_FILES)[
        :5]:  # Limit to 5 most relevant files
        if analyzed_file not in relevant_files:
            relevant_files.append(analyzed_file)

    return relevant_files


def check_file_changes(file_path: str) -> bool:
    """Check if a file has changed since last analysis"""
    full_path = os.path.abspath(os.path.join(CONTEXT_ROOT, file_path))
    current_hash = get_file_hash(full_path)
    old_hash = FILE_HASHES.get(file_path, "")

    if current_hash != old_hash:
        FILE_HASHES[file_path] = current_hash
        return True
    return False


# Load knowledge on startup
load_persistent_knowledge()


@server.tool()
async def ask_gemini(question: str, context_files: List[str] = None) -> str:
    """
    Answer a question using Google's Gemini model, optionally using
    the content of specified files as context.

    Args:
        question: The question to ask.
        context_files: A list of file paths (relative to project) to use as context.
    """
    global PROJECT_KNOWLEDGE, ANALYZED_FILES

    if not model:
        return "Error: Gemini API key is not configured. Please set GEMINI_API_KEY in your .env file."

    # If no files specified, use relevant files automatically
    if context_files is None or len(context_files) == 0:
        context_files = get_relevant_context_files()

    # Build files context
    files_context = ""
    files_changed = False

    for file_path in context_files:
        # Security check: ensure file is within CONTEXT_ROOT
        full_path = os.path.abspath(os.path.join(CONTEXT_ROOT, file_path))
        if not full_path.startswith(CONTEXT_ROOT):
            continue

        try:
            # Check if file changed
            if check_file_changes(file_path):
                files_changed = True

            with open(full_path, "r", encoding="utf-8") as f:
                file_content = f.read()
                files_context += f"--- Content of {file_path} ---\n{file_content}\n\n"
                ANALYZED_FILES.add(file_path)
        except FileNotFoundError:
            continue

    # Build prompt with persistent context
    prompt = f"""PERSISTENT PROJECT CONTEXT:
{PROJECT_KNOWLEDGE}

CURRENT FILES:
{files_context}

INSTRUCTIONS: 
- Use both persistent context and current files
- If there are conflicts, prioritize the most recent information from files
- Maintain coherence with previous project knowledge

QUESTION: {question}"""

    try:
        response = model.generate_content(prompt)
        response_text = response.text

        # Update persistent knowledge
        new_insight = extract_key_insights(question, response_text)
        PROJECT_KNOWLEDGE += f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M')}] {new_insight}"

        # Keep knowledge limited (last 50 entries)
        knowledge_lines = PROJECT_KNOWLEDGE.split('\n')
        if len(knowledge_lines) > 50:
            PROJECT_KNOWLEDGE = '\n'.join(knowledge_lines[-50:])

        # Save persistent knowledge
        save_persistent_knowledge()

        return response_text
    except Exception as e:
        return f"Error generating Gemini response: {e}"


@server.tool()
async def reset_project_knowledge() -> str:
    """Reset the persistent project knowledge"""
    global PROJECT_KNOWLEDGE, ANALYZED_FILES, FILE_HASHES

    PROJECT_KNOWLEDGE = ""
    ANALYZED_FILES.clear()
    FILE_HASHES.clear()

    # Remove cache file
    try:
        if os.path.exists(KNOWLEDGE_CACHE_FILE):
            os.remove(KNOWLEDGE_CACHE_FILE)
    except Exception as e:
        logging.error(f"Error removing cache: {e}")

    return "Project persistent knowledge reset successfully."


@server.tool()
async def get_project_summary() -> str:
    """Get a summary of the accumulated project knowledge"""
    if not PROJECT_KNOWLEDGE:
        return "No persistent knowledge accumulated yet."

    summary = f"""PROJECT SUMMARY:

Analyzed files: {len(ANALYZED_FILES)}
Files: {', '.join(list(ANALYZED_FILES)[:10])}{'...' if len(ANALYZED_FILES) > 10 else ''}

Accumulated knowledge:
{PROJECT_KNOWLEDGE[-1000:]}...
"""
    return summary


# python
if __name__ == "__main__":
    try:
        transport = os.getenv("MCP_TRANSPORT", "http").lower()
        if transport == "http":
            host = os.getenv("MCP_HOST", "0.0.0.0")
            port = int(os.getenv("MCP_PORT", "3001"))
            logging.info(f"Starting MCP server '{CONTEXT_ROOT}' with transport 'http' on {host}:{port}")
            server.run(transport="http", host=host, port=port, show_banner=False)
        else:
            logging.info("Running in stdio mode, waiting for input...")
            sys.stderr.flush()
            server.run(transport="stdio", show_banner=False)
    except Exception as e:
        logging.error(f"Server crashed with an unhandled exception: {e}", exc_info=True)
    finally:
        logging.info("Server process finished.")
        sys.stderr.flush()