# # paste the entire content below (this is the updated version)

# import os
# import difflib
# import json
# import requests
# import re
# import shutil
# import chardet
# import logging
# from git import Repo, GitCommandError
# from .utils import read_file, write_file, verify_code
# from .frontend_utils import verify_typescript, verify_json, get_file_type
# from .code_analyzer import find_relevant_files, classify_bug_type

# logger = logging.getLogger(__name__)
# if not logger.handlers:
#     # Development basic config; in production, use Django logging config
#     logging.basicConfig(level=logging.INFO)

# # ---- Configurable constants
# MAX_FILE_SIZE_BYTES = 500 * 1024  # skip files larger than 500 KB
# EXCLUDE_DIRS = {
#     "venv", ".venv", "vvv", "env", ".env", "node_modules", "__pycache__",
#     ".git", "site-packages", "bin", "lib", "include", ".idea", ".vscode"
# }
# DEFAULT_GROQ_MODEL = "openai/gpt-oss-20b"
# DEFAULT_TIMEOUT = 120  # seconds


# def extract_code(llm_output: str) -> str:
#     """
#     Try to extract the first fenced code block. If none, return raw output trimmed.
#     """
#     if not isinstance(llm_output, str):
#         return ""
#     matches = re.findall(r"```(?:\w+)?\n(.*?)```", llm_output, re.DOTALL)
#     if matches:
#         return matches[0].strip()
#     # fallback: strip leading/trailing whitespace and return whole text
#     return llm_output.strip()


# def create_github_repo(token: str, repo_name: str, private: bool = True, description: str = "") -> bool:
#     """
#     Ensure a GitHub repo exists (create if needed). Returns True if repo exists/created.
#     """
#     url = "https://api.github.com/user/repos"
#     headers = {"Authorization": f"token {token}", "Accept": "application/vnd.github.v3+json"}
#     payload = {"name": repo_name, "private": private, "description": description, "auto_init": False}
#     try:
#         resp = requests.post(url, headers=headers, json=payload, timeout=30)
#         if resp.status_code in (201,):
#             return True
#         if resp.status_code == 422 and "already exists" in (resp.text or ""):
#             return True
#         logger.warning(f"[GitHub API] Failed to create repo: {resp.status_code} {resp.text}")
#         return False
#     except requests.RequestException:
#         logger.exception("Failed to call GitHub API")
#         return False


# class CodeBot:
#     def __init__(self, storage_dir="project_store", projects_dir="projects", groq_api_key=None):
#         self.storage_dir = storage_dir
#         self.projects_dir = projects_dir
#         self.project_path = None
#         self.project_name = None
#         self.state_file = os.path.join(storage_dir, "project_state.json")

#         # Defensive Groq API key handling (prefer explicit param, else env)
#         raw_key = groq_api_key if groq_api_key is not None else os.getenv("GROQ_API_KEY", "")
#         raw_key = "" if raw_key is None else str(raw_key).strip()
#         raw_key = raw_key.strip('"').strip("'")
#         self.groq_api_key = raw_key

#         self.state = {}
#         if not os.path.exists(self.storage_dir):
#             os.makedirs(self.storage_dir, exist_ok=True)
#         self._load_state()

#         # Optional GitHub config
#         self.github_token = os.getenv("GITHUB_TOKEN")
#         self.github_user = os.getenv("GITHUB_USERNAME")
#         self.github_repo_name = os.getenv("GITHUB_REPO_NAME")

#     # -- state persistence
#     def _load_state(self):
#         if os.path.exists(self.state_file):
#             try:
#                 with open(self.state_file, "r", encoding="utf-8") as f:
#                     self.state = json.load(f)
#             except Exception:
#                 logger.exception("Failed to read state file; starting with empty state")
#                 self.state = {}

#     def _save_state(self):
#         try:
#             with open(self.state_file, "w", encoding="utf-8") as f:
#                 json.dump(self.state, f, indent=2)
#         except Exception:
#             logger.exception("Failed to save state")

#     # -- project loading (safe)
#     def load_project(self, project_path):
#         """
#         Load project files into state. Skips excluded directories, binary files, and large files.
#         """
#         project_path = os.path.abspath(project_path)
#         if not os.path.exists(project_path):
#             raise FileNotFoundError(f"Project path does not exist: {project_path}")
#         self.project_path = project_path
#         self.project_name = os.path.basename(project_path.rstrip("/"))

#         for root, dirs, files in os.walk(project_path):
#             # Normalize path parts and skip excluded directories
#             parts = set(p.lower() for p in root.split(os.sep) if p)
#             if parts & EXCLUDE_DIRS:
#                 # prevent walking into excluded directories
#                 dirs[:] = []
#                 logger.info(f"Skipping excluded directory tree {root}")
#                 continue

#             for file in files:
#                 # quick skip for common binary/compiled file extensions
#                 if file.endswith(('.pyc', '.pyo', '.so', '.dll', '.dylib', '.exe', '.class')):
#                     logger.info(f"Skipping binary file {os.path.join(root, file)}")
#                     continue

#                 full_path = os.path.join(root, file)
#                 rel_path = os.path.relpath(full_path, project_path)

#                 try:
#                     # skip very large files (avoid hitting token limits)
#                     try:
#                         size = os.path.getsize(full_path)
#                     except Exception:
#                         size = 0
#                     if size > MAX_FILE_SIZE_BYTES:
#                         logger.info(f"Skipping large file {full_path} ({size} bytes)")
#                         continue

#                     # sample file bytes to detect encoding (treat as text only if encoding detected)
#                     with open(full_path, "rb") as f:
#                         raw = f.read(2048)
#                         result = chardet.detect(raw)
#                         encoding = result.get("encoding")
#                     if encoding:
#                         # attempt to read file as text to ensure it's not binary disguised as text
#                         with open(full_path, "r", encoding=encoding, errors="ignore") as fr:
#                             fr.read()
#                         self.state.setdefault(self.project_name, {})
#                         self.state[self.project_name].setdefault(rel_path, {"functions": []})
#                     else:
#                         logger.info(f"Skipping binary file {full_path}")
#                 except Exception as e:
#                     logger.warning(f"Skipping {full_path}: {e}")

