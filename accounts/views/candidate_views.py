from .common import *
from django.http import FileResponse, Http404
from django.db.models import Count, Q


def add_candidate(request):
    form = CandidateForm(request.POST, request.FILES)
    if not form.is_valid():
        errors = "; ".join(
            message
            for field_errors in form.errors.values()
            for message in field_errors
        )
        return None, errors or "Please provide valid candidate details."
    candidate = form.save(commit=False)
    candidate.owner = request.user
    candidate.save()
    request.session['candidate_id'] = candidate.candidate_id
    return candidate, None


@interviewer_required
def add_candidate_view(request):
    candidate, error = None, None
    if request.method == "POST":
        candidate, error = add_candidate(request)
        if not error:
            return render(request, "accounts/candidates/add_candidate.html", {"candidate": candidate})
    return render(request, "accounts/candidates/add_candidate.html", {"error": error})


@interviewer_required
def interviewer_view(request):
    context = {
        "candidate_count": Candidate.objects.filter(owner=request.user).count(),
        "question_count": Question.objects.filter(owner=request.user).count(),
        "prepared_count": Candidate.objects.filter(
            owner=request.user,
            assigned_questions__owner=request.user,
        ).distinct().count(),
        "answer_count": Answer.objects.filter(
            candidate__owner=request.user, question__owner=request.user
        ).count(),
        "recent_candidates": list(
            Candidate.objects.filter(owner=request.user).annotate(
                question_count=Count(
                    "assigned_questions",
                    filter=Q(assigned_questions__owner=request.user),
                    distinct=True,
                ),
                answer_count=Count(
                    "answer", filter=Q(answer__question__owner=request.user), distinct=True
                ),
            ).order_by("-registration_date")[:5]
        ),
    }
    return render(request, "accounts/interviewer.html", context)



@interviewer_required
def candidate_list(request):
    candidates = Candidate.objects.filter(owner=request.user).order_by('registration_date')
    return render(request, "accounts/candidates/list.html", {'candidates': candidates})

@interviewer_required
def candidate_create(request):
    if request.method == "POST":
        form = CandidateForm(request.POST, request.FILES)
        if form.is_valid():
            candidate = form.save(commit=False)
            candidate.owner = request.user
            candidate.save()
            return redirect('candidate_list')
    else:
        form = CandidateForm()
    return render(request, "accounts/candidates/form.html", {"form": form})

@interviewer_required
def candidate_edit(request, pk):
    candidate = get_object_or_404(Candidate, pk=pk, owner=request.user)
    
    if request.method == "POST":
        form = CandidateForm(request.POST, request.FILES, instance=candidate)
        if form.is_valid():
            form.save()
            return redirect('candidate_list')
    else:
        form = CandidateForm(instance=candidate)
    return render(request, "accounts/candidates/form.html", {"form": form})

@interviewer_required
def candidate_delete(request, pk):
    candidate = get_object_or_404(Candidate, pk=pk, owner=request.user)
    if request.method == "POST":
        candidate.delete()
        return redirect('candidate_list')
    return render(request, "accounts/candidates/confirm_delete.html", {"candidate": candidate})


@interviewer_required
def download_candidate_resume(request, pk):
    candidate = get_object_or_404(Candidate, pk=pk, owner=request.user)
    if not candidate.resume:
        raise Http404("This candidate has no resume.")
    return FileResponse(
        candidate.resume.open("rb"),
        as_attachment=True,
        filename=candidate.resume.name.rsplit("/", 1)[-1],
        content_type="application/octet-stream",
    )
