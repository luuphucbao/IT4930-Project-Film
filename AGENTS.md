# Repository Guidelines

## Project Structure & Module Organization

This Python movie analytics monorepo has numbered modules under `src/` (for example, `01_data_pipeline` and `07_collaborative_svd`) and matching suites under `tests/`. Handoff notes and report chapters are in `docs/`; reviewed release bundles are in `deliveries/`. The `data/01_bronze`, `data/02_silver`, and `data/03_gold` directories form the lakehouse stages. Figures and results appear in `outputs/` or module-specific `artifacts/`. Check the module README before changing its data contract.

## Build, Test, and Development Commands

Use Python 3.10-3.12 from the repository root. There is no single build command; run the relevant module entry point.

```powershell
& 'C:\Users\nguye\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe -m pytest tests/test_06_semantic_search -q
.\.venv\Scripts\python.exe -m src.06_semantic_search.run --query "a space adventure"
```

These commands use the Python 3.12 runtime available on this machine, create an environment, install shared dependencies, run all or selected tests, and launch a semantic-search demo. If that runtime moves, use another Python 3.10-3.12 installation to create `.venv`. The demo needs lakehouse data and model dependencies; see `docs/06_p06/README.md`. Other modules may have separate requirement files.

## Coding Style & Naming Conventions

Use four-space indentation for Python, `snake_case` for modules/functions/variables, and `PascalCase` for classes. Keep module numbers in directory names and use descriptive `run_*.py` entry points. Follow nearby import and docstring style. No repository-wide formatter or linter is configured.

## Testing Guidelines

Tests use pytest and files named `test_*.py`. Add tests in the matching numbered `tests/` directory, using small fixtures or synthetic data where possible. Run the affected module suite before opening a PR; run `.\.venv\Scripts\python.exe -m pytest tests -q` when a change spans modules. Data-dependent tests may need the external lakehouse files documented in `README.md`. No coverage threshold is configured.

## Commit & Pull Request Guidelines

Recent commits commonly use `type(scope): summary`, such as `fix(p06): force XeLaTeX`; use `feat`, `fix`, `docs`, `data`, or `chore` with the relevant `pNN` scope. Some older commits use brief free-form messages. In a PR, describe the module and data-contract impact, list tests run, link the relevant issue or handoff document, and attach screenshots or figures for visual output changes.

## Configuration & Data

Keep API keys in local `.env` files and never commit them. Large Parquet/DuckDB datasets and generated model artifacts are generally ignored by Git; use the paths and delivery instructions in the module docs rather than adding them to a commit.

## P04 Box Office Prediction

Read `docs/04_p04/README.md` and `src/04_box_office_prediction/README.md` for the current data, experiments, and handoff status. From Git Bash at the repository root:

```bash
./.venv/Scripts/python.exe -m pip install -r src/04_box_office_prediction/requirements-p04.txt
./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --training-plan
./.venv/Scripts/python.exe -X utf8 -m pytest tests/test_04_box_office_prediction -q
```

Install the root requirements first. The training plan uses time-based folds and validation; it does not evaluate test or save models. Use `--save-training-plan` to save one local bundle, or `--run-revenue` to train both models, save a bundle and create revenue and ROI validation reports in one new output directory. Both refuse to overwrite existing output. Only load trusted bundles with compatible library versions. The current snapshot selects Ridge for revenue and Logistic for ROI; ROI selection and its threshold are recalculated when data changes. ROI is `(revenue - budget) / budget >= 2.5`. The two tasks use separate models.

For updated data, see the P04 README section “Khi nhóm cập nhật dữ liệu”: pass synchronized `--input-root`, `--p03-path`, and `--p02-run`, along with explicit temporal cutoffs and `--fold` values. Input quality and temporal checks must remain enabled. `--baseline-bundle` compares a trusted old bundle against the candidate on the same validation set and never replaces the old bundle; results do not guarantee future performance. New bundles store hashes of training movie keys to detect overlap with validation; historical bundles may lack this evidence and the newer identity-input fingerprints. Changed movie keys can still hide overlap.

P02 features remain `CANDIDATE_UNVERIFIED` and are not certified as available before release. Star Power and franchise are exploratory only. The existing test and validation have been inspected, so do not present them as independent final evaluation. Keep preprocessing inside each training fold, report results as retrospective, and update the P04 READMEs when the workflow changes. `BoxOfficePredictor` accepts raw movie attributes or precomputed P02 features; `predict_one_raw` returns a JSON-ready result. The standalone retrospective delivery is in `deliveries/p04/p04-release-01/`, created by `src.04_box_office_prediction.delivery`; verify its checksum and load only trusted joblib files. Validation reports and budget-scenario plots are local artifacts. Use `--roi-benchmark` for the exploratory six-configuration comparison and `python -m src.04_box_office_prediction.classification_selection --report` for the current bundle's ROI validation report; neither changes the bundle.
