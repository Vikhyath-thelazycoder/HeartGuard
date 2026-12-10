# 14 · Testing Strategy

> **Authority:** test layers, required tests, commands, gates and reporting. AgyLite verification mode is **local-test-first** (no browser/screenshot evidence). **No tests exist yet; no results are claimed.**

---

## 1. Principles

1. Tests are written with (or before) the code they verify; each new behaviour has a test that fails before and passes after.
2. Unit tests use **small synthetic fixtures** shaped like the schema — clearly synthetic, never presented as survey data.
3. Tests that need the real NFHS-5 extracts are marked `requires_data` and skipped (with a visible reason) when `data/processed/` is absent.
4. No test asserts a target accuracy or AUC value. Model tests check behaviour, structure, determinism and methodology.
5. Negative tests are mandatory for validation, security and safety.

## 2. Test layers

| Layer | Marker | Scope | Blocking for |
|---|---|---|---|
| Unit | `unit` | Pure functions, contracts, formatting, config loading | Every merge |
| Data validation | `data` | Pandera schemas, cleaning rules, exclusion guard | Gate B |
| Leakage | `leakage` | L1–L6 automated checks | Gates B, C |
| Model | `model` | Pipeline fit/predict, determinism, artifact round-trip | Gate D |
| Calibration | `calibration` | Split usage, calibrator compatibility, metrics | Gate E |
| Reliability | `reliability` | Validity/plausibility/support behaviour | Gate F |
| Explainability | `explain` | SHAP generation, naming, additivity, failure handling | Gate G |
| What-If | `whatif` | Scenario immutability, rules, Δ maths, disclaimers | Gate H |
| Safety | `safety` | Banned phrases, disclaimers, no binary verdict | Gate I |
| API | `api` | FastAPI `TestClient`: schemas, error codes, CORS, body-size limit, no-logging of bodies | Gates F–J |
| Frontend | (Vitest) | Form validation mirrors API errors, result/What-If rendering, disclaimers present, reduced-motion disables Lenis, no `innerHTML` with dynamic data | Gate J |
| Integration | `integration` | End-to-end on fixture data: ingest → train (tiny) → artifact → app service | Gate J |
| Data-dependent | `requires_data` | Counts, schema on real extracts, final pipeline run | Gates A–E |

## 3. Data validation tests (§21.2)

Valid schema passes; missing required column fails; unexpected target value fails; invalid numeric range (e.g., BMI code 9999) handled per rule; invalid category fails; missing target excluded with reason; empty dataset fails; duplicate record key fails; identical feature rows **not** removed; invalid dtype fails; BMI ×100 scaling correct; expected record count mismatch fails; > 5 % single-rule exclusion stops unless acknowledged.

## 4. Leakage tests (§21.3)

| Test | Method |
|---|---|
| Target in features | Assert feature list ∩ {heart-disease item, its follow-ups, `reported_heart_disease`} = ∅ |
| Identifier/admin leakage | Feature list ∩ analysis-only list = ∅ |
| Direct proxy | Single-feature validation AUC ≥ 0.90 flagged (fixture with planted proxy must be flagged) |
| Preprocessing fitted before split | Fit pipeline on train fixture; assert imputer medians equal train medians, not full-data medians |
| Resampling outside folds | Assert no resampler exists in pipeline (D: no resampling) or, if experiment enabled, only inside `Pipeline` under CV |
| Test data used for threshold / tuning / calibration | Spy on data access: `thresholds.select`, `train`, `calibration.fit` receive frames whose record keys ∩ test keys = ∅ |
| Final evaluation re-run | Second call raises `ReevaluationRefused` |

Plus the **manual leakage review** checklist (L4, L7) recorded in the data-quality report and signed at Gate B.

## 5. Model and calibration tests (§21.4–21.5)

Deterministic configuration (same seed → identical predictions on fixture); training succeeds on fixture; artifact save/load round-trip with hash verification; feature-order consistency between manifest and preprocessor; inference schema enforced; missing artifact → `ArtifactError`; tampered artifact → refused before load; invalid input → validation error, model not called; output structure and probability range [0, 1]; computation time of tiny pipeline under a generous bound (smoke, not a benchmark); calibration workflow fits on calibration split only; calibrator/model version compatibility; missing calibration config → `ConfigError`; ECE/Brier/log-loss functions match hand-computed fixtures.

