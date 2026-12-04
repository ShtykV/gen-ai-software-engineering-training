"""Deterministic offline rule-based auto-classification and priority engine."""

import logging
import re

from src.models.ticket import ClassificationResult, TicketCategory, TicketPriority

logger = logging.getLogger(__name__)

SUBJECT_WEIGHT = 2.0
DESCRIPTION_WEIGHT = 1.0
MIN_CONFIDENCE = 0.30
MAX_CONFIDENCE = 0.99
FALLBACK_CONFIDENCE = 0.35

CATEGORY_KEYWORDS: dict[TicketCategory, tuple[str, ...]] = {
    TicketCategory.ACCOUNT_ACCESS: (
        "login",
        "log in",
        "password",
        "2fa",
        "mfa",
        "locked out",
        "sign in",
        "reset password",
        "authentication",
        "unauthorized",
        "access denied",
        "can't access",
        "cannot access",
        "account locked",
    ),
    TicketCategory.BUG_REPORT: (
        "bug report",
        "steps to reproduce",
        "repro",
        "reproduction",
        "expected behavior",
        "actual behavior",
        "defect",
        "regression",
        "broken after update",
        "stack trace",
    ),
    TicketCategory.TECHNICAL_ISSUE: (
        "crash",
        "crashes",
        "crashed",
        "error",
        "500",
        "timeout",
        "freeze",
        "freezes",
        "slow",
        "exception",
        "outage",
        "production down",
        "not loading",
        "failed to connect",
        "latency",
        "bug",
    ),
    TicketCategory.BILLING_QUESTION: (
        "invoice",
        "payment",
        "refund",
        "charge",
        "billing",
        "subscription",
        "credit card",
        "receipt",
        "overcharged",
        "pricing",
        "cancel plan",
    ),
    TicketCategory.FEATURE_REQUEST: (
        "feature request",
        "enhancement",
        "suggestion",
        "would be nice",
        "please add",
        "support for",
        "dark mode",
        "export to",
        "wish list",
        "improvement",
    ),
}

PRIORITY_KEYWORDS: tuple[tuple[TicketPriority, tuple[str, ...]], ...] = (
    (
        TicketPriority.URGENT,
        (
            "can't access",
            "cannot access",
            "critical",
            "production down",
            "security",
            "data breach",
            "system down",
            "outage",
        ),
    ),
    (
        TicketPriority.HIGH,
        (
            "important",
            "blocking",
            "asap",
            "blocker",
            "immediately",
            "broken",
        ),
    ),
    (
        TicketPriority.LOW,
        (
            "minor",
            "cosmetic",
            "suggestion",
            "typo",
            "nice to have",
            "low priority",
        ),
    ),
)


def _contains_keyword(text: str, keyword: str) -> bool:
    """Match a keyword or phrase with word boundaries so substrings do not false-trigger."""
    pattern = rf"(?<!\w){re.escape(keyword)}(?!\w)"
    return re.search(pattern, text) is not None


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


class TicketClassifier:
    """Rule-based support ticket classifier with weighted subject/description scoring."""

    def classify(
        self,
        subject: str,
        description: str,
        ticket_id: str = "",
    ) -> ClassificationResult:
        """Classify a ticket into a category and priority with confidence and reasoning."""
        norm_subject = subject.lower().strip()
        norm_description = description.lower().strip()
        combined_text = f"{norm_subject}\n{norm_description}"

        category_scores: dict[TicketCategory, float] = {}
        category_matches: dict[TicketCategory, list[str]] = {}
        category_subject_hit: dict[TicketCategory, bool] = {}

        for category, keywords in CATEGORY_KEYWORDS.items():
            score = 0.0
            matched: list[str] = []
            hit_subject = False
            for kw in keywords:
                in_subject = _contains_keyword(norm_subject, kw)
                in_desc = _contains_keyword(norm_description, kw)
                if in_subject:
                    score += SUBJECT_WEIGHT
                    hit_subject = True
                if in_desc:
                    score += DESCRIPTION_WEIGHT
                if in_subject or in_desc:
                    matched.append(kw)
            if score > 0.0:
                category_scores[category] = score
                category_matches[category] = matched
                category_subject_hit[category] = hit_subject

        if not category_scores:
            chosen_category = TicketCategory.OTHER
            chosen_cat_keywords: list[str] = []
            confidence = FALLBACK_CONFIDENCE
            category_reason = "No category keywords matched; defaulted to 'other'."
        else:
            ranked = sorted(
                category_scores.items(),
                key=lambda item: (-item[1], -len(category_matches[item[0]])),
            )
            chosen_category, top_score = ranked[0]
            second_score = ranked[1][1] if len(ranked) > 1 else 0.0
            chosen_cat_keywords = category_matches[chosen_category]

            margin_ratio = (top_score - second_score) / top_score
            subject_bonus = 0.05 if category_subject_hit[chosen_category] else 0.0
            raw_confidence = (
                0.55
                + min(top_score, 8.0) * 0.04
                + margin_ratio * 0.12
                + subject_bonus
            )
            confidence = round(
                max(MIN_CONFIDENCE, min(MAX_CONFIDENCE, raw_confidence)),
                2,
            )
            category_reason = (
                f"Matched '{chosen_category.value}' keywords: "
                f"{', '.join(chosen_cat_keywords)} (score={top_score:.1f})."
            )

        chosen_priority = TicketPriority.MEDIUM
        matched_priority_keywords: list[str] = []
        for priority, keywords in PRIORITY_KEYWORDS:
            hits = [kw for kw in keywords if _contains_keyword(combined_text, kw)]
            if hits:
                chosen_priority = priority
                matched_priority_keywords = hits
                break

        if matched_priority_keywords:
            priority_reason = (
                f"Priority set to '{chosen_priority.value}' based on indicators: "
                f"{', '.join(matched_priority_keywords)}."
            )
        else:
            priority_reason = (
                "No urgent/high/low priority indicators found; defaulted to 'medium'."
            )

        keywords_found = _dedupe_preserve_order(
            chosen_cat_keywords + matched_priority_keywords
        )
        reasoning = f"{category_reason} {priority_reason}"

        result = ClassificationResult(
            ticket_id=ticket_id,
            category=chosen_category,
            priority=chosen_priority,
            confidence=confidence,
            reasoning=reasoning,
            keywords_found=keywords_found,
        )

        logger.info(
            "Classified ticket_id=%s category=%s priority=%s confidence=%.2f keywords=%s",
            ticket_id or "<unsaved>",
            result.category.value,
            result.priority.value,
            result.confidence,
            result.keywords_found,
        )
        return result
