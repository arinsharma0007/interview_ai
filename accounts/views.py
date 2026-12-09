import os
import re
from datetime import timedelta

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Count, Exists, OuterRef, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from .forms import CandidateForm, QuestionForm
from .models import Answer, Candidate, Question

try:
    import google.generativeai as genai
except ImportError:  # pragma: no cover - optional dependency in dev
    genai = None


def get_ai_model():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or genai is None:
        return None

    genai.configure(api_key=api_key)
    return genai.GenerativeModel("models/gemini-2.5-pro")


def parse_generated_questions(text):
    questions = []
    for raw_line in text.splitlines():
        line = re.sub(r"^\s*(?:[-*]|\d+[.)])\s*", "", raw_line).strip()
        if not line:
            continue
        if "?" not in line:
            line = f"{line.rstrip('.') }?"
        if line not in questions:
            questions.append(line)
    return questions[:5]


def fallback_questions(subject):
    topic = subject.strip() or "general programming"
    return [
        f"What are the core concepts of {topic}?",
        f"How would you solve a real-world problem using {topic}?",
        f"What are common mistakes to avoid in {topic}?",
        f"How do you measure quality when working with {topic}?",
        f"Can you describe a project where you used {topic} effectively?",
    ]


def evaluate_answer_with_ai(question, answer):
    model = get_ai_model()
    if not model:
        if len(answer.split()) < 8:
            return "The answer is quite short. Add more detail, reasoning, and examples."
        return "The answer was captured successfully. Review it manually for technical accuracy."

    prompt = (
        "You are evaluating an interview response.\n"
        f"Question: {question}\n"
        f"Answer: {answer}\n\n"
        "Give concise feedback in 3 short sentences covering correctness, clarity, and depth."
    )
    try:
        response = model.generate_content(prompt)
        text = getattr(response, "text", "") or ""
        return text.strip() or "Feedback could not be generated."
    except Exception:
        return "AI feedback is unavailable right now. Please review the answer manually."


def get_sentiment(feedback_text):
    text = (feedback_text or "").lower()
    positive_markers = ["good", "strong", "clear", "correct", "well", "solid"]
    negative_markers = ["weak", "incorrect", "missing", "short", "unclear", "poor"]

    if any(marker in text for marker in negative_markers):
        return "feedback-negative"
    if any(marker in text for marker in positive_markers):
        return "feedback-positive"
    return "feedback-neutral"


def index(request):
    if request.user.is_authenticated:
        return redirect("interviewer")
    return render(request, "accounts/index.html")


def register_view(request):
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "").strip()
        if not username or not password:
            return render(
                request,
                "accounts/register.html",
                {"error": "Username and password are required."},
            )
        if User.objects.filter(username=username).exists():
            return render(
                request,
                "accounts/register.html",
                {"error": "Username already exists."},
            )
        User.objects.create_user(username=username, password=password)
        return redirect("login")
    return render(request, "accounts/register.html")


def login_view(request):
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "").strip()
        next_url = request.GET.get("next")
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect(next_url or "interviewer")
        return render(
            request,
            "accounts/login.html",
            {"error": "Invalid username or password."},
        )
    return render(request, "accounts/login.html")


def logout_view(request):
    logout(request)
    return redirect("login")


@login_required
def interviewer_view(request):
    context = {
        "candidate_count": Candidate.objects.count(),
        "question_count": Question.objects.count(),
        "selected_count": Question.objects.filter(selected=True).count(),
        "completed_count": Candidate.objects.filter(answer__isnull=False)
        .distinct()
        .count(),
    }
    return render(request, "accounts/interviewer.html", context)


@login_required
def add_candidate_view(request):
    return candidate_create(request)


@login_required
def select_candidate_for_assignment(request):
    candidates = Candidate.objects.all().order_by("-registration_date")
    return render(
        request,
        "accounts/assign/select_candidate.html",
        {"candidates": candidates},
    )


@login_required
def assign_questions_to_candidate(request, candidate_id):
    candidate = get_object_or_404(Candidate, candidate_id=candidate_id)
    questions = Question.objects.filter(
        subject__iexact=candidate.subject.strip(),
        selected=True,
    ).order_by("-created_at")

    if request.method == "POST":
        selected_ids = [int(question_id) for question_id in request.POST.getlist("questions")]
        candidate.assigned_questions.set(selected_ids)
        return redirect("generate_interview_link", candidate_id=candidate.candidate_id)

    assigned_ids = set(candidate.assigned_questions.values_list("id", flat=True))
    return render(
        request,
        "accounts/assign/assign_questions.html",
        {
            "candidate": candidate,
            "questions": questions,
            "assigned_ids": assigned_ids,
        },
    )


@login_required
def generate_interview_link(request, candidate_id):
    candidate = get_object_or_404(Candidate, candidate_id=candidate_id)
    first_question = candidate.assigned_questions.order_by("id").first()
    if not first_question:
        return HttpResponse("No questions assigned to this candidate yet.")

    interview_url = request.build_absolute_uri(
        reverse("interview_start_view", args=[candidate.candidate_id])
    )
    return render(
        request,
        "accounts/assign/interview_link.html",
        {"link": interview_url, "candidate": candidate},
    )


