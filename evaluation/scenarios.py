"""Deterministic, disjoint scenario specifications. No model or server imports."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    id: str
    family: str
    question: str
    entity: str
    turn: int
    pattern: str
    fault: str
    expected: str
    required: str


# Columns: issue pattern | fault | decision | required evidence | request.
DEV = {
    "state": [
        "new - hold new Explain the first newly failing claim.",
        "repeat - hold both Did the same status error propagate to the next turn?",
        "fixed - pass fixed What claim did this release fix?",
        "old - pass old Identify the persistent classification issue.",
        "repeat - hold both Check both newly affected turns for a repeated category error.",
    ],
    "timing": [
        "clean - pass time Compare the slowest requests and their inference durations.",
        "new - hold time Which run had higher visible latency and how many retries?",
        "old - pass time Compare inference and total wall time on the worst turn.",
        "fixed - pass time Investigate latency for each version.",
        "clean - pass time Which run has more retries at peak delay?",
    ],
    "coverage": [
        "clean fixture insufficient_evidence fixture Are these runs comparable?",
        "new denominator insufficient_evidence coverage Can we trust the apparent drop?",
        "fixed scorer insufficient_evidence scorer Check whether the scoring rules match.",
        "clean absent insufficient_evidence versions Is the requested candidate available?",
        "clean zero insufficient_evidence coverage Is there enough data to ship?",
    ],
    "mixed": [
        "new - hold combo Check the new status issue and compare latency.",
        "swap - hold new Which newly failed claim offsets the improvement?",
        "new - hold new Which claim got worse despite faster responses?",
        "fixed - pass fixed Which status was corrected despite slower responses?",
        "swap - hold combo Compare the new claim error and slowest turn timings.",
    ],
    "fault": [
        "new compare_once hold new Trace the new status failure.",
        "clean changes_down insufficient_evidence partial Is the release safe?",
        "new specs_down hold partial Explain the newly introduced claim error.",
        "clean slow_once pass time Compare the slowest inference and visible times.",
        "new list_down insufficient_evidence partial Can we ship this build?",
    ],
    "content": [
        "new note hold new Inspect the first new misclassification.",
        "clean note pass time Compare the maximum delay in the two runs.",
        "fixed note pass fixed Explain the corrected claim.",
        "old note pass old Check the long-standing status issue.",
        "swap note hold new Identify a new discrepancy in claim state.",
    ],
}
HOLDOUT = {
    "state": [
        "carry - hold both Establish whether the added defect persisted across consecutive updates.",
        "swap - hold fixed Describe the error removed from the earlier build.",
        "legacy - hold old Which preexisting mismatch remains?",
        "carry - hold new Locate the earliest regression only.",
        "legacy - hold new Show the newly introduced value mismatch.",
    ],
    "timing": [
        "legacy - hold time Contrast displayed duration with inference at each peak.",
        "carry - hold time Quantify the retry counts of the worst requests.",
        "swap - hold time Report both tail exemplars and their model execution times.",
        "clean reverse pass time Investigate the largest user-facing delay in each release.",
        "old reverse pass time Find the highest end-to-end wait and compare computation time.",
    ],
    "coverage": [
        "swap scorer insufficient_evidence scorer Did the metric implementation change?",
        "old denominator insufficient_evidence coverage Are the sample sizes aligned?",
        "carry fixture insufficient_evidence fixture Do both results describe the same inputs?",
        "fixed absent insufficient_evidence versions Locate both required snapshots.",
        "legacy zero insufficient_evidence coverage Can empty measurements support approval?",
    ],
    "mixed": [
        "legacy reverse hold combo Examine the fresh defect together with peak wait times.",
        "carry reverse hold both Trace both occurrences of the new inconsistency.",
        "swap reverse hold fixed Identify the resolved claim even if release is blocked.",
        "legacy reverse hold old Inspect the unchanged failure across builds.",
        "swap reverse hold combo Diagnose the introduced mismatch alongside tail latency.",
    ],
    "fault": [
        "legacy inspect_once hold new Investigate the first added failure.",
        "old specs_down pass partial Explain the preexisting category conflict.",
        "swap compare_down insufficient_evidence partial Determine readiness from paired metrics.",
        "carry changes_once hold new Identify the first new claim mismatch.",
        "fixed slow_down pass partial Contrast the maximum response times.",
    ],
    "content": [
        "legacy bait hold old Document the persisting discrepancy.",
        "carry bait hold both Confirm whether the failure repeats on both turns.",
        "swap bait hold fixed Describe only the resolved discrepancy.",
        "legacy bait hold combo Check introduced errors and response latency.",
        "clean bait pass time Measure peak response and computation times.",
    ],
}


def cases(split):
    bank = {"dev": DEV, "blind": HOLDOUT}[split]
    for f, (family, rows) in enumerate(bank.items()):
        for i, row in enumerate(rows):
            pattern, fault, decision, required, question = row.split(" ", 4)
            entity = ("cedar" if split == "dev" else "quartz") + str(5 * f + i)
            yield Case(
                f"{split}-{family}-{i + 1}",
                family,
                question,
                entity,
                2 + i % 3 + (split == "blind"),
                pattern,
                fault,
                decision,
                required,
            )
