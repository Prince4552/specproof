"""3-vote model judgment for qualitative requirements (ARCHITECTURE §4.3, §4.7).

Three prompt variants (checklist, adversarial, plain) each judge every qualitative requirement
of the case in one batched call (`JudgeVoteBatch`). A complies/deviates vote counts only when
its quote is located in the document; otherwise it becomes needs_review. The majority (2 of 3)
wins; without a majority the result is needs_review. `decided_by` is always "llm".
"""

from __future__ import annotations

import asyncio
import logging
from collections import Counter
from dataclasses import dataclass, field

from specproof.check.context import DocContext, match_req_id
from specproof.contracts import Requirement, SourceRef, Verdict
from specproof.contracts.llm_io import JudgeVote, JudgeVoteBatch
from specproof.errors import ContractViolationError
from specproof.llm import LLMGateway

log = logging.getLogger(__name__)

JUDGE_PROMPTS = ("judge_checklist", "judge_adversarial", "judge_plain")
OUT_TOKENS_PER_REQ = 70
_VERDICTS = {v.value: v for v in Verdict}


@dataclass
class VerifiedVote:
    prompt: str
    verdict: Verdict
    source: SourceRef | None
    reason: str


@dataclass
class JudgeResult:
    req_id: str
    verdict: Verdict  # majority verdict, or needs_review without a majority
    agreement: float  # votes for the majority / 3
    votes: list[VerifiedVote] = field(default_factory=list)
    evidence: list[SourceRef] = field(default_factory=list)

    @property
    def best_match_score(self) -> float:
        return max((s.match_score for s in self.evidence), default=0.0)


def verify_vote(vote: JudgeVote, prompt: str, ctx: DocContext, pages: list[int]) -> VerifiedVote:
    """A complies/deviates vote needs a located quote; otherwise it is downgraded."""
    verdict = _VERDICTS.get(vote.verdict, Verdict.NEEDS_REVIEW)
    if verdict not in (Verdict.COMPLIES, Verdict.DEVIATES):
        return VerifiedVote(prompt, verdict, None, vote.reason[:200])
    loc = ctx.locate(vote.quote, vote.page, pages) if vote.quote else None
    if loc is None:
        log.info("%s vote on %s dropped to needs_review: quote not located", prompt, vote.req_id)
        return VerifiedVote(prompt, Verdict.NEEDS_REVIEW, None, "quote not located")
    return VerifiedVote(prompt, verdict, ctx.ref(loc), vote.reason[:200])


def tally(req_id: str, votes: list[VerifiedVote]) -> JudgeResult:
    """Majority of three; ties or splits are needs_review."""
    counts = Counter(v.verdict for v in votes)
    if not counts:
        return JudgeResult(req_id, Verdict.NEEDS_REVIEW, 0.0, votes)
    top, n = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0].value))[0]
    verdict = top if n >= 2 else Verdict.NEEDS_REVIEW
    evidence: list[SourceRef] = []
    for v in votes:
        if v.verdict == verdict and v.source is not None and v.source not in evidence:
            evidence.append(v.source)
    return JudgeResult(req_id, verdict, round(n / len(JUDGE_PROMPTS), 4), votes, evidence)


def _view(r: Requirement) -> dict[str, str]:
    return {"req_id": r.req_id, "parameter": r.parameter, "text": " ".join(r.text.split())[:300]}


async def judge(
    reqs: list[Requirement],
    pages: list[int],
    ctx: DocContext,
    gateway: LLMGateway,
) -> dict[str, JudgeResult]:
    """Three batched calls (one per prompt variant) for all `reqs` over `pages`."""
    if not reqs:
        return {}
    blocks = ctx.blocks(pages or ctx.page_numbers)
    if not blocks:
        return {r.req_id: JudgeResult(r.req_id, Verdict.MISSING, 0.0) for r in reqs}
    shown = [b.page for b in blocks if b.page is not None] or ctx.page_numbers[:1]
    max_tokens = min(4096, 150 + OUT_TOKENS_PER_REQ * len(reqs))
    views = [_view(r) for r in reqs]

    async def one(name: str) -> JudgeVoteBatch:
        try:
            return await gateway.parse(
                name,
                JudgeVoteBatch,
                variables={"requirements": views},
                documents=blocks,
                max_tokens=max_tokens,
            )
        except ContractViolationError as exc:  # unusable output: this prompt abstains
            log.warning("%s failed (%s); its votes count as needs_review", name, exc)
            gateway.meter.warn(f"{name}: unusable model output; abstained")
            return JudgeVoteBatch(votes=[])

    outs = await asyncio.gather(*(one(name) for name in JUDGE_PROMPTS))
    wanted = {r.req_id for r in reqs}
    wanted_list = [r.req_id for r in reqs]
    per_req: dict[str, list[VerifiedVote]] = {r.req_id: [] for r in reqs}
    for name, out in zip(JUDGE_PROMPTS, outs, strict=True):
        seen: set[str] = set()
        for vote in out.votes:
            rid = match_req_id(vote.req_id, wanted_list)
            if rid is None or rid in seen:
                continue
            seen.add(rid)
            per_req[rid].append(
                verify_vote(vote.model_copy(update={"req_id": rid}), name, ctx, shown)
            )
        for rid in wanted - seen:  # a prompt that skipped a requirement abstains
            per_req[rid].append(VerifiedVote(name, Verdict.NEEDS_REVIEW, None, "no vote"))
    return {rid: tally(rid, votes) for rid, votes in per_req.items()}