def interview_start_view(request, candidate_id):
    candidate = get_object_or_404(Candidate, pk=candidate_id)
    first_question = candidate.assigned_questions.order_by("id").first()

    if not first_question:
        return render(
            request,
            "accounts/interviewee/start_interview.html",
            {
                "candidate": candidate,
                "error": "No questions have been assigned yet. Please contact the interviewer.",
            },
        )

    if request.method == "POST":
        end_time = timezone.now() + timedelta(minutes=candidate.duration_minutes)
        request.session[f"interview_end_time_{candidate_id}"] = end_time.isoformat()
        return redirect(
            "interviewee_question_view",
            candidate_id=candidate.candidate_id,
            question_id=first_question.id,
        )

    return render(
        request,
        "accounts/interviewee/start_interview.html",
        {"candidate": candidate},
    )


def interviewee_question_view(request, candidate_id, question_id):
    candidate = get_object_or_404(Candidate, pk=candidate_id)
    assigned_questions = list(candidate.assigned_questions.order_by("id"))
    question = get_object_or_404(candidate.assigned_questions, pk=question_id)

    end_time_str = request.session.get(f"interview_end_time_{candidate_id}")
    if not end_time_str:
        return redirect("interview_start_view", candidate_id=candidate_id)

    remaining_seconds = int(
        (timezone.datetime.fromisoformat(end_time_str).astimezone(timezone.get_current_timezone()) - timezone.now()).total_seconds()
    )
    if remaining_seconds <= 0:
        return redirect("thank_you")

    question_ids = [item.id for item in assigned_questions]
    current_index = question_ids.index(question.id)
    next_question_id = question_ids[current_index + 1] if current_index + 1 < len(question_ids) else None

    existing_answer = Answer.objects.filter(candidate=candidate, question=question).first()
    if request.method == "POST" and existing_answer is None:
        response_text = request.POST.get("response", "").strip()
        if not response_text:
            return render(
                request,
                "accounts/interviewee/interviewee_question.html",
                {
                    "candidate": candidate,
                    "question": question,
                    "error": "Response cannot be empty.",
                    "remaining_seconds": remaining_seconds,
                    "question_number": current_index + 1,
                    "total_questions": len(question_ids),
                },
            )

        Answer.objects.create(
            candidate=candidate,
            question=question,
            response=response_text,
        )
        if next_question_id:
            return redirect(
                "interviewee_question_view",
                candidate_id=candidate_id,
                question_id=next_question_id,
            )
        return redirect("thank_you")

    return render(
        request,
        "accounts/interviewee/interviewee_question.html",
        {
            "candidate": candidate,
            "question": question,
            "already_submitted": existing_answer is not None,
            "submitted_text": existing_answer.response if existing_answer else "",
            "next_question_id": next_question_id,
            "remaining_seconds": remaining_seconds,
            "question_number": current_index + 1,
            "total_questions": len(question_ids),
        },
    )


def thank_you_view(request):
    return render(request, "accounts/thank_you.html")


@login_required
def interview_result_view(request, candidate_id):
    candidate = get_object_or_404(Candidate, candidate_id=candidate_id)
    answers = Answer.objects.filter(candidate=candidate).select_related("question")
    return render(
        request,
        "accounts/answer/evaluation.html",
        {"candidate": candidate, "answers": answers},
    )


@login_required
def manual_questions_view(request):
    if request.method == "POST":
        text = request.POST.get("question", "").strip()
        subject = request.POST.get("subject", "").strip()
        if text and subject:
            Question.objects.create(text=text, subject=subject, source_type="Manual")
        return redirect("manual_questions")

    questions = Question.objects.filter(source_type="Manual").order_by("-created_at")
    return render(
        request,
        "accounts/manual/manual_questions.html",
        {"questions": questions},
    )


@login_required
def ai_prompt_view(request):
    return render(request, "accounts/questions/ai_prompt.html")


@login_required
def generate_ai_questions(request):
    if request.method != "POST":
        return redirect("ai_prompt")

    prompt = request.POST.get("prompt", "").strip()
    subject = request.POST.get("subject", "").strip()
    if not prompt or not subject:
        return render(
            request,
            "accounts/questions/ai_prompt.html",
            {"error": "Both prompt and subject are required."},
        )

    model = get_ai_model()
    if model:
        ai_prompt = (
            f"Generate 5 concise interview questions for {subject}.\n"
            f"Extra guidance: {prompt}\n"
            "Return only the questions as a simple numbered list."
        )
        try:
            response = model.generate_content(ai_prompt)
            generated_text = getattr(response, "text", "") or ""
            cleaned_questions = parse_generated_questions(generated_text)
        except Exception:
            cleaned_questions = fallback_questions(subject)
    else:
        cleaned_questions = fallback_questions(subject)

    if not cleaned_questions:
        return render(
            request,
            "accounts/questions/ai_prompt.html",
            {"error": "No valid questions were generated."},
        )

    for question_text in cleaned_questions:
        Question.objects.create(
            text=question_text,
            subject=subject,
            source_type="AI",
        )

    return redirect("question_list")


