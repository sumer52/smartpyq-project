"""Repeat-question engine exports."""

from app.ai.repetition.detector import (  # noqa: F401
    EXACT,
    LABELS,
    NEAR_DUPLICATE,
    SAME_TOPIC,
    UNRELATED,
    PairVerdict,
    classify_pair,
    confusion_matrix,
    per_label_scores,
    repeat_precision,
)
from app.ai.repetition.grouping import (  # noqa: F401
    RepeatCluster,
    RepeatMember,
    build_repeat_groups,
)
