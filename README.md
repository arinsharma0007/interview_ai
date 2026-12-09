# Interview AI

A Django interview platform for uploading candidate resumes, generating and assigning questions with Gemini, running timed interviews, and reviewing AI feedback on candidate answers.

## Local setup

Requires Python 3.12 or newer.

```powershell
cd my_interview_ai
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open `http://127.0.0.1:8000/` and sign in with the superuser. New registrations are pending until a workspace administrator grants them membership in the `Interviewers` group from Django admin. Interviewer pages and candidate resume downloads require this role. The default SQLite database is stored locally in `db.sqlite3`.

## Environment variables

Set these in `.env` beside `manage.py`:

```dotenv
DJANGO_SECRET_KEY=replace-with-a-long-random-secret
DJANGO_DEBUG=true
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
GEMINI_API_KEY=
GEMINI_MODEL=models/gemini-3.5-flash-lite
```

Gemini is optional for manual question management and interviews. AI question generation and answer evaluation need a valid `GEMINI_API_KEY`. PDF and DOCX resumes are supported up to 5 MB; scanned PDFs without selectable text cannot be used for resume-tailored questions.

Set `DJANGO_DEBUG=false`, a private `DJANGO_SECRET_KEY`, and the appropriate host names before deploying. The app refuses to start in production mode without a secret key. For deployments behind HTTPS, set `DJANGO_CSRF_TRUSTED_ORIGINS` to the exact HTTPS origins. Candidate resumes are stored under `media/resumes/` and are served through an interviewer-authorized download view; protect the media directory in any production storage or web server configuration.

## Interviewer workflow

1. Create a candidate and optionally upload their PDF or DOCX resume.
2. Generate questions for the question bank, or choose a candidate to generate resume-tailored questions that are assigned automatically.
3. Share the generated interview link with the candidate.
4. Review submitted answers and AI feedback, then record the final pass/fail verdict.

Interview links use random UUID bearer tokens instead of sequential candidate IDs. Anyone with a candidate's link can take that interview, so share it only with the intended candidate. Existing candidate records receive tokens during migration; generate a fresh link from the assignment flow before sharing it.
