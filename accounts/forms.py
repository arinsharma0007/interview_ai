from django import forms

from .models import Candidate, Question


class QuestionForm(forms.ModelForm):
    class Meta:
        model = Question
        fields = ["text", "subject", "source_type", "selected"]
        widgets = {
            "text": forms.Textarea(
                attrs={
                    "rows": 5,
                    "placeholder": "Enter the interview question",
                }
            ),
            "subject": forms.TextInput(
                attrs={"placeholder": "e.g. Python, HTML, Django"}
            ),
        }


class CandidateForm(forms.ModelForm):
    class Meta:
        model = Candidate
        fields = ["name", "subject", "interview_type", "duration_minutes"]
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "Candidate name"}),
            "subject": forms.TextInput(
                attrs={"placeholder": "Role or subject area"}
            ),
            "duration_minutes": forms.NumberInput(
                attrs={"min": 5, "max": 180, "step": 5}
            ),
        }
