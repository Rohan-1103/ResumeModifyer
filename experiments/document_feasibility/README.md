# U00 document reconstruction experiment

Standalone feasibility code, separate from the future application. Read [feasibility_report.md](feasibility_report.md) before interpreting a successful extraction or generated file as supported reconstruction.

Run commands from the repository root in PowerShell. Python 3.12, local Arial fonts, Chromium and Microsoft Word are required to reproduce the complete measured run on Windows. Set `U00_CHROMIUM_EXECUTABLE` to select a particular Chromium executable; otherwise installed Chrome/Edge is located on Windows, or Playwright's installed Chromium is used on other systems. Word is used only for generated synthetic files in an invisible automation instance, with macros and automatic link updates disabled.

## Environment

Use an isolated environment and install [requirements.lock.txt](requirements.lock.txt). It records the exact packages in the verified environment. For a normal Python installation:

```powershell
python -m venv .venv-u00
.\.venv-u00\Scripts\python.exe -m pip install -r experiments/document_feasibility/requirements.lock.txt
```

The actual run used the Python 3.12.14 runtime returned by Codex's workspace dependency loader. Its initial `ensurepip` step failed; the environment was populated with that runtime's `pip --python .venv-u00/Scripts/python.exe install ...` instead. No system Python packages were changed. The installed versions are frozen in the lock file. Native tool versions are recorded in the report; they are not installed by pip.

## Run and verify

```powershell
.\.venv-u00\Scripts\python.exe -m experiments.document_feasibility.run
```

This regenerates the 20 synthetic fixtures, then runs isolated workers with a 60-second limit per fixture. It records extraction classifications, immutable/working snapshots, baseline and modified exports, reopened-content validation, Word renderer metadata, geometric and raster comparisons. Generated candidates remain under `artifacts/corpus`; they are not application downloads. `--fixture table_01` reruns a single existing manifest entry. `--without-word` records missing visual verification and cannot establish full support.

```powershell
.\.venv-u00\Scripts\python.exe -m pytest experiments/document_feasibility/tests -q --basetemp=experiments/document_feasibility/artifacts/pytest-final --cov=experiments.document_feasibility --cov-config=experiments/document_feasibility/pyproject.toml --cov-report=term-missing --cov-report=json:experiments/document_feasibility/artifacts/coverage.json --cov-report=xml:experiments/document_feasibility/artifacts/coverage.xml --junitxml=experiments/document_feasibility/artifacts/tests.xml --tb=short
.\.venv-u00\Scripts\python.exe -m ruff check experiments/document_feasibility
.\.venv-u00\Scripts\python.exe -m ruff format --check experiments/document_feasibility
```

Type checking, from this experiment directory:

```powershell
..\..\.venv-u00\Scripts\python.exe -m mypy --explicit-package-bases . --exclude 'tests|artifacts'
```

On this machine Chromium requires unsandboxed process execution. The final suite launched real Chromium and Word; no mandatory test was skipped or mocked. The overall coverage result excludes test files and includes the CLI/support scripts, even those not exercised by pytest.

## Visual review and evidence

```powershell
.\.venv-u00\Scripts\python.exe -m experiments.document_feasibility.render_for_review --pdftoppm '<absolute path to pdftoppm.exe>'
```

Use the Poppler executable supplied by the workspace dependency loader. Review every page in `review-index.json`; generation alone is not visual approval. The measured run rendered 95 pages from 75 PDFs at 144 DPI and inspected every page. Its review decisions include page-image SHA-256 hashes.

`refresh_measurements` reinspects existing outputs against saved snapshots after validator changes. It does not regenerate documents, and resets visual approval when measurements are refreshed. A fresh run must receive a fresh visual review. The committed [evidence](evidence/README.md) is a snapshot of the measured run, while the ignored `artifacts/` directory contains reproducible exports and images.

## Module responsibilities

- `extract_pdf.py`, `extract_docx.py`: signature/structure/limit checks, extraction and conservative feature classification.
- `models.py`, `guards.py`, `validation.py`: immutable minimal CDM, approved edits, protected-content and immutable-source checks.
- `reconstruct.py`, `export_pdf.py`, `export_docx.py`: escaped positioned HTML, offline Chromium and editable OOXML candidates.
- `render_docx.py`, `render_word.ps1`: real Word PDF/PNG rendering fallback on Windows.
- `generate_fixtures.py`, `measure.py`, `run.py`: independent synthetic expectations, fidelity measurements and bounded corpus trials.
- `tests/`: mandatory U00 cases, regression, security, real renderer and fidelity checks.

PyMuPDF serves extraction and raster comparisons; python-docx/lxml handle native OOXML and secure XML inspection; Playwright controls Chromium; NumPy computes raster statistics; pytest/pytest-cov, Ruff and mypy provide verification. Additional packages in the lock file are dependency requirements of these tools, including the installed PyMuPDF distribution. No model downloads, AI calls, hosted providers, keys or paid inference were used.
