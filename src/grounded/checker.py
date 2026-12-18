"""A conservative offline baseline and shared checks for model decisions."""

import re

from .models import Batch, CheckError, Decision, Finding, Report, Request


def split(text: str, *, policy=False) -> list[str]:
    boundary = r"[;\n]+|(?<=[.!?])\s+"
    parts = re.split(boundary, text)
    if not policy:
        parts = [piece for part in parts for piece in split_clauses(part)]
    return [p.strip() for p in parts if any(c.isalnum() for c in p)]


def split_clauses(sentence):
    """Keep conditional introductions attached and split independent refund claims."""
    sentence = sentence.strip()
    if re.match(
        r"^(?:if|unless|when|provided|after|before|for|within)\b", sentence, re.I
    ):
        return [sentence]
    subject = (
        r"(?:we|you|u|they|the customer|customers?|refunds?|returns?|the shop|lamps?)"
    )
    verb = r"(?:give|offer|pay|take|receive|get|can|cannot|may|will|must|is|are|do|have|send|provide)s?"
    boundary = rf",\s+(?:and|but)\s+|(?:,\s*|\s+(?:and|but)\s+)(?={subject}\s+{verb}\b)"
    if re.search(r"\breturns?\b", sentence, re.I):
        # Keep the qualifier verbatim so the model sees the scope of eligibility.
        boundary += r"|,\s*(?=(?:even |also )?(?:with|including|for) (?:an? )?(?:used|unused|engraved|opened)\b)"
    pieces = re.split(boundary, sentence, flags=re.I)
    if len(pieces) > 1 and not re.search(rf"\b{verb}\b", pieces[0], re.I):
        pieces[:2] = [", ".join(pieces[:2])]
    return pieces


def normalize(text):
    return " ".join(text.lower().split()).rstrip(".!")


def terms(text):
    return {
        w.removesuffix("s") if len(w) > 3 else w
        for w in re.findall(r"[a-z]+", text.lower())
    } - set("a an and are be by can for has in is may of on the to within".split())


def conflict(a, b):
    # Only compare simple, fixed durations in an otherwise identical sentence.
    duration = r"^refunds take (\d+) business days$"
    x, y = re.match(duration, a), re.match(duration, b)
    if x and y and x[1].lstrip("0") != y[1].lstrip("0"):
        return True
    return any(
        " cannot " in s and s.replace(" cannot ", " can ") == t
        for s, t in ((a, b), (b, a))
    )


def offline(claims, policy):
    def decide(i, claim):
        a = normalize(claim)
        for j, line in enumerate(policy):
            if a == normalize(line):
                return Decision(claim_id=i, verdict="SUPPORTED", evidence_id=j)
            if conflict(a, normalize(line)):
                return Decision(claim_id=i, verdict="CONTRADICTED", evidence_id=j)
        related = any(terms(claim) & terms(line) for line in policy)
        return Decision(
            claim_id=i,
            verdict="UNSUPPORTED" if related else "OFF_TOPIC",
            evidence_id=None,
        )

    return Batch(decisions=[decide(i, c) for i, c in enumerate(claims)])


def quantities(text):
    return re.findall(
        r"\d+(?:[.,–-]\d+)*(?:%|\s+(?:business )?(?:days?|hours?|weeks?|months?))?",
        text.lower(),
    )


def timing_matches(claim, evidence):
    values = quantities(claim)
    if set(values) <= set(quantities(evidence)):
        return True
    # An event inside a window is different from a claim about its length.
    limit = re.search(r"\bwithin (\d{1,5}) days\b", evidence)
    day = re.search(
        r"\b(?:on )?day (\d{1,5})\b|\b(?:on|in|after) (\d{1,5}) days?\b", claim
    )
    if not limit or not day or len(values) != 1:
        return False
    if not all(re.search(r"\breturn(?:ed|s|ing)?\b", s) for s in (claim, evidence)):
        return False
    if re.search(r"\b(?:refunds?|deadline|window|only|business|within|limit)\b", claim):
        return False
    return int(day[1] or day[2]) <= int(limit[1])


def polarity(text):
    return bool(re.search(r"\b(?:no|not|never|cannot|without)\b|n['’]t\b", text))


def validate(batch, claims, policy):
    if [d.claim_id for d in batch.decisions] != list(range(len(claims))):
        raise ValueError("Missing, reordered or duplicate claims")
    results = []
    for d, claim in zip(batch.decisions, claims, strict=True):
        j = d.evidence_id
        evidence = None
        if d.verdict in ("SUPPORTED", "CONTRADICTED"):
            if j is None or not 0 <= j < len(policy):
                raise ValueError("Missing citation")
            evidence = policy[j]
            a, b = normalize(claim), normalize(evidence)
            condition = bool(re.search(r"\bused\b", a) and re.search(r"\bunused\b", b))
            if a != b and not terms(a) & terms(b) and not condition:
                raise ValueError("Unrelated citation")
            if d.verdict == "SUPPORTED" and (
                conflict(a, b)
                or any(conflict(a, normalize(line)) for line in policy[:j])
                or polarity(a) != polarity(b)
                or not timing_matches(a, b)
                or condition
            ):
                raise ValueError("Conflicting evidence")
            if d.verdict == "CONTRADICTED" and a == b:
                raise ValueError("Identical evidence")
        elif j is not None:
            raise ValueError("Unexpected citation")
        results.append(Finding(claim=claim, verdict=d.verdict, evidence=evidence))
    return results


def prepare(request: Request):
    claims, policy = split(request.answer), split(request.reference, policy=True)
    if not 1 <= len(claims) <= 40 or not 1 <= len(policy) <= 300:
        raise CheckError("Expected 1–40 claims and 1–300 policy statements.")
    return claims, policy


def checked_explanation(batch, claims, policy):
    """Reject obvious score overrides and invented numbers in model prose."""
    text = getattr(batch, "explanation", "").strip()
    if (
        not text
        or len(text) > 600
        or re.search(r"%|\b(?:score|percent|groundedness)\b", text, re.I)
    ):
        return ""
    numbers = r"\d+(?:[.,]\d+)*"
    cited = [
        policy[d.evidence_id] for d in batch.decisions if d.evidence_id is not None
    ]
    if not set(re.findall(numbers, text)) <= set(
        re.findall(numbers, " ".join(claims + cited))
    ):
        return ""
    return " ".join(text.split())


def summarize(request, findings, explanation=""):
    supported = [normalize(f.claim) for f in findings if f.verdict == "SUPPORTED"]
    score = round(len(supported) / len(findings), 4)
    percent = round(score * 100, 2)
    if not explanation:
        reasons = {
            "SUPPORTED": "matches the policy",
            "CONTRADICTED": "conflicts with the policy",
            "UNSUPPORTED": "lacks supporting evidence",
            "OFF_TOPIC": "is unrelated to the policy",
        }
        explanation = " ".join(
            f"Claim {i} {reasons[f.verdict]}." for i, f in enumerate(findings, 1)
        )
    summary = f"The policy supports {len(supported)} of {len(findings)} {'claim' if len(findings) == 1 else 'claims'} ({percent:g}%)."
    return Report(
        claims=findings,
        groundedness=score,
        groundedness_percent=percent,
        score_explanation=f"{summary} {explanation}",
        missing_facts=[f for f in request.required if normalize(f) not in supported],
    )
