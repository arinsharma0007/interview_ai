from django import forms
from .models import Question , Candidate

class QuestionCreateForm(forms.ModelForm):
    class Meta:
        model = Question
        fields = ['text', 'subject', 'selected']


class QuestionForm(forms.ModelForm):
    class Meta:
        model = Question
        fields = ['text', 'subject', 'source_type', 'selected']

class CandidateForm(forms.ModelForm):
    duration_minutes = forms.IntegerField(min_value=1, max_value=480)

    class Meta:
        model = Candidate
        fields = ['name', 'subject', 'interview_type', 'duration_minutes', 'resume']

    def clean_resume(self):
        resume = self.cleaned_data.get("resume")
        if resume and resume.size > 5 * 1024 * 1024:
            raise forms.ValidationError("Resume files must be 5 MB or smaller.")
        return resume
