# Contributing to Sales Performance Dashboard

Thank you for contributing! Please follow the workflow and quality standards below.

## 1. Development Setup

1. Clone the repository and enter the project directory:
   ```powershell
   git clone <YOUR_GITHUB_REPOSITORY_URL>
   cd hcl_project
   ```
2. Create and activate a Python 3.11+ virtual environment (Windows PowerShell):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and fill in your local Oracle credentials (never commit `.env`):
   ```powershell
   Copy-Item .env.example .env
   ```

## 2. Branch Naming

Use descriptive branch prefixes:
- `feature/<short-topic>` (e.g., `feature/add-customer-analysis`)
- `fix/<short-topic>` (e.g., `fix/reconciliation-error`)
- `docs/<short-topic>` (e.g., `docs/update-readme`)
- `test/<short-topic>` (e.g., `test/add-reconcile-edge-cases`)

## 3. Commit Convention

Follow **Conventional Commits**:
- `feat: add monthly sales analysis`
- `fix: resolve Oracle loading issue`
- `docs: update project README`
- `test: add reconciliation tests`
- `ci: configure GitHub Actions`
- `chore: update gitignore exclusions`

## 4. Code Quality & Testing

Before opening a pull request, run linting and unit tests locally:

```powershell
# Lint
.\.venv\Scripts\python.exe -m ruff check .

# Unit tests (no Oracle database required)
.\.venv\Scripts\python.exe -m pytest -m "not integration"
```

If you modify Oracle SQL scripts or database loader code, also run the integration suite against a running Oracle container:

```powershell
.\.venv\Scripts\python.exe -m pytest -m integration
```

## 5. Pull Request Guidelines

- Provide a clear summary of what changed and why.
- Include unit tests for any new cleaning, analysis, or reconciliation behavior.
- Update relevant documentation (`docs/`, `reports/`, or `README.md`) when behavior changes.
- Verify **no secrets** (`.env`, passwords, API keys) and **no large raw/generated datasets** (`data/raw/`, `data/processed/`, `*.pbix`) are staged.
