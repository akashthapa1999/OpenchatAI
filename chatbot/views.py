# import os
# import json
# from django.conf import settings
# from django.http import JsonResponse, HttpResponseBadRequest, HttpResponseServerError
# from django.shortcuts import render
# from django.views.decorators.csrf import csrf_exempt

# from .services.bot_core import CodeBot

# # storage base (project root)
# BASE = str(getattr(settings, "BASE_DIR", os.getcwd()))
# STORAGE = os.path.join(BASE, "codebot_storage")
# PROJECTS_DIR = os.path.join(STORAGE, "projects")

# # singleton bot instance for dev usage
# codebot = CodeBot(
#     storage_dir=STORAGE,
#     projects_dir=PROJECTS_DIR,
#     groq_api_key=settings.GROQ_API_KEY  # simpler
# )

# def home(request):
#     """
#     Render the interactive Django UI at /
#     """
#     return render(request, "chatbot/index.html", {})


# def _json_body(request):
#     try:
#         return json.loads(request.body.decode("utf-8") or "{}")
#     except Exception:
#         return {}


# @csrf_exempt
# def load_project(request):
#     """
#     POST JSON: { "project_path": "/abs/path/to/project" }
#     """
#     if request.method != "POST":
#         return JsonResponse({"error": "POST required"}, status=405)

#     data = _json_body(request)
#     project_path = data.get("project_path")
#     if not project_path:
#         return HttpResponseBadRequest(json.dumps({"error": "project_path required"}), content_type="application/json")

#     if not os.path.exists(project_path):
#         return HttpResponseBadRequest(json.dumps({"error": f"path not found: {project_path}"}), content_type="application/json")

#     try:
#         result = codebot.load_project(project_path)
#         return JsonResponse({"status": "ok", "result": result})
#     except Exception as e:
#         return HttpResponseServerError(json.dumps({"error": str(e)}), content_type="application/json")


# @csrf_exempt
# def fix_bug(request):
#     """
#     POST JSON: { "bug_description": "...", "auto_apply": true (optional) }
#     """
#     if request.method != "POST":
#         return JsonResponse({"error": "POST required"}, status=405)

#     data = _json_body(request)
#     bug_description = data.get("bug_description")
#     if not bug_description:
#         return HttpResponseBadRequest(json.dumps({"error": "bug_description required"}), content_type="application/json")

#     auto_apply = True
#     if "auto_apply" in data:
#         auto_apply = bool(data.get("auto_apply"))

#     try:
#         result = codebot.smart_fix_bug(bug_description, auto_apply=auto_apply)
#         return JsonResponse({"status": "ok", "result": result})
#     except Exception as e:
#         return HttpResponseServerError(json.dumps({"error": str(e)}), content_type="application/json")


# def projects(request):
#     """
#     GET: list loaded projects and file counts
#     """
#     if request.method != "GET":
#         return JsonResponse({"error": "GET required"}, status=405)
#     try:
#         proj_data = []
#         for proj, files in codebot.state.items():
#             proj_data.append({"project": proj, "file_count": len(files)})
#         return JsonResponse({"projects": proj_data})
#     except Exception as e:
#         return HttpResponseServerError(json.dumps({"error": str(e)}), content_type="application/json")


# import os
# import json
# from django.conf import settings
# from django.http import JsonResponse, HttpResponseBadRequest, HttpResponseServerError
# from django.shortcuts import render
# from django.views.decorators.csrf import csrf_exempt

# from .services.bot_core import CodeBot
# from django.http import JsonResponse
# from django.views.decorators.csrf import ensure_csrf_cookie


# BASE = str(getattr(settings, "BASE_DIR", os.getcwd()))
# STORAGE = os.path.join(BASE, "codebot_storage")
# PROJECTS_DIR = os.path.join(STORAGE, "projects")

# codebot = CodeBot(storage_dir=STORAGE, projects_dir=PROJECTS_DIR, groq_api_key=getattr(settings, "GROQ_API_KEY", None))



# @ensure_csrf_cookie
# def csrf(request):
#     return JsonResponse({"csrf": "set"})


# def home(request):
#     return render(request, "chatbot/index.html", {})


# def _json_body(request):
#     try:
#         return json.loads(request.body.decode("utf-8") or "{}")
#     except Exception:
#         return {}


# @csrf_exempt
# def load_project(request):
#     if request.method != "POST":
#         return JsonResponse({"error": "POST required"}, status=405)

