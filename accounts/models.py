from django.core.validators import FileExtensionValidator
from django.conf import settings
from django.db import models
import uuid

# Create your models here.
class Question(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="interview_questions",
    )
    text = models.TextField()
    subject = models.CharField(max_length=255)
    source_type = models.CharField(max_length=10, choices=[('Manual', 'Manual'), ('AI', 'AI')] ,default='Manual')
    created_at = models.DateTimeField(auto_now_add=True)
    selected = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.subject}: {self.text[:50]}"




class Candidate(models.Model):
    VERDICT_CHOICES = [
        ("pass", "Pass"),
        ("fail", "Fail"),
    ]

    candidate_id = models.AutoField(primary_key=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="interview_candidates",
    )
    interview_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    interview_submitted_at = models.DateTimeField(null=True, blank=True)
    name = models.CharField(max_length=255)
    registration_date = models.DateTimeField(auto_now_add=True)
    subject = models.CharField(max_length=255)
    verdict = models.CharField(max_length=20, choices=VERDICT_CHOICES, null=True, blank=True)
    resume = models.FileField(
        upload_to="resumes/%Y/%m/",
        blank=True,
        validators=[FileExtensionValidator(["pdf", "docx"])],
    )
    INTERVIEW_TYPE_CHOICES = [
        ("AI" , "AI-Based Interview"),
        ("Manual" , "Manual Interview")
    ]

    interview_type = models.CharField(
        max_length=10,
        choices= INTERVIEW_TYPE_CHOICES,
        default="Manual",
        
    )
    assigned_questions = models.ManyToManyField(Question, blank=True)
    duration_minutes = models.IntegerField(default=60)
    


    def __str__(self):
        return f"{self.name} {self.subject} ({self.candidate_id}) ({self.interview_type})"
    
class Answer(models.Model):
         candidate = models.ForeignKey(Candidate , on_delete=models.CASCADE)
         question = models.ForeignKey(Question , on_delete=models.CASCADE)
         response = models.TextField()
         EVALUATION_CHOICES = [
         ("correct", "Correct"),
         ("incorrect", "Incorrect"),
         ("pending", "Pending"),]

         evaluation = models.CharField(
            max_length=20,
            choices=EVALUATION_CHOICES,
            default="pending"
)       
         created_at = models.DateTimeField(auto_now_add=True)
         ai_feedback = models.TextField(null=True, blank=True)

         class Meta:
             constraints = [
                 models.UniqueConstraint(
                     fields=("candidate", "question"),
                     name="unique_answer_per_candidate_question",
                 )
             ]