#         # Initialize Git repo if not exists (after scanning)
#         try:
#             if not os.path.exists(os.path.join(self.project_path, ".git")):
#                 Repo.init(self.project_path)
#         except Exception:
#             logger.exception("Failed to init git repo (non-fatal)")

#         self._save_state()
#         logger.info(f"Project '{self.project_name}' loaded successfully!")
#         return {"project": self.project_name, "files": list(self.state.get(self.project_name, {}).keys())}

#     # -- public fix flow (non-interactive)
#     def smart_fix_bug(self, bug_description: str, auto_apply: bool = True, top_n: int = 3, auto_trim: bool = True):
#         """
#         Find relevant files and attempt fixes.
#         - auto_apply: if True, write & commit changes when verification passes.
#         - auto_trim: allow get_groq_fix to trim large files.
#         """
#         if not self.project_path:
#             raise RuntimeError("No project loaded. Please call load_project first.")

#         logger.info("Analyzing project files to locate the bug...")
#         relevant_files = find_relevant_files(self.project_path, bug_description)
#         if not relevant_files:
#             return {"status": "no_relevant_files", "details": []}

#         bug_types = classify_bug_type(bug_description)
#         most_likely_type = max(bug_types.items(), key=lambda x: x[1])[0]
#         logger.info(f"Bug appears to be {most_likely_type}-related")

#         results = []
#         for file_path, score in relevant_files[:top_n]:
#             rel_path = os.path.relpath(file_path, self.project_path)
#             logger.info(f"Analyzing {rel_path} (score: {score:.2f})")
#             try:
#                 res = self._fix_file(file_path, bug_description, apply_changes=auto_apply, auto_trim=auto_trim)
#                 if isinstance(res, dict):
#                     res.setdefault("file", rel_path)
#                     res.setdefault("score", score)
#                 else:
#                     res = {"file": rel_path, "score": score, "applied": False, "reason": "invalid_result"}
#                 results.append(res)
#             except Exception as e:
#                 logger.exception("Error while fixing file")
#                 results.append({"file": rel_path, "error": str(e), "applied": False})
#         self._save_state()
#         return {"status": "done", "bug_type": most_likely_type, "results": results}

#     def _fix_file(self, file_path: str, prompt: str, apply_changes: bool = True, auto_trim: bool = True) -> dict:
#         """
#         Fix a single file. Returns details including `sent_snippet` (what was sent to the LLM).
#         """
#         if not os.path.exists(file_path):
#             return {"applied": False, "reason": "file_not_found", "sent_snippet": ""}

#         # Prevent operating on excluded directories just in case
#         parts = set(p.lower() for p in file_path.split(os.sep) if p)
#         if parts & EXCLUDE_DIRS:
#             logger.info(f"Skipping file in excluded path: {file_path}")
#             return {"applied": False, "reason": "excluded_path", "sent_snippet": ""}

#         code = read_file(file_path)

#         # Call LLM with error handling. get_groq_fix returns (model_output, sent_snippet)
#         try:
#             fixed_code_raw, sent_snippet = self.get_groq_fix(code, file_path, prompt, auto_trim=auto_trim)
#         except Exception as e:
#             logger.exception("LLM/HTTP error when requesting fix")
#             return {
#                 "applied": False,
#                 "reason": "llm_error",
#                 "error": str(e),
#                 "diff": [],
#                 "sent_snippet": ""
#             }

#         if not fixed_code_raw or not isinstance(fixed_code_raw, str):
#             logger.warning("get_groq_fix returned empty or non-string response; treating as no changes")
#             return {"applied": False, "reason": "no_changes", "diff": [], "sent_snippet": sent_snippet or ""}

#         fixed_code_clean = extract_code(fixed_code_raw)

#         code_lines = code.splitlines()
#         fixed_lines = fixed_code_clean.splitlines()
#         diff = list(difflib.unified_diff(code_lines, fixed_lines, lineterm=''))
#         changes = [line for line in diff if line.startswith('+') or line.startswith('-')]

#         if not changes:
#             return {"applied": False, "reason": "no_changes", "diff": diff, "sent_snippet": sent_snippet or ""}

#         if not apply_changes:
#             return {"applied": False, "reason": "apply_changes_false", "diff": diff, "sent_snippet": sent_snippet or ""}

#         # write new file (safely)
#         try:
#             write_file(file_path, fixed_code_clean)
#         except Exception:
#             logger.exception("Failed to write fixed file")
#             return {"applied": False, "reason": "write_failed", "diff": diff, "sent_snippet": sent_snippet or ""}

#         # verify
#         file_type = get_file_type(file_path)
#         verification_passed = True
#         verification_error = ""
#         try:
#             if file_type == 'typescript':
#                 verification_passed, verification_error = verify_typescript(file_path)
#             elif file_type == 'json':
#                 verification_passed, verification_error = verify_json(file_path)
#             elif file_path.endswith('.py'):
#                 verification_passed = verify_code(file_path)
#         except Exception:
#             logger.exception("Error during verification; marking as failed")
#             verification_passed = False
#             verification_error = "verification_exception"

#         # commit only if verification passed
#         if verification_passed:
#             try:
#                 self.commit_changes(file_path, prompt)
#             except Exception:
#                 logger.exception("Commit failed (non-fatal)")
#         else:
#             logger.warning(f"Verification failed for {file_path}: {verification_error}")

#         # update state metadata
#         proj = self.project_name
#         if proj:
#             rel = os.path.relpath(file_path, self.project_path)
#             self.state.setdefault(proj, {})
#             self.state[proj].setdefault(rel, {"functions": []})

#         return {
#             "applied": True,
#             "verification_passed": verification_passed,
#             "verification_error": verification_error,
#             "diff": diff,
#             "sent_snippet": sent_snippet or ""
#         }

#     def fix_bug(self, func_name_or_file, prompt):
#         """
#         Backwards-compatible single-file fix helper.
#         """
#         target = None
#         for proj, files in self.state.items():
#             for k in files:
#                 if func_name_or_file in k:
#                     target = os.path.join(self.project_path, k)
#                     break
#             if target:
#                 break
#         if not target:
#             target = func_name_or_file
#         if not os.path.exists(target):
#             raise FileNotFoundError(f"File {target} not found.")
#         return self._fix_file(target, prompt, apply_changes=True)