#     data = _json_body(request)
#     project_path = data.get("project_path")
#     if not project_path:
#         return HttpResponseBadRequest(json.dumps({"error": "project_path required"}), content_type="application/json")

#     if not os.path.exists(project_path):
#         return HttpResponseBadRequest(json.dumps({"error": f"path not found: {project_path}"}), content_type="application/json")

#     try:
#         result = codebot.load_project(project_path)
#         return JsonResponse({"status": "ok", "result": result})
#     except Exception as e:
#         return HttpResponseServerError(json.dumps({"error": str(e)}), content_type="application/json")


# @csrf_exempt
# def fix_bug(request):
#     """
#     POST JSON: { "bug_description": "...", "auto_apply": true (optional), "auto_trim": true/false (optional) }
#     """
#     if request.method != "POST":
#         return JsonResponse({"error": "POST required"}, status=405)

#     data = _json_body(request)
#     bug_description = data.get("bug_description")
#     if not bug_description:
#         return HttpResponseBadRequest(json.dumps({"error": "bug_description required"}), content_type="application/json")

#     auto_apply = True
#     if "auto_apply" in data:
#         auto_apply = bool(data.get("auto_apply"))

#     auto_trim = True
#     if "auto_trim" in data:
#         auto_trim = bool(data.get("auto_trim"))

#     try:
#         result = codebot.smart_fix_bug(bug_description, auto_apply=auto_apply, auto_trim=auto_trim)
#         return JsonResponse({"status": "ok", "result": result})
#     except Exception as e:
#         return HttpResponseServerError(json.dumps({"error": str(e)}), content_type="application/json")


# def projects(request):
#     if request.method != "GET":
#         return JsonResponse({"error": "GET required"}, status=405)
#     try:
#         proj_data = []
#         for proj, files in codebot.state.items():
#             proj_data.append({"project": proj, "file_count": len(files)})
#         return JsonResponse({"projects": proj_data})
#     except Exception as e:
#         return HttpResponseServerError(json.dumps({"error": str(e)}), content_type="application/json")


#----------------------------------------------------------------above is code is correct #----------------------------------------------------------------


# chatbot/views.py
import json
import hashlib
import uuid
import threading
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from django.http import JsonResponse, HttpResponseBadRequest, HttpResponseServerError
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_GET

# --- Robust import of CodeBot ---
# Prefer chatbot.services.bot_core, fallback to chatbot.bot_core
try:
    from .services.bot_core import CodeBot  # if you put bot_core under chatbot/services/
except Exception:
    try:
        from chatbot.services.bot_core import CodeBot  # fallback if bot_core.py is directly in chatbot/
    except Exception:
        CodeBot = None

# Instantiate CodeBot safely; avoid crashing Django if required env/config is missing
codebot: Optional[Any] = None
if CodeBot is not None:
    try:
        # Lazy, minimal instantiation; adapt arguments to your CodeBot constructor if needed
        codebot = CodeBot()
    except Exception:
        # Log the exception if you want (avoid raising so Django import succeeds)
        import logging
        logging.exception("CodeBot instantiation failed; continuing with codebot=None")
        codebot = None

# --- In-memory job store (dev only) ---
JOBS: Dict[str, Dict[str, Any]] = {}
JOBS_LOCK = threading.Lock()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def build_fingerprint(project_path: str, bug_description: str, options: dict) -> str:
    """Create a stable SHA-256 fingerprint for dedupe/cache."""
    payload = {
        "project_path": project_path or "",
        "bug_description": bug_description or "",
        "options": options or {},
    }
    serialized = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return "fp:" + hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _run_fix_job(job_id: str, bug_description: str, options: dict):
    """
    Background worker that runs the expensive operation and writes result back to JOBS.
    """
    with JOBS_LOCK:
        if job_id not in JOBS:
            return
        JOBS[job_id]["status"] = "running"
        JOBS[job_id]["updated_at"] = _now_iso()

    try:
        # If codebot isn't available, raise so we mark job failed.
        if codebot is None:
            raise RuntimeError("CodeBot not initialized on server")

        # Call your heavy function (adjust name/signature as your CodeBot provides)
        result = codebot.smart_fix_bug(bug_description, **options)

        with JOBS_LOCK:
            JOBS[job_id]["status"] = "done"
            JOBS[job_id]["result"] = result
            JOBS[job_id]["updated_at"] = _now_iso()
    except Exception as e:
        with JOBS_LOCK:
            JOBS[job_id]["status"] = "failed"
            JOBS[job_id]["result"] = {"error": str(e)}
            JOBS[job_id]["updated_at"] = _now_iso()


