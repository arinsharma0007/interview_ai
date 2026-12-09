from .common import *
from django.utils import timezone


def finalize_interview(candidate, question_ids, session, token_key):
    stored_answers = dict(
        Answer.objects.filter(candidate=candidate, question_id__in=question_ids)
        .values_list("question_id", "response")
    )
    for assigned_id in question_ids:
        draft_key = f"interview_draft_{token_key}_{assigned_id}"
        response_text = session[draft_key] if draft_key in session else stored_answers.get(assigned_id, "")
        response_text = response_text.strip()
        if response_text:
            Answer.objects.update_or_create(
                candidate=candidate,
                question_id=assigned_id,
                defaults={
                    "response": response_text,
                    "evaluation": "pending",
                    "ai_feedback": None,
                },
            )
        else:
            Answer.objects.filter(candidate=candidate, question_id=assigned_id).delete()
        session.pop(draft_key, None)

    candidate.interview_submitted_at = timezone.now()
    candidate.save(update_fields=["interview_submitted_at"])


def index(request):
    if request.user.is_authenticated:
        return redirect("interviewer")
    return redirect("login")


def interview_start_view(request, interview_token):
    candidate = get_object_or_404(Candidate, interview_token=interview_token)
    if candidate.interview_submitted_at:
        return redirect("thank_you")
    session_key = f"interview_end_time_{candidate.interview_token.hex}"
    if request.method == "POST":
        first_question = candidate.assigned_questions.order_by("id").first()
        if first_question is None:
            return render(request, "accounts/interviewee/start_interview.html", {
                "candidate": candidate,
                "question_count": 0,
                "error": "No questions have been assigned to this interview yet.",
            })
        end_time = timezone.now() + timedelta(minutes=candidate.duration_minutes)
        request.session[session_key] = end_time.isoformat()
        return redirect("interviewee_question_view", interview_token=candidate.interview_token, question_id=first_question.id)
    return render(request, "accounts/interviewee/start_interview.html", {
        "candidate": candidate,
        "question_count": candidate.assigned_questions.count(),
    })



def interviewee_question_view(request, interview_token, question_id):
    candidate = get_object_or_404(Candidate, interview_token=interview_token)
    if candidate.interview_submitted_at:
        return redirect("thank_you")
    question = candidate.assigned_questions.filter(pk=question_id).first()
    if question is None:
        raise Http404
    session_key = f"interview_end_time_{candidate.interview_token.hex}"
    end_time_str = request.session.get(session_key)
    if not end_time_str:
        return redirect("interview_start_view", interview_token=candidate.interview_token)
    selected_ids = list(candidate.assigned_questions.order_by("id").values_list("id", flat=True))
    remaining_seconds = int((datetime.fromisoformat(end_time_str) - timezone.now()).total_seconds())
    if remaining_seconds <= 0:
        if request.method == "POST" and "response" in request.POST:
            expired_draft_key = f"interview_draft_{candidate.interview_token.hex}_{question.id}"
            request.session[expired_draft_key] = request.POST.get("response", "")
        finalize_interview(candidate, selected_ids, request.session, candidate.interview_token.hex)
        request.session.pop(session_key, None)
        return redirect("thank_you")
    current_index = selected_ids.index(question.id)
    previous_id = selected_ids[current_index - 1] if current_index > 0 else None
    next_id = selected_ids[current_index + 1] if current_index + 1 < len(selected_ids) else None
    token_key = candidate.interview_token.hex
    draft_key = f"interview_draft_{token_key}_{question.id}"
    existing_answers = dict(
        Answer.objects.filter(candidate=candidate, question_id__in=selected_ids)
        .values_list("question_id", "response")
    )

    if request.method == "POST":
        response_text = request.POST.get("response", "")
        action = request.POST.get("action", "answer")
        if action == "autosave":
            request.session[draft_key] = response_text
            return JsonResponse({"saved": True})
        if action in {"back", "next"}:
            request.session[draft_key] = response_text
            if action == "back":
                target_id = previous_id or question.id
                return redirect("interviewee_question_view", interview_token=candidate.interview_token, question_id=target_id)
            if next_id:
                return redirect("interviewee_question_view", interview_token=candidate.interview_token, question_id=next_id)
            return redirect("interviewee_question_view", interview_token=candidate.interview_token, question_id=question.id)

        if action == "final" and next_id is None:
            request.session[draft_key] = response_text
            finalize_interview(candidate, selected_ids, request.session, token_key)
            request.session.pop(session_key, None)
            return redirect("thank_you")

        request.session[draft_key] = response_text
        if next_id:
            return redirect("interviewee_question_view", interview_token=candidate.interview_token, question_id=next_id)
        return redirect("interviewee_question_view", interview_token=candidate.interview_token, question_id=question.id)

    if draft_key in request.session:
        draft_response = request.session[draft_key]
    else:
        draft_response = existing_answers.get(question.id, "")
    answered_count = sum(
        bool((request.session.get(f"interview_draft_{token_key}_{assigned_id}")
              if f"interview_draft_{token_key}_{assigned_id}" in request.session
              else existing_answers.get(assigned_id, "")).strip())
        for assigned_id in selected_ids
    )
    return render(request, "accounts/interviewee/interviewee_question.html",
                  {"question": question, "remaining_seconds": remaining_seconds,
                   "interview_token": candidate.interview_token,
                   "draft_response": draft_response,
                   "previous_question_id": previous_id,
                   "next_question_id": next_id,
                   "answered_count": answered_count,
                   "candidate": candidate,
                   "question_number": current_index + 1,
                   "question_total": len(selected_ids),
                   "progress_percent": round((current_index + 1) / len(selected_ids) * 100) if selected_ids else 0})



def thank_you_view(request):
    return render(request, 'accounts/thank_you.html')