#     # ---- Robust Groq call with trimming and tool-guard
#     def get_groq_fix(self, code, file_path, prompt, auto_trim: bool = True):
#         """
#         Return (model_content, sent_snippet). If auto_trim=True, will retry with trimmed code
#         candidates when receiving 413 (Request Too Large). Uses a strict system message to
#         prevent tool usage and retries with a simpler prompt if the model attempts tool calls.
#         """
#         key = (self.groq_api_key or "").strip().strip('"').strip("'")
#         if not key:
#             logger.warning("GROQ_API_KEY not set — returning original code (no-op).")
#             return code, code

#         url = "https://api.groq.com/openai/v1/chat/completions"
#         headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}

#         def build_messages(code_text: str, simple: bool = False):
#             # Very strict system message to prevent tool usage
#             system = (
#                 "You are a code-fixing assistant. DO NOT call or invoke any external tools, plugins, "
#                 "or actions. DO NOT output anything other than a single fenced code block containing "
#                 "the full corrected source file. If you cannot fix the bug, return the original file "
#                 "content inside the same single fenced code block. No explanations, no metadata."
#             )
#             if simple:
#                 user_content = (
#                     f"Fix the bug described below. Return ONLY a single fenced code block with the full file.\n\n"
#                     f"Bug:\n{prompt}\n\nCode:\n{code_text}"
#                 )
#             else:
#                 file_type = get_file_type(file_path)
#                 language = "TypeScript" if file_type == "typescript" else "JSON" if file_type == "json" else "Python"
#                 user_content = (
#                     f"You are a code-fixing assistant for {language}.\n"
#                     f"Task: Fix the bug in the following file: {file_path}\n\n"
#                     f"Code:\n{code_text}\n\n"
#                     f"Fix requirement:\n{prompt}\n\n"
#                     "Return ONLY a single fenced code block containing the full fixed file. No explanation."
#                 )
#             return [{"role": "system", "content": system}, {"role": "user", "content": user_content}]

#         def call_groq(messages):
#             payload = {"model": DEFAULT_GROQ_MODEL, "messages": messages}
#             try:
#                 resp = requests.post(url, headers=headers, json=payload, timeout=DEFAULT_TIMEOUT)
#                 return resp
#             except requests.exceptions.RequestException as e:
#                 logger.exception("Network error when calling Groq API")
#                 raise RuntimeError(f"Network error calling Groq API: {e}")

#         # helper: extract relevant hunks using prompt keywords
#         def extract_relevant_hunks(source_code: str, keywords: list, max_chars: int):
#             if not keywords:
#                 return ""
#             lines = source_code.splitlines()
#             matched_indices = []
#             lower_keywords = [k.lower() for k in keywords if k]
#             for i, line in enumerate(lines):
#                 low = line.lower()
#                 if any(kw in low for kw in lower_keywords):
#                     matched_indices.append(i)
#             context = 6
#             ranges = []
#             for idx in matched_indices:
#                 start = max(0, idx - context)
#                 end = min(len(lines) - 1, idx + context)
#                 ranges.append((start, end))
#             if not ranges:
#                 return ""
#             ranges.sort()
#             merged = []
#             cur_s, cur_e = ranges[0]
#             for s, e in ranges[1:]:
#                 if s <= cur_e + 1:
#                     cur_e = max(cur_e, e)
#                 else:
#                     merged.append((cur_s, cur_e))
#                     cur_s, cur_e = s, e
#             merged.append((cur_s, cur_e))
#             collected = []
#             total = 0
#             for s, e in merged:
#                 block = "\n".join(lines[s:e + 1])
#                 if total + len(block) > max_chars:
#                     remaining = max_chars - total
#                     if remaining <= 0:
#                         break
#                     collected.append(block[:remaining])
#                     total += remaining
#                     break
#                 collected.append(block)
#                 total += len(block)
#             return "\n\n# ---snip---\n\n".join(collected)

#         # Build candidate code variants
#         prompt_keywords = list({w.strip() for w in re.findall(r'\w+', prompt) if len(w) > 2})[:40]
#         candidates = [code]
#         if auto_trim:
#             candidates.append(extract_relevant_hunks(code, prompt_keywords, max_chars=28000))
#             def head_tail_variant():
#                 n = 20000
#                 if len(code) <= n:
#                     return code
#                 head = code[: n // 2]
#                 tail = code[- n // 2 :]
#                 return head + "\n\n# ---snip---\n\n" + tail
#             candidates.append(head_tail_variant())

#         last_exception = None
#         for candidate_code in candidates:
#             if not candidate_code:
#                 continue

#             # try normal message first
#             messages = build_messages(candidate_code, simple=False)
#             resp = call_groq(messages)
#             logger.debug("Groq status: %s", getattr(resp, "status_code", None))
#             logger.debug("Groq body prefix: %s", (resp.text[:1000] if hasattr(resp, "text") else ""))

#             # If tool_use_failed (model attempted to call a tool), retry once with simpler prompt
#             body_text = resp.text or ""
#             if resp.status_code == 400 and "tool_use_failed" in body_text:
#                 logger.warning("Groq tool_use_failed on first try — retrying with a simpler prompt")
#                 messages = build_messages(candidate_code, simple=True)
#                 resp = call_groq(messages)
#                 logger.debug("Groq retry status: %s", getattr(resp, "status_code", None))
#                 logger.debug("Groq retry body prefix: %s", (resp.text[:1000] if hasattr(resp, "text") else ""))

#             # handle too-large
#             if resp.status_code == 413:
#                 logger.warning("Groq returned 413 Request Too Large; trying next candidate (auto_trim=%s)", auto_trim)
#                 last_exception = RuntimeError(f"Groq API HTTP 413: {resp.text}")
#                 continue

#             # handle other HTTP errors
#             try:
#                 resp.raise_for_status()
#             except requests.HTTPError:
#                 body = ""
#                 try:
#                     body = resp.text
#                 except Exception:
#                     body = str(resp.status_code)
#                 logger.error("Groq API HTTP error %s: %s", resp.status_code, (body or "")[:2000])
#                 last_exception = RuntimeError(f"Groq API HTTP {resp.status_code}: {body}")
#                 # If it was a tool_use_failed and we already retried, try next candidate
#                 if resp.status_code == 400 and "tool_use_failed" in (body or ""):
#                     continue
#                 break