## 5a. Risk-engine tests (Gate R)

Coefficient checksum; reproduction of ≥ 20 published South-Asia chart cells (lab and non-lab); monotonicity in SBP, cholesterol, age, smoking, diabetes; mg/dL → mmol/L conversion; applicability limits (age < 40 or > 74 → no number); heart-age inverse consistency; What-If deltas; wording safety.

## 6. Reliability tests (§21.6)

Structurally invalid input rejected; valid but unusual input predicted with warning; outside-support input withheld; missing reference profile → assessment disabled; detector failure (P2) handled; unsupported category rejected; no "confidence %" strings.

## 7. Explainability tests (§21.7)

Explanation generated for each model type on fixture; aggregated feature names equal schema names; additivity within 1e-4; explainer unsupported → `ExplanationError` and UI fallback; invalid artifact → error; wording uses templates only.

## 8. What-If tests (§21.8)

Original input unchanged (deep equality before/after); disallowed feature/direction rejected; supported scenario processed; both outputs share `model_version` and pipeline hash; Δ = modified − base; percentage-point formatting ("+4.0 percentage points"); relative change hidden when base < 0.01; disclaimers present in API response and rendered (Vitest).

## 9. Medical safety tests (§21.9)

Scan all user-visible strings (UI modules, `configs/*.yaml` copy, report templates) for the banned list in [15 §3](15_MEDICAL_SAFETY_AND_GUIDANCE.md); assert result view contains no positive/negative label; assert low and high fixture outputs render the same safety panel; assert SHAP text never contains causal verbs list; assert What-If view contains all five disclaimers; assert emergency panel renders even when the model is unavailable.

## 10. Integration tests (§21.10)

1. Fixture pipeline: synthetic raw extract → validation → cleaning → splits → tiny LR/XGBoost training → calibration → artifact → registry load → `AssessmentService.assess()` → `ScenarioService.run()`.
2. Website smoke: API + built site start with fixture artifacts and with artifacts missing (correct empty/error states); WebGL/3D behaviour checked manually in UAT (AgyLite policy: no browser automation for verification).
3. `requires_data`: full pipeline on real extracts (run manually before Gates D/E; records timings).

## 11. User acceptance tests (§21.11)

| UAT | Task for evaluator | Pass condition |
|---|---|---|
| UAT-1 | "Find what HeartGuard predicts and what it cannot do." | Evaluator states target and two limitations within 2 minutes from Overview |
| UAT-2 | "How many records were excluded and why?" | Evaluator finds counts and reasons on the Model & Data page |
| UAT-3 | "Which model was selected and is it calibrated?" | Evaluator finds selection criterion and calibration curve |
| UAT-4 | "Run an assessment for demo profile B and explain the top two contributions." | Evaluator uses non-causal wording shown in app |
| UAT-5 | "Simulate quitting smoking for profile B." | Evaluator reports Δ in percentage points and reads a disclaimer |
| UAT-6 | "Enter an impossible height." | Validation blocks; no number shown |
| UAT-7 | "Where would you go with chest pain?" | Evaluator finds emergency guidance |

Results recorded in `reports/uat/uat_results.md` with evaluator initials and date.

## 12. Commands and reporting

| Purpose | Command |
|---|---|
| Fast suite (every change) | `pytest -m "not slow and not requires_data"` |
| Category | `pytest -m safety` (etc.) |
| Full suite incl. data | `pytest` (with data present) |
| Coverage | `pytest --cov=heartguard --cov-report=term-missing` |
| Lint/format | `ruff check . && ruff format --check .` |
| Types (optional) | `mypy src/heartguard` |
| Dependency audit | `pip-audit -r requirements.txt` |
| AgyLite evidence | `agylite verify` (records commands, exit codes, counts) |

Pass/fail output from pytest (`-ra` summary); failures include fixture IDs, never real survey rows. **Blocking tests:** all markers except `slow` and `requires_data` block merges; `requires_data` tests block the gates listed in §2.
