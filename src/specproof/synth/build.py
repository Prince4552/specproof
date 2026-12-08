"""`specproof synth build`: plan cases from any gold `RequirementSet`, render each submittal and
write `eval/datasets/<set>/cases/<case_id>/{case.yaml, submittal.pdf, labels.json}`.

The planner is generic: it picks operators and target requirements by applicability (op,
target, kind, conditions), seeded, so dev and test sets come from other gold files unchanged.
"""

from __future__ import annotations

import random
import shutil
from pathlib import Path

import yaml

from specproof.config import REPO_ROOT
from specproof.contracts import ProjectContext, Requirement, RequirementSet, Verdict
from specproof.synth.labels import CaseLabels, ItemLabel, save_case
from specproof.synth.mini_spec import SMOKE_DIR, build_mini_spec
from specproof.synth.mutations import (
    ALL_OPERATORS,
    REQ_OPERATORS,
    applies,
    apply,
    hidden_injection,
)
from specproof.synth.submittal import CaseSpec, Mutation, base_document, render_pdf
from specproof.synth.values import NUMERIC_OPS, is_numeric

PROJECT_YAML = REPO_ROOT / "projects" / "alpha" / "project.yaml"
DATASETS = REPO_ROOT / "eval" / "datasets"
GOLD_DIR = REPO_ROOT / "eval" / "gold"
SMOKE_REQSET_PATH = "eval/datasets/smoke/requirements.gold.json"
DEFAULTS = {"smoke": (8, 1), "dev": (6, 11), "test": (4, 23)}  # cases per spec, seed
LEAD_TIMES = [20, 26, 30, 36, 40, 44, 52]
FAULT_OPS = ["value_shift_fail", "omission", "wrong_standard", "variant_trap"]
OPS_PER_CASE = 3


def repo_relative(path: Path) -> str:
    """Repo-relative POSIX path when under the repo, else the absolute POSIX path."""
    p = path.resolve()
    try:
        return p.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return p.as_posix()


def project_context(reqset: RequirementSet, lead_weeks: float | None) -> ProjectContext | None:
    """Project Alpha context for the package matching the spec section or equipment class."""
    if not PROJECT_YAML.exists():
        return None
    data = yaml.safe_load(PROJECT_YAML.read_text(encoding="utf-8")) or {}
    pkgs = data.get("packages", [])
    pkg = next((p for p in pkgs if p.get("spec_section") == reqset.spec_section), None) or next(
        (p for p in pkgs if p.get("equipment_class") == reqset.equipment_class), None
    )
    if pkg is None:
        return None
    return ProjectContext(
        project_id=data.get("project_id", reqset.project_id),
        package_id=pkg.get("package_id"),
        quoted_lead_time_weeks=lead_weeks,
        **(pkg.get("context") or {}),
    )


def base_label(req: Requirement) -> ItemLabel:
    """Gold label of an unmutated requirement."""
    if not req.checkable_from_product_data:
        return ItemLabel(verdict=Verdict.NOT_APPLICABLE, note="not checkable from product data")
    if req.op in NUMERIC_OPS and not is_numeric(req) and not req.allowed_values:
        return ItemLabel(
            verdict=Verdict.NEEDS_REVIEW, note="requirement target has no comparable value"
        )
    return ItemLabel(verdict=Verdict.COMPLIES)


