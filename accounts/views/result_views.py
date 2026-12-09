from .common import *
from django.db.models import Count, Q


from ..services.gemini_service import (
    get_configured_gemini_models,
    is_quota_error,
    get_quota_error_message,
    generate_questions_with_gemini,
    generate_gemini_text,
)

@interviewer_required
def interview_result_view(request, candidate_id):
    candidate = get_object_or_404(Candidate, candidate_id=candidate_id, owner=request.user)
    answers = Answer.objects.filter(candidate=candidate, question__owner=request.user)
    return render(request, 'accounts/answer/evaluation.html', {'candidate': candidate, 'answers': answers})

@interviewer_required
def result_list_view(request):
    candidates = list(
        Candidate.objects.filter(owner=request.user).annotate(
            assigned_question_count=Count(
                "assigned_questions", filter=Q(assigned_questions__owner=request.user), distinct=True
            ),
            answered_question_count=Count(
                "answer", filter=Q(answer__question__owner=request.user), distinct=True
            ),
        ).order_by("-registration_date")
    )
    total_candidates = len(candidates)
    passed_count = sum(candidate.verdict == "pass" for candidate in candidates)
    failed_count = sum(candidate.verdict == "fail" for candidate in candidates)
    pending_count = total_candidates - passed_count - failed_count
    decided_count = passed_count + failed_count
    total_questions = sum(candidate.assigned_question_count for candidate in candidates)
    answered_questions = sum(candidate.answered_question_count for candidate in candidates)

    for candidate in candidates:
        candidate.completion_percent = round(
            candidate.answered_question_count / candidate.assigned_question_count * 100
        ) if candidate.assigned_question_count else 0
        candidate.verdict_label = {
            "pass": "Passed",
            "fail": "Did not pass",
        }.get(candidate.verdict, "Awaiting decision")

    context = {
        "candidates": candidates,
        "total_candidates": total_candidates,
        "passed_count": passed_count,
        "failed_count": failed_count,
        "pending_count": pending_count,
        "pass_percent": round(passed_count / total_candidates * 100) if total_candidates else 0,
        "failed_percent": round(failed_count / decided_count * 100) if decided_count else 0,
        "pending_percent": round(pending_count / total_candidates * 100) if total_candidates else 0,
        "fail_end_percent": round((passed_count + failed_count) / total_candidates * 100) if total_candidates else 0,
        "decision_count": decided_count,
        "pass_rate": round(passed_count / decided_count * 100) if decided_count else 0,
        "answer_completion": round(answered_questions / total_questions * 100) if total_questions else 0,
    }
    return render(request, 'accounts/results/result_list.html', context)


@interviewer_required
def result_detail_view(request, candidate_id):
    candidate = get_object_or_404(Candidate, pk=candidate_id, owner=request.user)
    assigned_questions = candidate.assigned_questions.filter(owner=request.user)
    evaluated = []
    for q in assigned_questions:
        answer = Answer.objects.filter(candidate=candidate, question=q, question__owner=request.user).first()
        if answer:
            if not answer.ai_feedback:
                feedback = evaluate_answer_with_ai(q.text, answer.response)
                if not feedback.startswith("AI feedback unavailable"):
                    answer.ai_feedback = feedback
                    answer.save(update_fields=["ai_feedback"])
            else:
                feedback = answer.ai_feedback
            evaluated.append({'question': q.text, 'answer': answer.response,
                              'ai_feedback': feedback,
                              'feedback_class': get_sentiment(feedback)})
        else:
            evaluated.append({'question': q.text, 'answer': None,
                              'ai_feedback': "❌ No answer provided.",
                              'feedback_class': "text-danger"})
    assigned_count = len(assigned_questions)
    answered_count = sum(item["answer"] is not None for item in evaluated)
    strong_count = sum(item["feedback_class"] == "text-success" for item in evaluated if item["answer"] is not None)
    acceptable_count = sum(item["feedback_class"] == "text-warning" for item in evaluated if item["answer"] is not None)
    weak_count = sum(item["feedback_class"] == "text-danger" for item in evaluated if item["answer"] is not None)
    rated_count = strong_count + acceptable_count + weak_count
    chart_context = {
        "assigned_count": assigned_count,
        "answered_count": answered_count,
        "completion_percent": round(answered_count / assigned_count * 100) if assigned_count else 0,
        "strong_count": strong_count,
        "acceptable_count": acceptable_count,
        "weak_count": weak_count,
        "unrated_count": max(answered_count - rated_count, 0),
        "strong_percent": round(strong_count / answered_count * 100) if answered_count else 0,
        "acceptable_end_percent": round((strong_count + acceptable_count) / answered_count * 100) if answered_count else 0,
        "weak_end_percent": round(rated_count / answered_count * 100) if answered_count else 0,
    }
    if request.method == "POST":
        verdict = request.POST.get("verdict", "")
        valid_verdicts = {value for value, _label in Candidate.VERDICT_CHOICES}
        if verdict not in valid_verdicts:
            return render(request, 'accounts/results/result_detail.html', {
                'candidate': candidate,
                'evaluated_answers': evaluated,
                'error': 'Choose Pass or Fail before submitting the result.',
                **chart_context,
            })
        candidate.verdict = verdict
        candidate.save(update_fields=["verdict"])
        return redirect('result_list_view')
    return render(request, 'accounts/results/result_detail.html', {
        'candidate': candidate,
        'evaluated_answers': evaluated,
        'error': None,
        **chart_context,
    })


def get_sentiment(feedback_text):
    text = (feedback_text or "").casefold()
    if "strong" in text:
        return "text-success"
    if "weak" in text or "incorrect" in text:
        return "text-danger"
    if "acceptable" in text:
        return "text-warning"
    return "text-muted"

def evaluate_answer_with_ai(question, answer):
    prompt = (
        "Evaluate this interview answer fairly and concisely. Return three lines: "
        "Verdict: Strong, Acceptable, or Weak; one specific strength; one important "
        "gap or correction.\n\n"
        f"Question: {question}\nCandidate answer: {answer}"
    )
    if not get_configured_gemini_models():
        return "AI feedback unavailable: no Gemini model is configured."
    try:
        return generate_gemini_text(prompt)
    except Exception as error:
        if is_quota_error(error):
            logger.info("Answer evaluation skipped because Gemini quota is exhausted.")
            return "AI feedback unavailable right now because Gemini quota was exceeded."
        logger.exception("Error evaluating answer with Gemini")
        return "AI feedback unavailable right now. Please try again later."
