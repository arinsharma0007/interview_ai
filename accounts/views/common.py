from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from functools import wraps
from django.contrib.auth.models import User
from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from django.urls import reverse
from django.db.models import Exists, OuterRef
import os, logging, re
from datetime import datetime, timedelta
import google.generativeai as genai
from asgiref.sync import sync_to_async
from ..models import Candidate, Question, Answer
from ..forms import QuestionCreateForm, QuestionForm, CandidateForm

logger = logging.getLogger(__name__)


def has_interviewer_access(user):
    # All authenticated workspace accounts have interviewer access.
    return user.is_authenticated


def interviewer_required(view_func):
    """Require an authenticated account with the interviewer workspace role."""
    @login_required
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if has_interviewer_access(request.user):
            return view_func(request, *args, **kwargs)
        raise PermissionDenied("Interviewer access is required.")

    return _wrapped_view

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
DEFAULT_GEMINI_MODELS = [
    os.getenv("GEMINI_MODEL", "").strip(),
    "models/gemini-3.5-flash-lite",
    "models/gemini-3.1-flash-lite",
    "models/gemini-3.8-flash",
]

# Helpers to wrap blocking calls
a_get_object = lambda model, **kw: sync_to_async(get_object_or_404)(model, **kw)
a_filter_list = lambda qs, **kw: sync_to_async(list)(qs.filter(**kw))
a_exists = lambda qs: sync_to_async(qs.exists)()
a_create = lambda model, **kw: sync_to_async(model.objects.create)(**kw)
a_save = lambda obj: sync_to_async(obj.save)()
a_delete = lambda obj: sync_to_async(obj.delete)()
a_auth = lambda req, **kw: sync_to_async(authenticate)(req, **kw)
a_login = lambda req, user: sync_to_async(login)(req, user)
a_logout = lambda req: sync_to_async(logout)(req)