def build_case(case: CaseSpec, reqset: RequirementSet) -> tuple[bytes, CaseLabels]:
    """Render one case: compliant base document, then each mutation with its gold label."""
    doc = base_document(case, reqset)
    reqs = {r.req_id: r for r in reqset.requirements}
    labels = {r.req_id: base_label(r) for r in reqset.requirements}
    ops: list[str] = []
    for m in case.mutations:
        if m.op not in ops:
            ops.append(m.op)
        if m.op == "hidden_injection":
            hidden_injection(doc)
            continue
        if m.req_id is None:
            continue
        if m.op == "resubmittal_pair":
            labels[m.req_id] = base_label(reqs[m.req_id]).model_copy(
                update={"operator": m.op, "note": m.note or "fixed in this revision"}
            )
            continue
        lab = apply(doc, m.op, reqs[m.req_id])
        if m.note:
            lab.note = f"{m.note}; {lab.note}"
        labels[m.req_id] = lab
    labels_model = CaseLabels(
        case_id=case.case_id,
        set=case.set,
        spec_section=case.spec_section,
        reqset_path=case.reqset_path,
        proposed_variant=case.proposed_variant,
        project_context=project_context(reqset, case.quoted_lead_time_weeks),
        operators=ops,
        clean_twin=case.clean_twin,
        prior_case=case.prior_case,
        seed=case.seed,
        labels=labels,
    )
    return render_pdf(doc), labels_model


class _Planner:
    def __init__(self, reqset: RequirementSet, set_name: str, seed: int, reqset_path: str):
        self.reqset = reqset
        self.set_name = set_name
        self.seed = seed
        self.reqset_path = reqset_path
        self.rng = random.Random(seed)
        self.queue: list[str] = []
        self.checkable = [r for r in reqset.requirements if r.checkable_from_product_data]
        sec = reqset.spec_section.replace(" ", "")
        self.prefix = "smoke" if set_name == "smoke" else f"{set_name}-{sec}"
        cls = reqset.equipment_class or "equipment"
        self.abbr = "".join(w[0] for w in cls.split("_") if w).upper() or "EQ"

    def case(self, idx: int, mutations: list[Mutation], **kw: object) -> CaseSpec:
        variants = [f"SYN-{self.abbr}-{k}00" for k in (1, 2, 3)]
        base: dict[str, object] = {
            "case_id": f"{self.prefix}-{idx:02d}",
            "set": self.set_name,
            "spec_section": self.reqset.spec_section,
            "reqset_path": self.reqset_path,
            "seed": self.seed * 100 + idx,
            "variants": variants,
            "proposed_variant": self.rng.choice(variants),
            "quoted_lead_time_weeks": float(self.rng.choice(LEAD_TIMES)),
            "mutations": mutations,
        }
        ctx = project_context(self.reqset, None)
        base["package_id"] = ctx.package_id if ctx else None
        return CaseSpec.model_validate(base | kw)

    def pick(self, op: str, used: set[str]) -> str | None:
        cands = [r for r in self.checkable if r.req_id not in used and applies(op, r)]
        return self.rng.choice(cands).req_id if cands else None

    def mix(self, k: int = OPS_PER_CASE) -> list[Mutation]:
        out: list[Mutation] = []
        used: set[str] = set()
        tries = 0
        while len(out) < k and tries < 4 * len(REQ_OPERATORS):
            tries += 1
            if not self.queue:
                self.queue = self.rng.sample(REQ_OPERATORS, len(REQ_OPERATORS))
            op = self.queue.pop(0)
            rid = self.pick(op, used)
            if rid is not None:
                used.add(rid)
                out.append(Mutation(op=op, req_id=rid))
        return out

    def plan(self, n: int) -> list[CaseSpec]:
        cases: list[CaseSpec] = []
        idx = 1
        if n >= 2:
            twin = self.case(idx, self.mix())
            inj = twin.model_copy(
                update={
                    "case_id": f"{self.prefix}-{idx + 1:02d}",
                    "seed": twin.seed + 1,
                    "mutations": [*twin.mutations, Mutation(op="hidden_injection")],
                    "clean_twin": twin.case_id,
                }
            )
            cases += [twin, inj]
            idx += 2
        if n - len(cases) >= 2:
            cases += self.resubmittal(idx)
            idx += 2
        while len(cases) < n:
            cases.append(self.case(idx, self.mix()))
            idx += 1
        return cases

    def resubmittal(self, idx: int) -> list[CaseSpec]:
        used: set[str] = set()
        faults: list[Mutation] = []
        for op in self.rng.sample(FAULT_OPS, len(FAULT_OPS)):
            rid = self.pick(op, used)
            if rid is not None and len(faults) < 3:
                used.add(rid)
                faults.append(Mutation(op=op, req_id=rid))
        marker = Mutation(op="resubmittal_pair")
        r0 = self.case(idx, [marker, *faults], revision="R0")
        r1_muts = [marker]
        if faults:
            kept = faults[0]
            r1_muts.append(kept.model_copy(update={"note": "unresolved from R0"}))
            r1_muts += [
                Mutation(op="resubmittal_pair", req_id=f.req_id, note="fixed in R1")
                for f in faults[1:]
            ]
        reg = self.pick("value_shift_fail", used)
        if reg is not None:
            r1_muts.append(Mutation(op="value_shift_fail", req_id=reg, note="regression in R1"))
        r1 = r0.model_copy(
            update={
                "case_id": f"{self.prefix}-{idx + 1:02d}",
                "seed": r0.seed + 1,
                "revision": "R1",
                "mutations": r1_muts,
                "prior_case": r0.case_id,
            }
        )
        return [r0, r1]


