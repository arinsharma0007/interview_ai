from .common import *
from django.http import Http404
from django.db.models import Count, Q

from ..services.gemini_service import (
    is_quota_error,
    get_quota_error_message,
    generate_questions_with_gemini,
    extract_text_from_gemini_response,
    extract_questions,
)
from ..services.resume_service import extract_resume_text

@interviewer_required
def ai_prompt_view(request):
    candidates = Candidate.objects.filter(owner=request.user).exclude(resume="").order_by("name")
    return render(request, "accounts/questions/ai_prompt.html", {"candidates": candidates})




@interviewer_required
def manual_questions_view(request):
    if request.method == "POST":
        text, subject = request.POST.get("question"), request.POST.get("subject")
        if text and subject:
            Question.objects.create(text=text, subject=subject, owner=request.user)
        return redirect("manual_questions")
    questions = Question.objects.filter(owner=request.user)
    return render(request, "accounts/manual/manual_questions.html", {"questions": questions})


@require_http_methods(["POST"])
@interviewer_required
def generate_ai_questions(request):
    prompt = request.POST.get("prompt", "").strip()
    subject = request.POST.get("subject", "").strip()
    candidate_id = request.POST.get("candidate_id", "").strip()

    def show_error(message):
        candidates = Candidate.objects.filter(owner=request.user).exclude(resume="").order_by("name")
        return render(request, "accounts/questions/ai_prompt.html", {
            "error": message,
            "candidates": candidates,
        })

    logger.info("Prompt sent to Gemini: %r", prompt)

    if not prompt:
        return show_error("Please enter a prompt.")
    candidate = None
    resume_context = ""
    if candidate_id:
        try:
            candidate = get_object_or_404(Candidate, pk=int(candidate_id), owner=request.user)
        except (ValueError, Http404):
            return show_error("Select a valid candidate.")
        if not candidate.resume:
            return show_error("This candidate does not have a resume. Add a PDF or DOCX resume first.")
        subject = candidate.subject
        try:
            resume_context = extract_resume_text(candidate.resume)
        except Exception:
            logger.exception("Could not read resume for candidate %s", candidate.pk)
            return show_error(
                "Could not read the resume. Check that it is a valid, unencrypted PDF or DOCX with selectable text."
            )
    elif not subject:
        return show_error("Please enter a subject or choose a candidate with a resume.")
    if not os.getenv("GEMINI_API_KEY"):
        return show_error("GEMINI_API_KEY is not configured.")

    try:
        response = generate_questions_with_gemini(prompt, subject, resume_context)
        logger.info("Gemini raw response: %r", response)
        text = extract_text_from_gemini_response(response)
        cleaned = extract_questions(text)
        logger.info("Cleaned questions: %r", cleaned)
    except Exception as e:
        if is_quota_error(e):
            logger.info("Question generation skipped because Gemini quota is exhausted.")
        else:
            logger.exception("Error generating questions with Gemini")
        error_message = get_quota_error_message() if is_quota_error(e) else f"Error generating questions: {e}"
        return show_error(error_message)

    if not cleaned:
        return show_error("No valid questions generated.")

    created_questions = []
    for question_text in cleaned[:5]:
        created_questions.append(Question.objects.create(
            text=question_text,
            subject=subject,
            source_type="AI",
            selected=bool(candidate),
            owner=request.user,
        ))
    if candidate:
        candidate.assigned_questions.add(*created_questions)
        return redirect("generate_interview_link", candidate_id=candidate.pk)
    return redirect("question_list")

@interviewer_required
def question_list(request):
    search_query = request.GET.get("q", "").strip()
    subject_filter = request.GET.get("subject", "").strip()
    source_filter = request.GET.get("source", "").strip()
    selection_filter = request.GET.get("selection", "").strip()

    owned_questions = Question.objects.filter(owner=request.user)
    questions = owned_questions.annotate(
        assigned_candidate_count=Count(
            "candidate", filter=Q(candidate__owner=request.user), distinct=True
        )
    ).order_by("-created_at")
    if search_query:
        questions = questions.filter(Q(text__icontains=search_query) | Q(subject__icontains=search_query))
    if subject_filter:
        questions = questions.filter(subject=subject_filter)
    if source_filter in {"AI", "Manual"}:
        questions = questions.filter(source_type=source_filter)
    if selection_filter == "selected":
        questions = questions.filter(selected=True)
    elif selection_filter == "available":
        questions = questions.filter(selected=False)

    subjects = owned_questions.order_by("subject").values_list("subject", flat=True).distinct()
    context = {
        "questions": questions,
        "total_count": owned_questions.count(),
        "selected_count": owned_questions.filter(selected=True).count(),
        "ai_count": owned_questions.filter(source_type="AI").count(),
        "subject_count": owned_questions.values("subject").distinct().count(),
        "subjects": subjects,
        "search_query": search_query,
        "subject_filter": subject_filter,
        "source_filter": source_filter,
        "selection_filter": selection_filter,
    }
    return render(request, 'accounts/questions/list.html', context)



@interviewer_required
def question_create(request):
    if request.method == 'POST':
        form = QuestionCreateForm(request.POST)
        if form.is_valid():
            question = form.save(commit=False)
            question.source_type = "Manual"
            question.owner = request.user
            question.save()
            return redirect('question_list')
    else:
        form = QuestionCreateForm()
    return render(request, 'accounts/questions/form.html', {'form': form, 'title': 'Add Questions' , "source_type" : "Manual"})

@interviewer_required
def question_edit(request, pk):
    question = get_object_or_404(Question, pk=pk, owner=request.user)
    if request.method == 'POST':
        form = QuestionForm(request.POST, instance=question)
        if form.is_valid():
            form.save()
            return redirect('question_list')
    else:
        form = QuestionForm(instance=question)
    return render(request, 'accounts/questions/form.html', {'form': form, 'title': 'Edit Question'})

@interviewer_required
@require_http_methods(["POST"])
def question_delete(request, pk):
    question = get_object_or_404(Question, pk=pk, owner=request.user)
    question.delete()
    return redirect('question_list')

@require_http_methods(["POST"])
@interviewer_required
def toggle_selected(request, pk):
    question = get_object_or_404(Question, pk=pk, owner=request.user)
    question.selected = not question.selected
    question.save(update_fields=["selected"])
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse(
            {
                "success": True,
                "selected": question.selected,
                "label": "Unselect" if question.selected else "Select",
                "badge": "Selected" if question.selected else "Not Selected",
            }
        )
    return redirect('question_list')


