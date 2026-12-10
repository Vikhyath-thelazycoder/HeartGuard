# 11 · Security and Privacy

> **Authority:** threat model, controls, privacy statement and residual risks. Related decisions: D-08, D-09, D-21. Safety wording: [15](15_MEDICAL_SAFETY_AND_GUIDANCE.md).

---

## 1. Context and assumptions

- Runs locally on a student laptop: FastAPI (`heartguard serve`) bound to `127.0.0.1` and the website served by Vite (dev) or by FastAPI as static files (demo). A public deployment is **not** part of v1; if one is ever made, §9 applies.
- Single user per session; no accounts, no authentication (no requirement for it — adding login would create credentials to protect without protecting anything of value).
- Health-related inputs are treated as sensitive even though they are entered voluntarily and not identifying.
- Training data are de-identified NFHS-5 files obtained under DHS Program terms (no redistribution — never committed or published); re-identification or linkage attempts are prohibited (OQ-03).

## 2. Assets

| Asset | Sensitivity | Where |
|---|---|---|
| User form inputs and results | Sensitive (health-related) | Browser memory + the single API request being processed; never stored |
| Model artifacts (joblib) | Integrity-critical (code execution on load) | `artifacts/` |
| Survey data | Public but governed by terms | `data/` (gitignored) |
| Configs | Integrity | `configs/` (in git) |
| Secrets | None required in v1; future DB URL | Environment / `.env` (gitignored) |

## 3. Threat model (STRIDE-lite)

| Threat | Example | Control | Test |
|---|---|---|---|
| Tampered model artifact → arbitrary code on load | Replaced `model.joblib` | Load only from `artifacts/models/<v>/`; verify SHA-256 against manifest **before** `joblib.load`; never load user-supplied files; no upload feature (D-21) | Hash-mismatch test refuses load |
| Path traversal | `model_version="../../x"` from config | Versions validated with regex `^[a-z0-9][a-z0-9._-]{0,63}$`; resolved path must stay under `artifacts/` | Traversal test |
| Malicious/invalid input | Huge numbers, wrong types, script text | Pydantic validation with bounded numbers and enumerated categories; free text not accepted | Negative input tests |
| XSS via rendering | User text echoed as HTML | No free-text inputs; dynamic values escaped; no `unsafe_allow_html` with dynamic content | Static scan test for `unsafe_allow_html` usage |
| Sensitive data in logs | Logging the input dict | Logging policy (§6); log filter test | Log capture test |
| Data exfiltration to third parties | Analytics / LLM calls | No outbound calls with user data; no analytics scripts; all JS/fonts/3D assets bundled locally (no CDN) | Build test: no external URLs in built assets |
| Cross-site requests to the local API | A malicious website calling `localhost:8000` | Bind 127.0.0.1; CORS allow-list = the HeartGuard origin only; JSON-only endpoints; no state-changing endpoints; request body size limit (16 KB) | CORS + size-limit tests |
| Third-party asset licence violation | Unlicensed 3D heart model or font | Licence recorded in `frontend/ASSETS.md` before use; attribution in footer | Review at T-9.2 |
| Denial of service (local) | Very expensive SHAP | Fixed background size; one explanation per request; timeouts documented | Benchmark |
| Dependency vulnerabilities | Vulnerable package | Pinned versions; `pip-audit` before each release tag | Release checklist |
| Secrets leakage | Committed `.env` | `.gitignore`; `.env.example` with placeholders; review checklist | Pre-commit check (optional `detect-secrets`) |
| Data download integrity | Corrupted/altered zip | HTTPS from cdc.gov; SHA-256 recorded at first download and verified on reuse; record counts verified | Provenance tests |

## 4. Data minimisation

- Collect only the features in the final schema. No names, addresses, phone numbers, email, dates of birth (age group only), location or identifiers.
- Demo profiles are fictional.
- Optional fields accept "Prefer not to say".

## 5. Secret management

- v1 needs no secrets. `.env.example` documents optional settings (`HEARTGUARD_ENV`, `HEARTGUARD_LOG_LEVEL`, `HEARTGUARD_ARTIFACT_DIR`) with non-secret defaults.
- Settings loaded via Pydantic models from environment variables; missing/invalid values fail start-up with a clear message.
- Never commit: API keys, passwords, database URLs with credentials, tokens, any survey extracts or personal health records.

## 6. Logging policy

| Logged | Not logged |
|---|---|
| Event type (`assessment_requested`, `assessment_completed`, `validation_failed`), model version, latency, counts of validation errors by field **name**, reliability status code, exception type + stack trace (with locals disabled) | Field **values**, probabilities tied to inputs, full records, raw exception messages that include values (wrapped first) |

- Pipelines may log aggregate counts and file paths.
- Log location: `logs/heartguard.log` (gitignored), rotating, 7-day retention by default.
- A logging filter redacts any dict/Series payload accidentally passed to the logger; tested.

## 7. File security

- No file uploads in v1. If dataset upload is ever added: allow-list extensions (`.parquet`, `.csv`), max size (e.g., 50 MB), schema validation before use, stored under a random name in a dedicated directory, never executed, never loaded with pickle/joblib.
- All file paths come from config and are resolved against the project root; reject absolute or `..` paths from config values that should be relative.

## 8. Dependency security

- `requirements.txt` fully pinned (generated lock, e.g., with `pip-compile` or `uv pip compile`), `requirements-dev.txt` for dev tools.
- `pip-audit -r requirements.txt` in the release checklist; findings triaged in the PR.
- Update cadence: once per phase or when an advisory affects a dependency; full test suite must pass.
- License review: all mandatory dependencies are permissively licensed open-source projects — confirm in T-1.1 and record in [19](19_CONFIGURATION_AND_SETUP.md).

## 9. Application security (if ever deployed beyond localhost)

Out of v1 scope. Before any shared deployment: reverse proxy with HTTPS, CORS review, rate limiting, no persistent storage of inputs, updated privacy notice, re-run this threat model.

## 10. Privacy statement (shown in app footer link and README)

- **What is collected:** only the answers you enter in the form.
- **Where it is stored:** in the running app's memory for your browser session only; nothing is written to disk.
- **Does data leave the machine?** No. The app makes no outbound calls with your answers and uses no external AI services.
- **Logs:** technical events without your answers.
- **Deletion:** close the tab or press "Clear inputs"; restarting the app clears everything.
- **Remaining limitations:** anyone with access to the running computer could see the screen; browser extensions are outside HeartGuard's control.

## 11. Residual risks

| Risk | Status |
|---|---|
| Users misinterpret the output despite caveats | Mitigated by wording/safety tests; residual |
| Local machine compromise | Out of scope |
| Undiscovered dependency vulnerability | Reduced by pinning + audit |
| WebGL/browser differences | Accepted; static fallback provided |
