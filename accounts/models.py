from django.db import models


class Question(models.Model):
    SOURCE_TYPE_CHOICES = [
        ("Manual", "Manual"),
        ("AI", "AI"),
    ]

    text = models.TextField()
    subject = models.CharField(max_length=255)
    source_type = models.CharField(
        max_length=10,
        choices=SOURCE_TYPE_CHOICES,
        default="Manual",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    selected = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.subject}: {self.text[:50]}"


class Candidate(models.Model):
    INTERVIEW_TYPE_CHOICES = [
        ("AI", "AI-Based Interview"),
        ("Manual", "Manual Interview"),
    ]
    VERDICT_CHOICES = [
        ("pass", "Pass"),
        ("fail", "Fail"),
        ("pending", "Pending"),
    ]

    candidate_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255)
    registration_date = models.DateTimeField(auto_now_add=True)
    subject = models.CharField(max_length=255)
    verdict = models.CharField(
        max_length=20,
        choices=VERDICT_CHOICES,
        default="pending",
        blank=True,
    )
    interview_type = models.CharField(
        max_length=10,
        choices=INTERVIEW_TYPE_CHOICES,
        default="Manual",
    )
    assigned_questions = models.ManyToManyField(Question, blank=True)
    duration_minutes = models.PositiveIntegerField(default=60)

    def __str__(self):
        return (
            f"{self.name} - {self.subject} "
            f"({self.candidate_id}) [{self.interview_type}]"
        )


class Answer(models.Model):
    EVALUATION_CHOICES = [
        ("correct", "Correct"),
        ("incorrect", "Incorrect"),
        ("pending", "Pending"),
    ]

    candidate = models.ForeignKey(Candidate, on_delete=models.CASCADE)
    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    response = models.TextField()
    evaluation = models.CharField(
        max_length=20,
        choices=EVALUATION_CHOICES,
        default="pending",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    ai_feedback = models.TextField(null=True, blank=True)

    class Meta:
        unique_together = ("candidate", "question")
        ordering = ["created_at"]

    def __str__(self):
        return f"Answer by {self.candidate.name} for question {self.question_id}"
