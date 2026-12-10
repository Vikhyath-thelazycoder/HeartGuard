"""Leakage audit (T-3.3, docs/04 §6).

Automated: L1 target or excluded items in features (blocking), L2 identifier/design or
analysis-only columns in features (blocking), L3 any single feature with ROC-AUC >= 0.90
(warning -> manual review). L5/L6 are enforced by tests in P4-P6. L4 and L7 are manual and
signed at Gate B; the audit lists what to review and the reverse-causation notes.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pandas as pd
from sklearn.metrics import roc_auc_score

from heartguard.config.datasets import FeatureSchema
from heartguard.contracts.data_quality import FeatureAuc, LeakageAudit, LeakageCheck
from heartguard.data import harmonization

AUC_FLAG = 0.90
# Fields each derived feature is computed from (for L1/L2).
DERIVED_INPUTS: dict[str, tuple[str, ...]] = {
    "sex": (),
    "systolic_bp_mean": ("systolic_bp_1", "systolic_bp_2", "systolic_bp_3"),
    "diastolic_bp_mean": ("diastolic_bp_1", "diastolic_bp_2", "diastolic_bp_3"),
    "smokes_tobacco": harmonization.SMOKING,
    "uses_smokeless_tobacco": harmonization.SMOKELESS,
}
REVERSE_CAUSATION: dict[str, str] = {
    "smokes_tobacco": "People told they have heart disease are usually advised to stop smoking, so "
    "current smoking can be lower among cases than before diagnosis; the association is "
    "understated and must not be read as 'smoking protects'.",
    "uses_smokeless_tobacco": "Same as smoking: advice to quit after diagnosis can weaken "
    "the association.",
    "drinks_alcohol": "People with heart disease may stop drinking after diagnosis; the "
    "association can be reversed or weakened.",
    "has_hypertension": "A known cause of heart disease, but also more likely to be diagnosed in "
    "people already seeing a doctor for their heart (detection bias).",
    "has_diabetes": "A known cause of heart disease; diagnosis is also more likely with more "
    "contact with health services (detection bias).",
    "systolic_bp_mean": "Measured after any diagnosis: heart and BP medicines can lower it in "
    "cases (medication items are excluded but their effect remains).",
    "diastolic_bp_mean": "As systolic: treatment after diagnosis can lower measured values.",
    "random_glucose": "Non-fasting and measured after any diagnosis: treatment and diet changes "
    "can lower it in cases.",
    "bmi": "Weight can change after diagnosis (illness or advice to lose weight).",
}


def _raw_variables(schema: FeatureSchema, name: str) -> set[str]:
    names = DERIVED_INPUTS.get(name, (name,))
    variables: set[str] = set()
    for field_name in names:
        for mapping in schema.field(field_name).sources.values():
            if mapping is not None:
                variables.add(mapping.variable)
    return variables


def _feature_auc(frame: pd.DataFrame, feature: str, target: pd.Series) -> FeatureAuc:
    values = frame[feature]
    if not pd.api.types.is_numeric_dtype(values):
        values = values.astype("category").cat.codes.astype(float).where(values.notna())
    known = values.notna() & target.notna()
    if known.sum() < 2 or target[known].nunique() < 2 or values[known].nunique() < 2:
        return FeatureAuc(feature=feature, auc=None, rows_used=int(known.sum()))
    auc = float(roc_auc_score(target[known], values[known]))
    return FeatureAuc(feature=feature, auc=round(max(auc, 1 - auc), 4), rows_used=int(known.sum()))


def run_audit(schema: FeatureSchema, frame: pd.DataFrame) -> LeakageAudit:
    """Audit the model features of the retained frame."""
    features = [feature.name for feature in schema.model_features]
    target_vars = {mapping.variable for mapping in schema.target.sources.values()}
    excluded_vars = {
        variable
        for exclusion in schema.excluded
        for vs in exclusion.variables.values()
        for variable in vs
    }
    l1_hits = sorted(
        name
        for name in features
        if name == schema.target.name
        or _raw_variables(schema, name) & (target_vars | excluded_vars)
    )
    off_limits = {
        field.name for field in schema.fields if field.role in ("key", "design", "analysis")
    }
    l2_hits = sorted(
        name
        for name in features
        if name in off_limits or set(DERIVED_INPUTS.get(name, ())) & off_limits
    )
    target = frame[schema.target.name]
    aucs = tuple(_feature_auc(frame, name, target) for name in features)
    flagged = [a.feature for a in aucs if a.auc is not None and a.auc >= AUC_FLAG]

    checks = (
        LeakageCheck(
            id="L1",
            title="Target and post-outcome items are not features",
            kind="automated",
            status="fail" if l1_hits else "pass",
            detail=f"features using target/excluded items: {l1_hits}"
            if l1_hits
            else "no feature maps to the heart-disease item, its treatment follow-up or any "
            "excluded item",
        ),
        LeakageCheck(
            id="L2",
            title="Identifier, design and analysis-only columns are not features",
            kind="automated",
            status="fail" if l2_hits else "pass",
            detail=f"off-limits columns used: {l2_hits}"
            if l2_hits
            else "no key, survey-design, state, residence, education or wealth column is a feature",
        ),
        LeakageCheck(
            id="L3",
            title=f"No single feature reaches ROC-AUC >= {AUC_FLAG}",
            kind="automated",
            status="warn" if flagged else "pass",
            detail=f"review: {flagged}"
            if flagged
            else "highest single-feature AUC: "
            + str(max((a.auc for a in aucs if a.auc is not None), default=None)),
        ),
        LeakageCheck(
            id="L4",
            title="No feature is asked only after a heart diagnosis",
            kind="manual",
            status="pending",
            detail="Review at Gate B: the condition list (s728a-g / sm627a-g) is asked of every "
            "respondent, "
            "BP and glucose are measured for every eligible respondent; the only heart follow-up "
            "(s728eb / sm627eb, treatment) is excluded.",
        ),
        LeakageCheck(
            id="L5",
            title="Preprocessing is fitted on the training split only",
            kind="automated",
            status="pending",
            detail="Enforced by P4 tests: every learned transformer lives inside the sklearn "
            "Pipeline.",
        ),
        LeakageCheck(
            id="L6",
            title="The test split is used once",
            kind="automated",
            status="pending",
            detail="Enforced by P5/P6 tests and the final-evaluation audit log.",
        ),
        LeakageCheck(
            id="L7",
            title="Reverse-causation register",
            kind="manual",
            status="pending",
            detail="Review the notes per feature at Gate B; they are carried into the model card.",
        ),
    )
    return LeakageAudit(
        feature_schema_version=schema.schema_version,
        checks=checks,
        single_feature_auc=aucs,
        reverse_causation_notes={
            name: REVERSE_CAUSATION[name] for name in features if name in REVERSE_CAUSATION
        },
        created_at=datetime.now(UTC),
    )
