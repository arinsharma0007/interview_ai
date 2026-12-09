from .auth_views import register_view, login_view, logout_view
from .interview_views import index, interview_start_view, interviewee_question_view, thank_you_view
from .question_views import ai_prompt_view, manual_questions_view, generate_ai_questions, question_list, question_create, question_edit, question_delete, toggle_selected
from .candidate_views import add_candidate_view, interviewer_view, candidate_list, candidate_create, candidate_edit, candidate_delete, download_candidate_resume
from .assignment_views import select_candidate_for_assignment, assign_questions_to_candidate, generate_interview_link
from .result_views import result_list_view, result_detail_view