#             # parse response JSON and extract content
#             try:
#                 j = resp.json()
#             except Exception as e:
#                 logger.exception("Failed to parse Groq JSON response")
#                 last_exception = RuntimeError(f"Invalid JSON in Groq response: {e}")
#                 break

#             try:
#                 content = j["choices"][0]["message"]["content"]
#                 # Return both the model output and the snippet we sent (candidate_code)
#                 return content, candidate_code
#             except Exception:
#                 logger.exception("Unexpected Groq response format")
#                 last_exception = RuntimeError("Unexpected Groq response format: " + str(j)[:1000])
#                 break

#         # all candidates failed
#         if last_exception:
#             raise last_exception
#         raise RuntimeError("Groq request failed for unknown reasons")

#     # -- safer commit: only add the changed file
#     def commit_changes(self, file_path, message):
#         """
#         Stage & commit only the modified file (relative to the repo root), then push to GitHub if configured.
#         """
#         repo_path = os.path.dirname(file_path)
#         while repo_path and not os.path.exists(os.path.join(repo_path, ".git")):
#             parent = os.path.dirname(repo_path)
#             if parent == repo_path:
#                 break
#             repo_path = parent

#         if not os.path.exists(os.path.join(repo_path, ".git")):
#             logger.info("No git repository found; skipping commit/push.")
#             return

#         repo = Repo(repo_path)
#         rel_path = os.path.relpath(file_path, repo_path)
#         try:
#             # stage only the single file
#             repo.index.add([rel_path])

#             # ensure main branch exists / checkout
#             try:
#                 repo.git.rev_parse("--verify", "main")
#                 repo.git.checkout("main")
#             except GitCommandError:
#                 try:
#                     repo.git.branch("-M", "main")
#                 except GitCommandError:
#                     pass

#             # commit only if there are changes to commit
#             # repo.index.diff("HEAD") compares index to HEAD; if HEAD missing, commit untracked
#             has_changes = False
#             try:
#                 if repo.head.is_valid():
#                     has_changes = bool(repo.index.diff("HEAD")) or (rel_path in repo.untracked_files)
#                 else:
#                     has_changes = True
#             except Exception:
#                 # fallback: attempt to commit; check logs
#                 has_changes = True

#             if has_changes:
#                 repo.index.commit(f"CodeBot fix: {message} in {rel_path}")
#                 logger.info(f"Local commit created for {file_path}")
#             else:
#                 logger.info(f"No changes to commit for {file_path}")
#         except Exception:
#             logger.exception("Failed to create local commit")
#             return

#         # push to GitHub if credentials available
#         if not self.github_token or not self.github_user:
#             logger.info("GITHUB_TOKEN or GITHUB_USERNAME not set — skipping push to GitHub.")
#             return

#         repo_name = self.github_repo_name if self.github_repo_name else os.path.basename(repo_path)
#         created = create_github_repo(self.github_token, repo_name, private=True, description=f"Repo for {repo_name} created by CodeBot")
#         if not created:
#             logger.warning("Could not ensure remote GitHub repository exists. Skipping push.")
#             return

#         remote_url = f"https://{self.github_token}@github.com/{self.github_user}/{repo_name}.git"
#         try:
#             # ensure remote origin configured properly
#             try:
#                 origin = repo.remote("origin")
#             except Exception:
#                 origin = None
#             if origin is None or getattr(origin, "url", None) != remote_url:
#                 try:
#                     if origin:
#                         repo.delete_remote("origin")
#                 except Exception:
#                     pass
#                 try:
#                     repo.create_remote("origin", remote_url)
#                 except Exception:
#                     logger.exception("Failed to create remote origin")
#                     return
#         except (ValueError, GitCommandError):
#             try:
#                 repo.create_remote("origin", remote_url)
#             except Exception:
#                 logger.exception("Failed to create remote origin")
#                 return

#         try:
#             repo.git.push("--set-upstream", "origin", "main")
#             logger.info(f"Pushed changes to https://github.com/{self.github_user}/{repo_name}")
#         except GitCommandError:
#             logger.exception("Failed to push to remote")


#----------------------------------------------------------------- above is the complete content of bot_core.py -----------------------------------------------------------------

# chatbot/services/bot_core.py
import os
import difflib
import json
import requests
import re
import shutil
import chardet
import logging
import time
import random
from git import Repo, GitCommandError
from .utils import read_file, write_file, verify_code
from .frontend_utils import verify_typescript, verify_json, get_file_type
from .code_analyzer import find_relevant_files, classify_bug_type

logger = logging.getLogger(__name__)
if not logger.handlers:
    logging.basicConfig(level=logging.INFO)

# Config
MAX_FILE_SIZE_BYTES = 500 * 1024  # skip files larger than 500 KB
EXCLUDE_DIRS = {
    "venv", ".venv", "vvv", "env", ".env", "node_modules", "__pycache__",
    ".git", "site-packages", "bin", "lib", "include", ".idea", ".vscode"
}
DEFAULT_GROQ_MODEL = "openai/gpt-oss-20b"
DEFAULT_TIMEOUT = 120  # seconds

# Chunking config
CHUNK_MIN_LINES = 8          # minimum lines for a chunk to be meaningful
CHUNK_CONTEXT_LINES = 4      # lines of context to include above/below chunk
CHUNK_MAX_CHARS = 16000      # max characters to send per chunk (conservative)
CHUNK_TRIGGER_LINES = 200    # if file has more lines than this, prefer chunking


def extract_code(llm_output: str) -> str:
    if not isinstance(llm_output, str):
        return ""
    matches = re.findall(r"```(?:\w+)?\n(.*?)```", llm_output, re.DOTALL)
    if matches:
        return matches[0].strip()
    return llm_output.strip()


def create_github_repo(token: str, repo_name: str, private: bool = True, description: str = "") -> bool:
    url = "https://api.github.com/user/repos"
    headers = {"Authorization": f"token {token}", "Accept": "application/vnd.github.v3+json"}
    payload = {"name": repo_name, "private": private, "description": description, "auto_init": False}
    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=30)
        if resp.status_code in (201,):
            return True
        if resp.status_code == 422 and "already exists" in (resp.text or ""):
            return True
        logger.warning(f"[GitHub API] Failed to create repo: {resp.status_code} {resp.text}")
        return False
    except requests.RequestException:
        logger.exception("Failed to call GitHub API")
        return False


