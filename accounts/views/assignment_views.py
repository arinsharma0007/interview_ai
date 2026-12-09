from .common import *
from django.db.models import Count, Q
from django.contrib import messages


@interviewer_required
def select_candidate_for_assignment(request):
    search_query = request.GET.get("q", "").strip()
    candidates = Candidate.objects.filter(owner=request.user).annotate(
        assigned_question_count=Count(
            "assigned_questions", filter=Q(assigned_questions__owner=request.user), distinct=True
        )
    ).order_by("name")
    if search_query:
        candidates = candidates.filter(Q(name__icontains=search_query) | Q(subject__icontains=search_query))
    return render(request, "accounts/assign/select_candidate.html", {
        "candidates": candidates,
        "search_query": search_query,
    })


@interviewer_required
def assign_questions_to_candidate(request, candidate_id):
    candidate = get_object_or_404(Candidate, candidate_id=candidate_id, owner=request.user)
    normalized_subject = candidate.subject.strip()
    assigned_ids = list(candidate.assigned_questions.filter(owner=request.user).values_list("pk", flat=True))
    checked_ids = assigned_ids
    questions = list(
        Question.objects.filter(owner=request.user).filter(
            Q(subject__iexact=normalized_subject) | Q(pk__in=assigned_ids)
        ).order_by("id")
    )
    if request.method == "POST":
        selected_ids = request.POST.getlist("questions")
        checked_ids = [int(value) for value in selected_ids if value.isdigit()]
        allowed_ids = {str(question.pk) for question in questions}
        if not selected_ids:
            error = "Choose at least one question for this interview."
        elif not set(selected_ids).issubset(allowed_ids):
            error = "Choose questions from this candidate's available question set."
        else:
            candidate.assigned_questions.set(selected_ids)
            return redirect("generate_interview_link", candidate_id=candidate.candidate_id)
        if error:
            return render(request, "accounts/assign/assign_questions.html", {
                "candidate": candidate,
                "questions": questions,
                "assigned_ids": checked_ids,
                "error": error,
            })
    return render(request, "accounts/assign/assign_questions.html", {
        "candidate": candidate,
        "questions": questions,
        "assigned_ids": checked_ids,
    })

@interviewer_required
def generate_interview_link(request, candidate_id):
    candidate = get_object_or_404(Candidate, candidate_id=candidate_id, owner=request.user)
    questions = list(candidate.assigned_questions.filter(owner=request.user).order_by('id'))
    if not questions:
        messages.warning(request, "Assign at least one question before generating an interview link.")
        return redirect("assign_questions", candidate_id=candidate.candidate_id)
    interview_url = request.build_absolute_uri(reverse("interview_start_view", args=[candidate.interview_token]))
    return render(request, "accounts/assign/interview_link.html", {
        "link": interview_url,
        "candidate": candidate,
        "questions": questions,
    })