@login_required
def result_list_view(request):
    candidates = (
        Candidate.objects.annotate(
            answer_count=Count("answer", distinct=True),
            assigned_count=Count("assigned_questions", distinct=True),
        )
        .filter(answer_count__gt=0)
        .order_by("-registration_date")
    )
    return render(
        request,
        "accounts/results/result_list.html",
        {"candidates": candidates},
    )


@login_required
def result_detail_view(request, candidate_id):
    candidate = get_object_or_404(Candidate, pk=candidate_id)
    assigned_questions = list(candidate.assigned_questions.order_by("id"))
    fallback_questions_qs = Question.objects.filter(answer__candidate=candidate).distinct()
    questions = assigned_questions or list(fallback_questions_qs)

    evaluated_answers = []
    answered_count = 0
    for question in questions:
        answer = Answer.objects.filter(candidate=candidate, question=question).first()
        if answer:
            answered_count += 1
            if not answer.ai_feedback:
                answer.ai_feedback = evaluate_answer_with_ai(question.text, answer.response)
                answer.save(update_fields=["ai_feedback"])
            evaluated_answers.append(
                {
                    "question": question.text,
                    "answer": answer.response,
                    "ai_feedback": answer.ai_feedback,
                    "feedback_class": get_sentiment(answer.ai_feedback),
                }
            )
        else:
            evaluated_answers.append(
                {
                    "question": question.text,
                    "answer": None,
                    "ai_feedback": "No answer was submitted for this question.",
                    "feedback_class": "feedback-negative",
                }
            )

    if request.method == "POST":
        verdict = request.POST.get("verdict", "pending")
        if verdict in {"pass", "fail", "pending"}:
            candidate.verdict = verdict
            candidate.save(update_fields=["verdict"])
        return redirect("result_list_view")

    context = {
        "candidate": candidate,
        "evaluated_answers": evaluated_answers,
        "total_questions": len(questions),
        "answered_count": answered_count,
        "completion_rate": int((answered_count / len(questions)) * 100) if questions else 0,
    }
    return render(request, "accounts/results/result_detail.html", context)


@login_required
def question_list(request):
    questions = Question.objects.all().order_by("-created_at")
    return render(request, "accounts/questions/list.html", {"questions": questions})


@login_required
def question_create(request):
    if request.method == "POST":
        form = QuestionForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("question_list")
    else:
        form = QuestionForm()
    return render(
        request,
        "accounts/questions/form.html",
        {"form": form, "title": "Add Question"},
    )


@login_required
def question_edit(request, pk):
    question = get_object_or_404(Question, pk=pk)
    if request.method == "POST":
        form = QuestionForm(request.POST, instance=question)
        if form.is_valid():
            form.save()
            return redirect("question_list")
    else:
        form = QuestionForm(instance=question)
    return render(
        request,
        "accounts/questions/form.html",
        {"form": form, "title": "Edit Question"},
    )


@login_required
def question_delete(request, pk):
    question = get_object_or_404(Question, pk=pk)
    question.delete()
    return redirect("question_list")


@login_required
def toggle_selected(request, pk):
    question = get_object_or_404(Question, pk=pk)
    question.selected = not question.selected
    question.save(update_fields=["selected"])
    return redirect("question_list")


@login_required
def candidate_list(request):
    candidates = Candidate.objects.all().order_by("-registration_date")
    return render(
        request,
        "accounts/candidates/list.html",
        {"candidates": candidates},
    )


@login_required
def candidate_create(request):
    if request.method == "POST":
        form = CandidateForm(request.POST)
        if form.is_valid():
            candidate = form.save()
            return render(
                request,
                "accounts/candidates/add_candidate.html",
                {"form": CandidateForm(), "candidate": candidate},
            )
    else:
        form = CandidateForm()
    return render(
        request,
        "accounts/candidates/add_candidate.html",
        {"form": form},
    )


@login_required
def candidate_edit(request, pk):
    candidate = get_object_or_404(Candidate, pk=pk)
    if request.method == "POST":
        form = CandidateForm(request.POST, instance=candidate)
        if form.is_valid():
            form.save()
            return redirect("candidate_list")
    else:
        form = CandidateForm(instance=candidate)
    return render(
        request,
        "accounts/candidates/form.html",
        {"form": form},
    )


@login_required
def candidate_delete(request, pk):
    candidate = get_object_or_404(Candidate, pk=pk)
    if request.method == "POST":
        candidate.delete()
        return redirect("candidate_list")
    return render(
        request,
        "accounts/candidates/confirm_delete.html",
        {"candidate": candidate},
    )
