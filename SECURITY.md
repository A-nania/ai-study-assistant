# Security Policy

## Supported version

Security fixes are developed against the active `main` branch. The `stage-5-production-readiness` branch is the current hardening branch.

## Reporting a vulnerability

Do not publish API keys, private documents, or exploitable vulnerability details in a public issue. Use GitHub's private vulnerability reporting feature for this repository if it is enabled. Otherwise, contact the repository maintainer privately before disclosing details.

## Deployment and data safety

- Keep `GEMINI_API_KEY` in environment variables or Streamlit Secrets. Never commit secrets.
- Treat uploaded documents as untrusted input. StudyLab sends extracted document content to Google Gemini for AI features and uses Google Text-to-Speech for audio recaps.
- Do not upload confidential or regulated information unless the data owner authorizes processing by those services.
- The current app has no authentication, persistent database, or per-user access-control layer. Deploy it only in an environment appropriate for a session-based application.
- Keep dependencies updated and review changes before deployment.