class CodeBot:
    def __init__(self, storage_dir="project_store", projects_dir="projects", groq_api_key=None):
        self.storage_dir = storage_dir
        self.projects_dir = projects_dir
        self.project_path = None
        self.project_name = None
        self.state_file = os.path.join(storage_dir, "project_state.json")

        raw_key = groq_api_key if groq_api_key is not None else os.getenv("GROQ_API_KEY", "")
        raw_key = "" if raw_key is None else str(raw_key).strip()
        raw_key = raw_key.strip('"').strip("'")
        self.groq_api_key = raw_key

        self.state = {}
        if not os.path.exists(self.storage_dir):
            os.makedirs(self.storage_dir, exist_ok=True)
        self._load_state()

        self.github_token = os.getenv("GITHUB_TOKEN")
        self.github_user = os.getenv("GITHUB_USERNAME")
        self.github_repo_name = os.getenv("GITHUB_REPO_NAME")

    def _load_state(self):
        if os.path.exists(self.state_file):
            try:
                with open(self.state_file, "r", encoding="utf-8") as f:
                    self.state = json.load(f)
            except Exception:
                logger.exception("Failed to read state file; starting with empty state")
                self.state = {}

    def _save_state(self):
        try:
            with open(self.state_file, "w", encoding="utf-8") as f:
                json.dump(self.state, f, indent=2)
        except Exception:
            logger.exception("Failed to save state")

    def load_project(self, project_path):
        project_path = os.path.abspath(project_path)
        if not os.path.exists(project_path):
            raise FileNotFoundError(f"Project path does not exist: {project_path}")
        self.project_path = project_path
        self.project_name = os.path.basename(project_path.rstrip("/"))

        for root, dirs, files in os.walk(project_path):
            parts = set(p.lower() for p in root.split(os.sep) if p)
            if parts & EXCLUDE_DIRS:
                dirs[:] = []
                logger.info(f"Skipping excluded directory tree {root}")
                continue

            for file in files:
                if file.endswith(('.pyc', '.pyo', '.so', '.dll', '.dylib', '.exe', '.class')):
                    logger.info(f"Skipping binary file {os.path.join(root, file)}")
                    continue

                full_path = os.path.join(root, file)
                rel_path = os.path.relpath(full_path, project_path)
                try:
                    try:
                        size = os.path.getsize(full_path)
                    except Exception:
                        size = 0
                    if size > MAX_FILE_SIZE_BYTES:
                        logger.info(f"Skipping large file {full_path} ({size} bytes)")
                        continue

                    with open(full_path, "rb") as f:
                        raw = f.read(2048)
                        result = chardet.detect(raw)
                        encoding = result.get("encoding")
                    if encoding:
                        with open(full_path, "r", encoding=encoding, errors="ignore") as fr:
                            fr.read()
                        self.state.setdefault(self.project_name, {})
                        self.state[self.project_name].setdefault(rel_path, {"functions": []})
                    else:
                        logger.info(f"Skipping binary file {full_path}")
                except Exception as e:
                    logger.warning(f"Skipping {full_path}: {e}")

        try:
            if not os.path.exists(os.path.join(self.project_path, ".git")):
                Repo.init(self.project_path)
        except Exception:
            logger.exception("Failed to init git repo (non-fatal)")

        self._save_state()
        logger.info(f"Project '{self.project_name}' loaded successfully!")
        return {"project": self.project_name, "files": list(self.state.get(self.project_name, {}).keys())}

    def smart_fix_bug(self, bug_description: str, auto_apply: bool = True, top_n: int = 1, auto_trim: bool = True):
        if not self.project_path:
            raise RuntimeError("No project loaded. Please call load_project first.")

        logger.info("Analyzing project files to locate the bug...")
        relevant_files = find_relevant_files(self.project_path, bug_description)
        if not relevant_files:
            return {"status": "no_relevant_files", "details": []}

        bug_types = classify_bug_type(bug_description)
        most_likely_type = max(bug_types.items(), key=lambda x: x[1])[0]
        logger.info(f"Bug appears to be {most_likely_type}-related")

        logger.info(f"Attempting fixes on top {top_n} file(s).")
        results = []
        for file_path, score in relevant_files[:top_n]:
            rel_path = os.path.relpath(file_path, self.project_path)
            logger.info(f"Analyzing {rel_path} (score: {score:.2f})")
            try:
                res = self._fix_file(file_path, bug_description, apply_changes=auto_apply, auto_trim=auto_trim)
                if isinstance(res, dict):
                    res.setdefault("file", rel_path)
                    res.setdefault("score", score)
                else:
                    res = {"file": rel_path, "score": score, "applied": False, "reason": "invalid_result"}
                results.append(res)
            except Exception as e:
                logger.exception("Error while fixing file")
                results.append({"file": rel_path, "error": str(e), "applied": False})
        self._save_state()
        return {"status": "done", "bug_type": most_likely_type, "results": results}

    def _fix_file(self, file_path: str, prompt: str, apply_changes: bool = True, auto_trim: bool = True) -> dict:
        if not os.path.exists(file_path):
            return {"applied": False, "reason": "file_not_found", "sent_snippet": ""}

        parts = set(p.lower() for p in file_path.split(os.sep) if p)
        if parts & EXCLUDE_DIRS:
            logger.info(f"Skipping file in excluded path: {file_path}")
            return {"applied": False, "reason": "excluded_path", "sent_snippet": ""}

        code = read_file(file_path)
        # If file is large or long, attempt chunked fixes
        lines = code.splitlines()
        use_chunking = len(lines) > CHUNK_TRIGGER_LINES or len(code) > CHUNK_MAX_CHARS

        sent_snippet_accum = []
        combined_diff = []
        applied_any = False
        verification_overall = True
        verification_errors = []

        if use_chunking and (file_path.endswith('.py') or file_path.endswith('.ts') or file_path.endswith('.tsx') or file_path.endswith('.js') or file_path.endswith('.jsx') or file_path.endswith('.json')):
            logger.info("Attempting chunked fix for large file: %s", file_path)
            try:
                chunks = self.split_into_chunks(code, file_path)
                if not chunks:
                    logger.info("No chunks found, falling back to normal single-request flow")
                    fixed_code_raw, sent_snippet = self.get_groq_fix(code, file_path, prompt, auto_trim=auto_trim)
                    sent_snippet_accum.append(sent_snippet)
                    fixed_code = extract_code(fixed_code_raw)
                else:
                    # For each chunk, request fix and apply locally
                    fixed_code = code
                    offset = 0
                    chunk_responses = []
                    for idx, ch in enumerate(chunks):
                        chunk_text = ch['text']
                        # small safety: skip tiny chunks
                        if len(chunk_text.splitlines()) < CHUNK_MIN_LINES:
                            logger.info("Skipping small chunk %d (too few lines)", idx)
                            continue
                        chunk_prompt = f"{prompt}\n\nFocus on this code chunk. Return only the fixed chunk (no surrounding text)."
                        try:
                            model_out, sent_snippet = self.get_groq_fix(chunk_text, file_path, chunk_prompt, auto_trim=False)
                        except Exception as e:
                            logger.exception("LLM error while fixing chunk %d", idx)
                            chunk_responses.append({'idx': idx, 'changed': False, 'error': str(e), 'sent_snippet': ''})
                            continue

                        fixed_chunk = extract_code(model_out)
                        sent_snippet_accum.append(sent_snippet or chunk_text)
                        # Compare and replace in the combined file
                        if fixed_chunk.strip() == chunk_text.strip():
                            chunk_responses.append({'idx': idx, 'changed': False, 'sent_snippet': sent_snippet or ''})
                            continue
                        # replace chunk in file by character indices (safer than line diffs)
                        s_i, e_i = ch['start_char'], ch['end_char']
                        fixed_code = fixed_code[:s_i] + fixed_chunk + fixed_code[e_i:]
                        delta = len(fixed_chunk) - (e_i - s_i)
                        # update subsequent chunk indices
                        for j in range(idx + 1, len(chunks)):
                            chunks[j]['start_char'] += delta
                            chunks[j]['end_char'] += delta
                        chunk_responses.append({'idx': idx, 'changed': True, 'sent_snippet': sent_snippet or ''})
                        applied_any = True

                    # after applying chunks, we'll have a full fixed_code
                    # set fixed_code_raw for diffing
                    fixed_code_raw = fixed_code
            except Exception:
                logger.exception("Chunking flow failed; falling back to single-request")
                fixed_code_raw, sent_snippet = self.get_groq_fix(code, file_path, prompt, auto_trim=auto_trim)
                sent_snippet_accum.append(sent_snippet)
                fixed_code = extract_code(fixed_code_raw)
        else:
            # single request (normal flow)
            try:
                fixed_code_raw, sent_snippet = self.get_groq_fix(code, file_path, prompt, auto_trim=auto_trim)
                sent_snippet_accum.append(sent_snippet)
                fixed_code = extract_code(fixed_code_raw)
            except Exception as e:
                logger.exception("LLM/HTTP error when requesting fix")
                return {
                    "applied": False,
                    "reason": "llm_error",
                    "error": str(e),
                    "diff": [],
                    "sent_snippet": ""
                }

        # compute diff
        code_lines = code.splitlines()
        fixed_lines = fixed_code.splitlines()
        diff = list(difflib.unified_diff(code_lines, fixed_lines, lineterm=''))
        changes = [line for line in diff if line.startswith('+') or line.startswith('-')]

        if not changes:
            return {"applied": False, "reason": "no_changes", "diff": diff, "sent_snippet": "\n\n---\n\n".join(sent_snippet_accum)}

        if not apply_changes:
            return {"applied": False, "reason": "apply_changes_false", "diff": diff, "sent_snippet": "\n\n---\n\n".join(sent_snippet_accum)}

        # write file
        try:
            write_file(file_path, fixed_code)
        except Exception:
            logger.exception("Failed to write fixed file")
            return {"applied": False, "reason": "write_failed", "diff": diff, "sent_snippet": "\n\n---\n\n".join(sent_snippet_accum)}

        # verification
        file_type = get_file_type(file_path)
        verification_passed = True
        verification_error = ""
        try:
            if file_type == 'typescript':
                verification_passed, verification_error = verify_typescript(file_path)
            elif file_type == 'json':
                verification_passed, verification_error = verify_json(file_path)
            elif file_path.endswith('.py'):
                verification_passed = verify_code(file_path)
        except Exception:
            logger.exception("Error during verification; marking as failed")
            verification_passed = False
            verification_error = "verification_exception"

        if verification_passed:
            try:
                self.commit_changes(file_path, prompt)
            except Exception:
                logger.exception("Commit failed (non-fatal)")
        else:
            logger.warning(f"Verification failed for {file_path}: {verification_error}")

        proj = self.project_name
        if proj:
            rel = os.path.relpath(file_path, self.project_path)
            self.state.setdefault(proj, {})
            self.state[proj].setdefault(rel, {"functions": []})

        return {
            "applied": True,
            "verification_passed": verification_passed,
            "verification_error": verification_error,
            "diff": diff,
            "sent_snippet": "\n\n---\n\n".join(sent_snippet_accum)
        }

    def split_into_chunks(self, source_code: str, file_path: str):
        """
        Heuristic chunker:
        - For Python: split on top-level 'def ' and 'class ' lines (indent 0)
        - For TypeScript/JS: split on top-level 'function' and 'export function' and 'const X = (' or 'export const'
        - Returns list of {'start_char', 'end_char', 'text'} sorted by start_char
        """
        # normalize line endings and capture line offsets
        text = source_code
        lines = text.splitlines(True)  # keepends
        offsets = []
        pos = 0
        for ln in lines:
            offsets.append(pos)
            pos += len(ln)
        total_lines = len(lines)

        def char_range_for_lines(sline, eline):
            if sline < 0: sline = 0
            if eline >= total_lines: eline = total_lines - 1
            start = offsets[sline]
            end = offsets[eline] + len(lines[eline])
            return start, end

        file_type = get_file_type(file_path)
        chunks = []

        if file_type == 'python' or file_path.endswith('.py'):
            # find top-level defs/classes (no leading indentation)
            pattern = re.compile(r'^(def |class )', re.MULTILINE)
            # iterate lines and detect indices with no leading whitespace
            candidate_lines = []
            for i, ln in enumerate(lines):
                if ln.lstrip() != ln and ln.startswith(' '):  # indented
                    continue
                if pattern.match(ln):
                    candidate_lines.append(i)
            if not candidate_lines:
                return []  # nothing to chunk
            # build ranges: from each candidate to before next candidate
            for idx, start_line in enumerate(candidate_lines):
                end_line = candidate_lines[idx + 1] - 1 if idx + 1 < len(candidate_lines) else total_lines - 1
                # expand context
                s = max(0, start_line - CHUNK_CONTEXT_LINES)
                e = min(total_lines - 1, end_line + CHUNK_CONTEXT_LINES)
                start_char, end_char = char_range_for_lines(s, e)
                text_chunk = text[start_char:end_char]
                if len(text_chunk.splitlines()) >= CHUNK_MIN_LINES and len(text_chunk) <= CHUNK_MAX_CHARS:
                    chunks.append({'start_char': start_char, 'end_char': end_char, 'text': text_chunk})
            return chunks

        elif file_type == 'typescript' or file_path.endswith(('.ts', '.tsx', '.js', '.jsx')):
            # heuristic: split on export function / function / export const <name> = ( or const <name> = (
            pattern_lines = []
            for i, ln in enumerate(lines):
                lnstr = ln.strip()
                if lnstr.startswith('export function') or lnstr.startswith('function ') or lnstr.startswith('export const') or re.match(r'^(const|let|var) \w+\s*=\s*\(?', lnstr):
                    pattern_lines.append(i)
            if not pattern_lines:
                return []
            for idx, start_line in enumerate(pattern_lines):
                end_line = pattern_lines[idx + 1] - 1 if idx + 1 < len(pattern_lines) else total_lines - 1
                s = max(0, start_line - CHUNK_CONTEXT_LINES)
                e = min(total_lines - 1, end_line + CHUNK_CONTEXT_LINES)
                start_char, end_char = char_range_for_lines(s, e)
                text_chunk = text[start_char:end_char]
                if len(text_chunk.splitlines()) >= CHUNK_MIN_LINES and len(text_chunk) <= CHUNK_MAX_CHARS:
                    chunks.append({'start_char': start_char, 'end_char': end_char, 'text': text_chunk})
            return chunks

        elif file_path.endswith('.json'):
            # for JSON: do not chunk (likely small); return empty so caller will do normal trim
            return []

        else:
            return []

    def fix_bug(self, func_name_or_file, prompt):
        target = None
        for proj, files in self.state.items():
            for k in files:
                if func_name_or_file in k:
                    target = os.path.join(self.project_path, k)
                    break
            if target:
                break
        if not target:
            target = func_name_or_file
        if not os.path.exists(target):
            raise FileNotFoundError(f"File {target} not found.")
        return self._fix_file(target, prompt, apply_changes=True)

    def post_with_retries(self, url, headers, payload, timeout, max_attempts=6, initial_backoff=1.0):
        attempt = 0
        last_resp = None
        last_exc = None
        while attempt < max_attempts:
            attempt += 1
            try:
                resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
            except requests.RequestException as e:
                last_exc = e
                base = initial_backoff * (2 ** (attempt - 1))
                jitter = random.uniform(0, base * 0.2)
                wait = base + jitter
                logger.warning("Network error on attempt %d/%d: %s — waiting %.2fs", attempt, max_attempts, e, wait)
                time.sleep(wait)
                continue

            last_resp = resp

            if resp.status_code < 400:
                return resp

            if resp.status_code == 429:
                retry_after = None
                if 'Retry-After' in resp.headers:
                    try:
                        retry_after = float(resp.headers['Retry-After'])
                    except Exception:
                        retry_after = None
                if retry_after is None:
                    try:
                        m = re.search(r"try again in ([0-9]+(?:\.[0-9]+)?)s", resp.text or "")
                        if m:
                            retry_after = float(m.group(1))
                    except Exception:
                        retry_after = None

                if retry_after is None:
                    base = initial_backoff * (2 ** (attempt - 1))
                    jitter = random.uniform(0, base * 0.2)
                    wait = base + jitter
                else:
                    wait = max(retry_after, 0.5)

                logger.warning("Received 429 from Groq (attempt %d/%d). Waiting %.2fs before retry", attempt, max_attempts, wait)
                time.sleep(wait)
                continue

            if resp.status_code in (500, 502, 503, 504):
                base = initial_backoff * (2 ** (attempt - 1))
                jitter = random.uniform(0, base * 0.2)
                wait = base + jitter
                logger.warning("Server error %d on attempt %d/%d — waiting %.2fs", resp.status_code, attempt, max_attempts, wait)
                time.sleep(wait)
                continue

            try:
                resp.raise_for_status()
            except requests.HTTPError:
                body = resp.text if hasattr(resp, "text") else ""
                raise RuntimeError(f"Groq API HTTP {resp.status_code}: {body}")

        if last_resp is not None:
            body = last_resp.text if hasattr(last_resp, "text") else ""
            raise RuntimeError(f"Groq API HTTP {last_resp.status_code}: {body}")
        raise RuntimeError(f"Network error after {max_attempts} attempts: {last_exc}")

    def get_groq_fix(self, code, file_path, prompt, auto_trim: bool = True):
        key = (self.groq_api_key or "").strip().strip('"').strip("'")
        if not key:
            logger.warning("GROQ_API_KEY not set — returning original code (no-op).")
            return code, code

        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}

        def build_messages(code_text: str, simple: bool = False):
            system = (
                "You are a code-fixing assistant. DO NOT call or invoke any external tools, plugins, "
                "or actions. DO NOT output anything other than a single fenced code block containing "
                "the full corrected source file or the corrected chunk as instructed. If you cannot fix the bug, return the original content inside the same single fenced code block. No explanations, no metadata."
            )
            if simple:
                user_content = (
                    f"Fix the bug described below. Return ONLY a single fenced code block with the full file or the chunk provided.\n\n"
                    f"Bug:\n{prompt}\n\nCode:\n{code_text}"
                )
            else:
                file_type = get_file_type(file_path)
                language = "TypeScript" if file_type == "typescript" else "JSON" if file_type == "json" else "Python"
                user_content = (
                    f"You are a code-fixing assistant for {language}.\n"
                    f"Task: Fix the bug in the following file or chunk: {file_path}\n\n"
                    f"Code:\n{code_text}\n\n"
                    f"Fix requirement:\n{prompt}\n\n"
                    "Return ONLY a single fenced code block containing the full fixed file or the fixed chunk. No explanation."
                )
            return [{"role": "system", "content": system}, {"role": "user", "content": user_content}]

        def extract_relevant_hunks(source_code: str, keywords: list, max_chars: int):
            if not keywords:
                return ""
            lines = source_code.splitlines()
            matched_indices = []
            lower_keywords = [k.lower() for k in keywords if k]
            for i, line in enumerate(lines):
                low = line.lower()
                if any(kw in low for kw in lower_keywords):
                    matched_indices.append(i)
            context = 6
            ranges = []
            for idx in matched_indices:
                start = max(0, idx - context)
                end = min(len(lines) - 1, idx + context)
                ranges.append((start, end))
            if not ranges:
                return ""
            ranges.sort()
            merged = []
            cur_s, cur_e = ranges[0]
            for s, e in ranges[1:]:
                if s <= cur_e + 1:
                    cur_e = max(cur_e, e)
                else:
                    merged.append((cur_s, cur_e))
                    cur_s, cur_e = s, e
            merged.append((cur_s, cur_e))
            collected = []
            total = 0
            for s, e in merged:
                block = "\n".join(lines[s:e + 1])
                if total + len(block) > max_chars:
                    remaining = max_chars - total
                    if remaining <= 0:
                        break
                    collected.append(block[:remaining])
                    total += remaining
                    break
                collected.append(block)
                total += len(block)
            return "\n\n# ---snip---\n\n".join(collected)

        prompt_keywords = list({w.strip() for w in re.findall(r'\w+', prompt) if len(w) > 2})[:40]
        candidates = [code]
        if auto_trim:
            candidates.append(extract_relevant_hunks(code, prompt_keywords, max_chars=28000))
            def head_tail_variant():
                n = 20000
                if len(code) <= n:
                    return code
                head = code[: n // 2]
                tail = code[- n // 2 :]
                return head + "\n\n# ---snip---\n\n" + tail
            candidates.append(head_tail_variant())

        last_exception = None
        for candidate_code in candidates:
            if not candidate_code:
                continue

            messages = build_messages(candidate_code, simple=False)
            payload = {"model": DEFAULT_GROQ_MODEL, "messages": messages}

            try:
                resp = self.post_with_retries(url, headers, payload, timeout=DEFAULT_TIMEOUT, max_attempts=6, initial_backoff=1.0)
            except Exception as e:
                logger.exception("Groq API call failed after retries")
                last_exception = e
                continue

            logger.debug("Groq response prefix: %s", (resp.text[:1000] if hasattr(resp, "text") else ""))

            body_text = resp.text or ""
            if resp.status_code == 400 and "tool_use_failed" in body_text:
                logger.warning("Groq tool_use_failed — retrying with simpler prompt")
                messages = build_messages(candidate_code, simple=True)
                payload = {"model": DEFAULT_GROQ_MODEL, "messages": messages}
                try:
                    resp = self.post_with_retries(url, headers, payload, timeout=DEFAULT_TIMEOUT, max_attempts=4, initial_backoff=0.5)
                except Exception as e:
                    logger.exception("Groq API retry failed after tool_use_failed")
                    last_exception = e
                    continue

            try:
                j = resp.json()
            except Exception as e:
                logger.exception("Failed to parse Groq JSON response")
                last_exception = RuntimeError(f"Invalid JSON in Groq response: {e}")
                continue

            try:
                content = j["choices"][0]["message"]["content"]
                return content, candidate_code
            except Exception:
                logger.exception("Unexpected Groq response format")
                last_exception = RuntimeError("Unexpected Groq response format: " + str(j)[:1000])
                continue

        if last_exception:
            raise last_exception
        raise RuntimeError("Groq request failed for unknown reasons")

    def commit_changes(self, file_path, message):
        repo_path = os.path.dirname(file_path)
        while repo_path and not os.path.exists(os.path.join(repo_path, ".git")):
            parent = os.path.dirname(repo_path)
            if parent == repo_path:
                break
            repo_path = parent

        if not os.path.exists(os.path.join(repo_path, ".git")):
            logger.info("No git repository found; skipping commit/push.")
            return

        repo = Repo(repo_path)
        rel_path = os.path.relpath(file_path, repo_path)
        try:
            repo.index.add([rel_path])
            try:
                repo.git.rev_parse("--verify", "main")
                repo.git.checkout("main")
            except GitCommandError:
                try:
                    repo.git.branch("-M", "main")
                except GitCommandError:
                    pass

            has_changes = False
            try:
                if repo.head.is_valid():
                    has_changes = bool(repo.index.diff("HEAD")) or (rel_path in repo.untracked_files)
                else:
                    has_changes = True
            except Exception:
                has_changes = True

            if has_changes:
                repo.index.commit(f"CodeBot fix: {message} in {rel_path}")
                logger.info(f"Local commit created for {file_path}")
            else:
                logger.info(f"No changes to commit for {file_path}")
        except Exception:
            logger.exception("Failed to create local commit")
            return

        if not self.github_token or not self.github_user:
            logger.info("GITHUB_TOKEN or GITHUB_USERNAME not set — skipping push to GitHub.")
            return

        repo_name = self.github_repo_name if self.github_repo_name else os.path.basename(repo_path)
        created = create_github_repo(self.github_token, repo_name, private=True, description=f"Repo for {repo_name} created by CodeBot")
        if not created:
            logger.warning("Could not ensure remote GitHub repository exists. Skipping push.")
            return

        remote_url = f"https://{self.github_token}@github.com/{self.github_user}/{repo_name}.git"
        try:
            try:
                origin = repo.remote("origin")
            except Exception:
                origin = None
            if origin is None or getattr(origin, "url", None) != remote_url:
                try:
                    if origin:
                        repo.delete_remote("origin")
                except Exception:
                    pass
                try:
                    repo.create_remote("origin", remote_url)
                except Exception:
                    logger.exception("Failed to create remote origin")
                    return
        except (ValueError, GitCommandError):
            try:
                repo.create_remote("origin", remote_url)
            except Exception:
                logger.exception("Failed to create remote origin")
                return

        try:
            repo.git.push("--set-upstream", "origin", "main")
            logger.info(f"Pushed changes to https://github.com/{self.github_user}/{repo_name}")
        except GitCommandError:
            logger.exception("Failed to push to remote")