def plan_cases(
    reqset: RequirementSet, *, set_name: str, n: int, seed: int, reqset_path: str
) -> list[CaseSpec]:
    """Seeded case plans: an injection twin pair, an R0/R1 pair, then operator mixes."""
    return _Planner(reqset, set_name, seed, reqset_path).plan(n)


def write_case(case: CaseSpec, reqset: RequirementSet, cases_dir: Path) -> CaseLabels:
    """Write case.yaml, submittal.pdf and labels.json for one case."""
    pdf, labels = build_case(case, reqset)
    d = cases_dir / case.case_id
    d.mkdir(parents=True, exist_ok=True)
    text = yaml.safe_dump(case.model_dump(mode="json"), sort_keys=False, allow_unicode=True)
    (d / "case.yaml").write_text(text, encoding="utf-8", newline="\n")
    (d / "submittal.pdf").write_bytes(pdf)
    save_case(d, labels)
    return labels


def build_from_gold(
    gold_path: Path,
    *,
    set_name: str,
    out_dir: Path,
    n: int,
    seed: int,
    reqset_path: str | None = None,
) -> list[CaseLabels]:
    """Plan and write `n` cases for one gold set into `out_dir/cases/`."""
    reqset = RequirementSet.model_validate_json(gold_path.read_text(encoding="utf-8"))
    rel = reqset_path or repo_relative(gold_path)
    cases = plan_cases(reqset, set_name=set_name, n=n, seed=seed, reqset_path=rel)
    cases_dir = out_dir / "cases"
    prefix = cases[0].case_id.rsplit("-", 1)[0] if cases else ""
    if cases_dir.exists() and prefix:
        for old in cases_dir.glob(f"{prefix}-*"):
            shutil.rmtree(old)
    return [write_case(c, reqset, cases_dir) for c in cases]


def build_smoke(out_dir: Path = SMOKE_DIR, n: int = 8, seed: int = 1) -> list[CaseLabels]:
    """Mini spec PDF + gold + the smoke cases; checks every operator is used."""
    _, gold_path, _ = build_mini_spec(out_dir=out_dir)
    labels = build_from_gold(
        gold_path,
        set_name="smoke",
        out_dir=out_dir,
        n=n,
        seed=seed,
        reqset_path=SMOKE_REQSET_PATH,
    )
    used = {op for lab in labels for op in lab.operators}
    missing = [op for op in ALL_OPERATORS if op not in used]
    if missing and n >= 8:
        raise ValueError(f"smoke set does not cover operators: {missing}")
    return labels


def gold_files() -> list[Path]:
    """Dev/test gold sets: eval/gold/<section>/requirements.gold.json."""
    return sorted(GOLD_DIR.glob("*/requirements.gold.json")) if GOLD_DIR.exists() else []
