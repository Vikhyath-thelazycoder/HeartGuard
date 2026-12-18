"""``heartguard`` command line.

Commands are added by the task that implements them (docs/19 §5).
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from heartguard.config import Settings, load_settings
from heartguard.config.datasets import load_dataset_sources, load_feature_schema
from heartguard.data import cleaning, ingestion
from heartguard.errors import ConfigError, HeartGuardError
from heartguard.observability import configure_logging


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="heartguard", description="HeartGuard pipeline commands.")
    commands = parser.add_subparsers(dest="command", required=True)

    data = commands.add_parser("data", help="Register and extract raw survey files.")
    data_commands = data.add_subparsers(dest="data_command", required=True)

    register = data_commands.add_parser(
        "register", help="Checksum a downloaded archive and copy it into data/raw."
    )
    register.add_argument("--source", required=True, help="Source id from dataset_sources.yaml.")
    register.add_argument("--file", required=True, type=Path, help="Downloaded zip archive.")

    extract = data_commands.add_parser(
        "extract", help="Extract feature-schema columns of registered sources to Parquet."
    )
    extract.add_argument(
        "--source",
        action="append",
        help="Source id to extract (repeatable). Default: every configured source.",
    )
    data_commands.add_parser(
        "clean", help="Clean and harmonize the extracts into data/processed/model_frame.parquet."
    )
    data_commands.add_parser(
        "split", help="Assign train/validation/calibration/test splits (data/processed/)."
    )
    data_commands.add_parser(
        "merge", help="Merge every dataset in merged_dataset.yaml into one source-tagged table."
    )

    train = commands.add_parser("train", help="Train, compare and select candidate models (P5).")
    train_commands = train.add_subparsers(dest="train_command", required=True)
    run = train_commands.add_parser(
        "run", help="Tune and score candidates; write reports/experiments/."
    )
    run.add_argument("--candidate", action="append", help="Only this candidate (repeatable).")
    run.add_argument("--max-rows", type=int, help="Trial run on a subsample (never selectable).")
    select = train_commands.add_parser(
        "select", help="Freeze the best candidate in model_config.yaml."
    )
    select.add_argument("--run-id", help="Training run to select from (default: latest).")
    train_commands.add_parser(
        "verify", help="Re-score the frozen model to confirm reproducibility."
    )

    model = commands.add_parser("model", help="Build and register the calibrated model (P6).")
    model_commands = model.add_subparsers(dest="model_command", required=True)
    model_commands.add_parser("build", help="Refit, calibrate, set thresholds, register.")

    evaluate = commands.add_parser("evaluate", help="Final evaluation on the test split (once).")
    evaluate_commands = evaluate.add_subparsers(dest="evaluate_command", required=True)
    final = evaluate_commands.add_parser(
        "final", help="Evaluate a model version on the test split."
    )
    final.add_argument("--model-version", help="Default: the most recently built model.")
    final.add_argument(
        "--allow-reevaluation",
        action="store_true",
        help="Run again for a version already evaluated (recorded in the report).",
    )

    report = commands.add_parser("report", help="Build reports from processed data.")
    report_commands = report.add_subparsers(dest="report_command", required=True)
    report_commands.add_parser(
        "data-quality", help="Write reports/data_quality/ (data quality + leakage audit)."
    )
    card = report_commands.add_parser("model-card", help="Write the model card from the reports.")
    card.add_argument("--model-version", help="Default: the active model.")

    serve = commands.add_parser("serve", help="Run the local API and website on 127.0.0.1.")
    serve.add_argument("--port", type=int, help="Port (default: configs/app_config.yaml).")

    cohort = commands.add_parser("cohort", help="Simulated Indian cohort (P14, docs/26 §8).")
    cohort_commands = cohort.add_subparsers(dest="cohort_command", required=True)
    generate = cohort_commands.add_parser(
        "generate", help="Generate, check and write a cohort to data/simulated/<name>/."
    )
    generate.add_argument("--name", default="main", help="Cohort name (default: main).")
    generate.add_argument(
        "--people", type=int, help="Sample size override (tests, pilots; marked as a sample)."
    )
    generate.add_argument("--corr-scale", type=float, default=1.0, help="Sensitivity (D-053).")
    generate.add_argument("--mi-share-shift", type=float, default=0.0, help="Sensitivity.")
    validate = cohort_commands.add_parser(
        "validate", help="Compare a written cohort with its targets (reports/cohort/)."
    )
    validate.add_argument("--name", default="main", help="Cohort name (default: main).")
    fit = cohort_commands.add_parser(
        "train", help="Fit, select and calibrate the 10-year models (P15; no test data)."
    )
    final = cohort_commands.add_parser(
        "evaluate", help="Score the selected 10-year model once on the test split."
    )
    for sub_parser in (fit, final):
        sub_parser.add_argument(
            "--landmark",
            type=int,
            default=0,
            help="Predict from the visit at this year (see landmarks in cohort_model.yaml).",
        )
    final.add_argument("--model-version", help="Model version (default: latest).")
    final.add_argument(
        "--allow-reevaluation", action="store_true", help="Overwrite an earlier test evaluation."
    )
    validate.add_argument(
        "--sensitivity-people",
        type=int,
        default=200_000,
        help="People per sensitivity run; 0 skips them.",
    )
    iot = commands.add_parser("iot", help="IoT device simulator (P18, docs/28 §11).")
    iot_commands = iot.add_subparsers(dest="iot_command", required=True)
    iot_commands.add_parser("scenarios", help="List simulator scenarios and expected results.")
    simulate = iot_commands.add_parser(
        "simulate", help="Emit a scenario's Bluetooth frames as JSON lines."
    )
    simulate.add_argument("--scenario", required=True, help="Scenario name (see `iot scenarios`).")
    simulate.add_argument("--seed", type=int, default=0, help="Noise seed (default 0).")
    simulate.add_argument("--out", type=Path, help="Write to this file instead of stdout.")
    fixtures = iot_commands.add_parser(
        "fixtures", help="Write every scenario to the shared fixture the app's engine tests replay."
    )
    fixtures.add_argument(
        "--out", type=Path, default=Path("tests/fixtures/iot/scenarios.json"), help="Output file."
    )
    validate_iot = iot_commands.add_parser(
        "validate", help="T-18.10: write reports/iot/validation.md from measured data."
    )
    validate_iot.add_argument(
        "--data", type=Path, default=Path("reports/iot/data"), help="Folder with the CSV files."
    )
    validate_iot.add_argument(
        "--out", type=Path, default=Path("reports/iot"), help="Folder for validation.md/.json."
    )
    ecg = commands.add_parser("ecg", help="PhysioNet ECG screening model")
    ecg.add_argument(
        "ecg_command", choices=["download", "prepare", "train", "evaluate", "external", "export"]
    )
    survival = commands.add_parser(
        "survival", help="P19 real multi-year risk (NHANES + linked mortality, docs/02 §12)."
    )
    survival_commands = survival.add_subparsers(dest="survival_command", required=True)
    survival_commands.add_parser(
        "download", help="Fetch the public NHANES, NHANES III and mortality files to data/raw/."
    )
    survival_commands.add_parser(
        "prepare", help="Harmonise, apply the population, write reports/survival/counts.md."
    )
    for name, text in (
        ("train", "Fit Cox and XGBoost, select on validation, calibrate."),
        ("evaluate", "Score the selected model once on the test split."),
        ("external", "Score the selected model once on NHANES III (external check)."),
        ("recalibrate", "Indian recalibration from configs/survival.yaml india rates."),
        ("export", "Write the Cox model as JSON for the app and the API."),
    ):
        sub = survival_commands.add_parser(name, help=text)
        sub.add_argument("--outcome", default="heart", help="heart, heart_stroke or all_cause.")
        sub.add_argument(
            "--features",
            default="office" if name in ("recalibrate", "export") else "laboratory",
            help="Feature set: laboratory or office.",
        )
        if name in ("evaluate", "external"):
            sub.add_argument("--model-version", default=None)
            sub.add_argument("--allow-reevaluation", action="store_true")
        if name == "export":
            sub.add_argument(
                "--out",
                type=Path,
                default=Path("android/app/src/main/assets/survival_model.json"),
                help="Output JSON (the app reads this file; the API reads artifacts/).",
            )
    return parser


def _serve(settings: Settings, args: argparse.Namespace) -> None:
    import uvicorn

    from heartguard.api.app import create_app

    api = settings.app.api
    port = args.port or api.port
    print(f"HeartGuard running at http://{api.host}:{port}  (Ctrl+C to stop)")
    uvicorn.run(create_app(settings), host=api.host, port=port, log_level="warning")


def _register(settings: Settings, args: argparse.Namespace) -> None:
    sources = load_dataset_sources(settings)
    record = ingestion.register_source(settings, sources, args.source, args.file)
    print(f"registered {record.source_id}")
    print(f"  member  {record.archive_member}")
    print(f"  bytes   {record.bytes}")
    print(f"  sha256  {record.sha256}")


def _clean(settings: Settings) -> None:
    manifest = cleaning.build_model_frame(
        settings, load_dataset_sources(settings), load_feature_schema(settings)
    )
    print(f"cleaned -> data/processed/{manifest.output_file}")
    print(f"  input rows   {manifest.input_rows} (total {manifest.input_total})")
    print(f"  excluded     {manifest.exclusions}")
    print(f"  retained     {manifest.retained_rows} {manifest.retained_by_file}")
    print(f"  target       {manifest.target_counts}")
    for link in manifest.links:
        print(
            f"  link         {link.source_id} -> {link.into}: {link.status} "
            f"({link.rows_matched} of {link.rows_in_target} matched)"
        )
    print(f"  features     {', '.join(manifest.model_features)}")


def _split(settings: Settings) -> None:
    from heartguard.config.model_config import load_model_config
    from heartguard.data import splitting

    manifest = splitting.build_splits(
        settings, load_feature_schema(settings), load_model_config(settings)
    )
    print(f"split {manifest.split_id} -> data/processed/{manifest.output_file}")
    print(f"  rows {manifest.rows}, overall prevalence {manifest.overall_prevalence_pct}%")
    for c in manifest.counts:
        if c.group == "all":
            print(
                f"  {c.split:12s} {c.rows:7d} rows  {c.positives:5d} positives  {c.prevalence_pct}%"
            )
    print(
        f"  selection    {manifest.selection_method} "
        f"(smallest split has {manifest.smallest_split_positives} positives)"
    )
    print(f"  held-out states {list(manifest.heldout_states)} ({manifest.heldout_state_rows} rows)")


def _train(settings: Settings, args: argparse.Namespace) -> None:
    from heartguard.config.model_config import load_model_config
    from heartguard.models import train

    schema = load_feature_schema(settings)
    config = load_model_config(settings)
    if args.train_command == "run":
        result = train.run_training(settings, schema, config, args.candidate, args.max_rows)
        print(f"run {result.run_id} -> reports/experiments/{result.run_id}/")
        print(
            f"  rows {result.rows_used} ({result.positives} positives), {result.selection_method}"
        )
        print(
            f"  {'candidate':18s} {'log loss':>9s} {'ROC-AUC':>8s} {'PR-AUC':>7s} {'Brier':>8s}"
            f" {'ECE':>7s} {'time s':>7s}"
        )
        for row in result.rows:
            m = row.metrics
            if m is None:
                print(f"  {row.candidate:18s} FAILED (see its record)")
                continue
            print(
                f"  {row.candidate:18s} {m.log_loss:9.5f} {m.roc_auc or 0:8.4f} "
                f"{m.pr_auc or 0:7.4f} {m.brier:8.5f} {m.ece:7.5f} {row.duration_seconds:7.0f}"
            )
        print(f"  majority-class accuracy {result.majority_class_accuracy:.4f}")
    elif args.train_command == "select":
        selected = train.select_model(settings, config, args.run_id)
        print(f"selected {selected.name} (run {selected.run_id}) -> configs/model_config.yaml")
        print(f"  {selected.reason}")
        print(f"  params {selected.params}")
    else:
        recorded, rerun = train.verify_reproducible(settings, schema, config)
        same = abs(recorded - rerun) <= 1e-4
        print(
            f"recorded log loss {recorded:.6f}, re-run {rerun:.6f}: "
            f"{'REPRODUCED' if same else 'DIFFERENT'}"
        )


def _model_build(settings: Settings) -> None:
    from heartguard.config.model_config import load_model_config
    from heartguard.models import build

    manifest, report = build.build_model(
        settings, load_feature_schema(settings), load_model_config(settings)
    )
    print(f"registered {manifest.model_version} -> artifacts/models/{manifest.model_version}/")
    print(f"  algorithm   {manifest.algorithm} on {manifest.training_rows} rows")
    for c in report.candidates:
        print(f"  calibrator  {c.method:9s} log loss {c.cv_log_loss:.6f}  ECE {c.cv_ece:.5f}")
    print(f"  chosen      {report.method} (ECE {report.before.ece:.5f} -> {report.after.ece:.5f})")
    for t in report.thresholds:
        print(
            f"  {t.name:9s} {t.threshold:.4f}  sensitivity {t.sensitivity:.3f}  "
            f"specificity {t.specificity:.3f}"
        )
    print("  next: heartguard evaluate final")


def _evaluate_final(settings: Settings, args: argparse.Namespace) -> None:
    from heartguard.config.model_config import load_model_config
    from heartguard.models import evaluate, registry

    version = args.model_version or max(
        (v["version"] for v in registry.versions(settings)), default=None
    )
    if version is None:
        print("error: no registered model; run `heartguard model build` first", file=sys.stderr)
        raise SystemExit(1)
    report = evaluate.final_evaluation(
        settings,
        load_feature_schema(settings),
        load_model_config(settings),
        version,
        allow_reevaluation=args.allow_reevaluation,
    )
    print(f"final evaluation of {version} -> reports/final_evaluation/{version}/ (now ACTIVE)")
    print(f"  test rows {report.test_rows} ({report.test_positives} positives)")
    for m in report.metrics:
        print(
            f"  {m.name:24s} {m.value if m.value is not None else '—':>10}  "
            f"[{m.ci_low} – {m.ci_high}]"
        )
    if report.heldout_states:
        h = report.heldout_states
        print(f"  held-out states ROC-AUC {h.metrics.roc_auc} on {h.evaluation_rows} rows")


def _report_data_quality(settings: Settings) -> None:
    from heartguard.reporting.data_quality_report import build_report

    report = build_report(settings, load_dataset_sources(settings), load_feature_schema(settings))
    print("wrote reports/data_quality/data_quality.json, data_quality.md, leakage_audit.json")
    print(f"  usable labelled records {report.usable_labelled_records}")
    for t in report.target:
        print(
            f"  heart disease yes ({t.group}) {t.positive} = {t.positive_pct}% "
            f"(weighted {t.weighted_positive_pct}%)"
        )
    for check in report.leakage.checks:
        print(f"  {check.id} {check.status:8s} {check.title}")
    for warning in report.warnings:
        print(f"  warning: {warning}")


def _extract(settings: Settings, args: argparse.Namespace) -> None:
    sources = load_dataset_sources(settings)
    schema = load_feature_schema(settings)
    source_ids = args.source or [source.id for source in sources.sources]
    for source_id in source_ids:
        linked = not args.source and schema.link_for(source_id) is not None
        if linked and not ingestion.is_registered(settings, sources.get(source_id)):
            print(f"skipped {source_id}: linked file not registered yet")
            continue
        manifest = ingestion.extract_source(settings, sources, schema, source_id)
        check = manifest.count_check
        print(f"extracted {manifest.source_id} -> data/interim/{manifest.output_file}")
        print(f"  rows        {manifest.row_count} (published {check.expected}: {check.status})")
        print(f"  unique keys {manifest.key_unique} ({manifest.duplicate_key_rows} duplicates)")
        print(f"  target      {manifest.target_value_counts}")
        print(f"  peak memory {manifest.peak_rss_bytes / 1e9:.2f} GB")
        print(f"  time        {manifest.elapsed_seconds:.0f} s")


def _merge(settings: Settings) -> None:
    from heartguard.config.merge_config import load_merge_config
    from heartguard.data.merge import merge_sources

    manifest = merge_sources(settings, load_merge_config(settings))
    print(f"merged {manifest.rows:,} rows -> data/{manifest.output}")
    for source_id, count in manifest.sources.items():
        print(f"  {source_id:18s} {count.kind:9s} {count.rows:>10,} rows")


def _cohort_model(settings: Settings, args: argparse.Namespace) -> None:
    from heartguard.cohort import evaluate

    if args.cohort_command == "train":
        record = evaluate.train(settings, args.landmark)
        print(f"trained {record['version']} -> artifacts/cohort_models/{record['version']}/")
        window = record["window_years"]
        print(f"  landmark year {record['landmark']}, window {window} years")
        print(f"  {'model':18s} {'int. Brier':>10s} {'AUC':>8s} {'C-index':>8s} {'O/E':>7s}")
        for name, s in record["validation"].items():
            mark = "  <- selected" if name == record["selected"] else ""
            print(
                f"  {name:18s} {s['integrated_brier']:10.6f} {s['auc_10y']:8.4f} "
                f"{s['c_index']:8.4f} {s['calibration']['o_e']:7.4f}{mark}"
            )
        print(f"  recalibrated: {record['calibration_split']['recalibrated']}")
        print(f"  next: heartguard cohort evaluate --landmark {record['landmark']}")
        return
    report = evaluate.evaluate(
        settings,
        landmark=args.landmark,
        version=args.model_version,
        allow_reevaluation=args.allow_reevaluation,
    )
    sel, who = report["selected_model"], report["who_comparison"]
    print(
        f"evaluated {report['model_version']} on {report['test_people']:,} test people "
        "-> reports/cohort/"
    )
    for key in ("c_index", "auc_10y", "o_e", "calibration_slope", "mae_vs_true_risk"):
        print(
            f"  {key:20s} {sel[key]['estimate']:.4f} "
            f"[{sel[key]['ci_low']:.4f}-{sel[key]['ci_high']:.4f}]"
        )
    if who:
        w, m = who["who_2019_south_asia"], who["selected_model"]
        print(f"  WHO vs model on {who['rows']:,} people aged 40-74:")
        for key in ("c_index", "auc_10y", "o_e", "mae_vs_true_risk"):
            print(f"    {key:18s} WHO {w[key]['estimate']:.4f}  model {m[key]['estimate']:.4f}")


def _cohort(settings: Settings, args: argparse.Namespace) -> None:
    from heartguard.cohort import store, validation
    from heartguard.config.cohort_config import load_cohort_config

    if args.cohort_command in ("train", "evaluate"):
        _cohort_model(settings, args)
        return
    config = load_cohort_config(settings)
    if args.cohort_command == "generate":
        manifest = store.generate_and_write(
            settings,
            config,
            args.name,
            n_people=args.people,
            corr_scale=args.corr_scale,
            mi_share_shift=args.mi_share_shift,
        )
        print(f"generated {manifest.label} -> data/simulated/{manifest.name}/")
        for key, record in manifest.files.items():
            print(f"  {key:9s} {record.rows:>10,} rows  sha256 {record.sha256[:16]}")
        print(f"  outcomes  {manifest.outcome_counts}")
        print(
            f"  time {manifest.elapsed_seconds:.0f} s, "
            f"peak memory {manifest.peak_rss_bytes / 1e9:.2f} GB"
        )
        print("  next: heartguard cohort validate")
        return
    stored = store.read_cohort(settings, args.name)
    report = validation.build_report(
        settings, config, stored, sensitivity_people=args.sensitivity_people or None
    )
    s = report.summary
    print(f"validated {report.label} -> reports/cohort/")
    print(f"  {s['pass']} pass, {s['explained']} explained, {s['fail']} fail")
    for check in report.checks:
        if check.status == "fail":
            print(
                f"  FAIL {check.name} {check.group}: target {check.target}, got {check.generated}"
            )
    if s["fail"]:
        raise SystemExit(1)


def _iot(settings: Settings, args: argparse.Namespace) -> None:
    import json

    from heartguard.config.iot_config import load_iot_config
    from heartguard.iot.simulator import SCENARIOS, fixture, simulate

    if args.iot_command == "validate":
        from datetime import datetime

        from heartguard.iot.validation import build_report, render, to_json

        if not args.data.is_dir():
            raise ConfigError(f"No data folder {args.data}; see reports/iot/README.md")
        report = build_report(args.data)
        if report.fake and args.out.resolve() == Path("reports/iot").resolve():
            raise ConfigError("Fake data cannot be written to reports/iot/validation.md")
        args.out.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z")
        (args.out / "validation.md").write_text(render(report, stamp), encoding="utf-8")
        (args.out / "validation.json").write_text(
            json.dumps(to_json(report), indent=1, default=str) + "\n", encoding="utf-8"
        )
        print(f"wrote {args.out / 'validation.md'}")
        for name in report.missing:
            print(f"  not measured yet: {name}")
        return
    if args.iot_command == "fixtures":
        data = fixture(load_iot_config(settings))
        args.out.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {len(data['runs'])} scenario runs -> {args.out}")  # type: ignore[arg-type]
        return
    if args.iot_command == "scenarios":
        for name, spec in SCENARIOS.items():
            sign = f" ({spec.sign})" if spec.sign else ""
            print(f"  {name:16s} {spec.action:12s}{sign:16s} {spec.description}")
        return
    if args.scenario not in SCENARIOS:
        print(f"error: unknown scenario {args.scenario!r}", file=sys.stderr)
        raise SystemExit(1)
    scenario = simulate(args.scenario, load_iot_config(settings), args.seed)
    if args.out:
        args.out.write_text(scenario.to_jsonl() + "\n", encoding="utf-8")
        print(f"wrote {len(scenario.deliveries)} frames -> {args.out}")
    else:
        print(scenario.to_jsonl())


def _survival(settings: Settings, args: argparse.Namespace) -> None:
    import json

    from heartguard.config.survival_config import load_survival_config
    from heartguard.survival import harmonise, model, sources

    config = load_survival_config(settings)
    cmd = args.survival_command
    if cmd == "download":
        manifest = sources.download(config, settings.data_dir)
        print(f"{len(manifest)} files in data/raw/survival/ (sha256 in manifest.json)")
        print("  next: heartguard survival prepare")
        return
    if cmd == "prepare":
        summary = harmonise.prepare(settings, config)
        for name, s in summary["surveys"].items():
            print(
                f"{name}: {s['people']:,} people, {s['deaths']:,} deaths, "
                f"{s['heart_disease_deaths']:,} from heart disease"
            )
            print(f"  complete: {s['complete_by_feature_set']}")
        print("  wrote reports/survival/counts.md; next: heartguard survival train")
        return
    outcome, features = args.outcome, args.features
    if cmd == "train":
        record = model.train(settings, outcome, features)
        print(
            f"trained {record['version']} on {record['people']:,} people "
            f"({record['dropped_incomplete']:,} incomplete rows dropped)"
        )
        for name, s in record["validation"].items():
            mark = "  <- selected" if name == record["selected"] else ""
            ten = s["horizons"][-1]
            print(
                f"  {name:18s} int. Brier {s['integrated_brier']:.6f}  10y C {ten['c_index']:.4f}"
                f"  10y O/E {ten['calibration']['o_e']:.3f}{mark}"
            )
        print(f"  recalibrated: {record['calibration_split']['recalibrated']}")
        print(f"  next: heartguard survival evaluate --outcome {outcome} --features {features}")
        return
    if cmd in ("evaluate", "external"):
        run = model.evaluate if cmd == "evaluate" else model.external
        report = run(
            settings,
            outcome,
            features,
            version=args.model_version,
            allow_reevaluation=args.allow_reevaluation,
        )
        print(f"{report['split']}: {report['people']:,} people, {report['events']:,} events")
        for h in report["horizons"]:
            print(
                f"  {h['years']:>4} y  C {h['c_index']['estimate']:.4f} "
                f"[{h['c_index']['ci_low']}-{h['c_index']['ci_high']}]  "
                f"O/E {h['o_e']['estimate']:.3f}  slope {h['calibration_slope']['estimate']:.3f}"
            )
        return
    if cmd == "recalibrate":
        report = model.recalibrate_india(settings, outcome, features)
        print(f"Indian ratios ({report['india_source']}, {report['india_year']}):")
        for sex, bands in report["ratios"].items():
            print(f"  {sex:6s} " + "  ".join(f"{b} {r}" for b, r in bands.items()))
        return
    payload = model.export(settings, outcome, features)
    text = json.dumps(payload, indent=1) + "\n"
    served = model.export_path(settings, outcome, features)  # read by the API
    for target in (args.out, served):
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    print(f"exported {payload['version']} -> {args.out} and {served}")


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI; returns the process exit code."""
    args = _build_parser().parse_args(argv)
    try:
        settings = load_settings()
        configure_logging(settings.runtime.log_level, settings.logs_dir)
        if args.command == "data" and args.data_command == "register":
            _register(settings, args)
        elif args.command == "data" and args.data_command == "extract":
            _extract(settings, args)
        elif args.command == "data" and args.data_command == "clean":
            _clean(settings)
        elif args.command == "data" and args.data_command == "split":
            _split(settings)
        elif args.command == "data" and args.data_command == "merge":
            _merge(settings)
        elif args.command == "train":
            _train(settings, args)
        elif args.command == "report" and args.report_command == "data-quality":
            _report_data_quality(settings)
        elif args.command == "report" and args.report_command == "model-card":
            from heartguard.reporting.model_card import write_model_card

            write_model_card(settings, load_feature_schema(settings), args.model_version)
            print("wrote reports/final_evaluation/model_card.md")
        elif args.command == "model":
            _model_build(settings)
        elif args.command == "evaluate":
            _evaluate_final(settings, args)
        elif args.command == "serve":
            _serve(settings, args)
        elif args.command == "cohort":
            _cohort(settings, args)
        elif args.command == "iot":
            _iot(settings, args)
        elif args.command == "ecg":
            from heartguard.ecg.workflow import run

            run(settings, args.ecg_command)
        elif args.command == "survival":
            _survival(settings, args)
    except HeartGuardError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