@csrf_exempt
@require_POST
def start_fix_job(request):
    """
    POST /api/fix_bug/
    Body JSON: { "bug_description": "...", "auto_apply": true, "auto_trim": true, "top_n": 1 }
    Behavior:
      - If identical fingerprint job is DONE -> return cached result.
      - If identical fingerprint job RUNNING -> return existing job_id to poll.
      - Else -> create new job and start background thread.
    """
    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except Exception:
        return HttpResponseBadRequest(json.dumps({"error": "invalid_json"}), content_type="application/json")

    bug_description = payload.get("bug_description") or payload.get("description") or payload.get("desc")
    if not bug_description:
        return HttpResponseBadRequest(json.dumps({"error": "missing_bug_description"}), content_type="application/json")

    options = {
        "auto_apply": bool(payload.get("auto_apply", True)),
        "auto_trim": bool(payload.get("auto_trim", True)),
        "top_n": int(payload.get("top_n", 1)),
    }

    # Use codebot.project_path if available; else empty string
    project_path = getattr(codebot, "project_path", "") or ""

    fingerprint = build_fingerprint(project_path, bug_description, options)

    # Check for existing matching job
    with JOBS_LOCK:
        existing_job_id = None
        for jid, jrec in JOBS.items():
            if jrec.get("fingerprint") == fingerprint:
                existing_job_id = jid
                break

        if existing_job_id:
            existing = JOBS[existing_job_id]
            status = existing.get("status", "pending")
            if status == "done":
                return JsonResponse({"job_id": existing_job_id, "status": "cached", "result": existing.get("result")})
            return JsonResponse({"job_id": existing_job_id, "status": status})

        # No existing job -> create one
        job_id = str(uuid.uuid4())
        now_iso = _now_iso()
        JOBS[job_id] = {
            "id": job_id,
            "status": "pending",
            "created_at": now_iso,
            "updated_at": now_iso,
            "result": None,
            "fingerprint": fingerprint,
        }

    # Start worker thread
    t = threading.Thread(target=_run_fix_job, args=(job_id, bug_description, options), daemon=True)
    t.start()

    return JsonResponse({"job_id": job_id, "status": "started"})


@require_GET
def job_status(request, job_id: str):
    """
    GET /api/job_status/<job_id>/
    Returns job record.
    """
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if not job:
            return JsonResponse({"error": "job_not_found"}, status=404)
        return JsonResponse(job)


@csrf_exempt
@require_POST
def load_project(request):
    """
    POST /api/load_project/
    Accepts JSON { "path": "..."} or { "project_path": "..." }
    """
    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except Exception:
        return HttpResponseBadRequest(json.dumps({"error": "invalid_json"}), content_type="application/json")

    path = payload.get("path") or payload.get("project_path")
    if not path:
        return HttpResponseBadRequest(json.dumps({"error": "missing_path"}), content_type="application/json")

    if codebot is None:
        return JsonResponse({"ok": False, "error": "codebot_not_initialized"}, status=500)

    try:
        res = codebot.load_project(path)
        return JsonResponse({"ok": True, "result": res})
    except Exception as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=500)


@require_GET
def projects(request):
    """
    GET /api/projects/
    Returns list of loaded projects (simple summary).
    """
    try:
        if codebot is None:
            return JsonResponse({"projects": []})
        state = getattr(codebot, "state", None)
        if not isinstance(state, dict):
            return JsonResponse({"projects": []})
        out = []
        for proj_name, files in state.items():
            try:
                count = len(files) if isinstance(files, (dict, list, tuple, set)) else 0
            except Exception:
                count = 0
            out.append({"project": proj_name, "file_count": count})
        return JsonResponse({"projects": out})
    except Exception as e:
        return HttpResponseServerError(json.dumps({"error": str(e)}), content_type="application/json")


@require_GET
def list_jobs(request):
    """
    Dev/debug endpoint: returns summary of current in-memory jobs.
    """
    with JOBS_LOCK:
        out = []
        for j in JOBS.values():
            out.append({
                "id": j["id"],
                "status": j["status"],
                "created_at": j["created_at"],
                "updated_at": j["updated_at"],
                "fingerprint": j.get("fingerprint"),
            })
        return JsonResponse({"jobs": out})
