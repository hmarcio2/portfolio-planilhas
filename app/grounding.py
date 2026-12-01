"""Shim de compatibilidade: re-exporta app/domain/grounding.py."""

from app.domain.grounding import MIN_CHECKED, REL_TOL, numbers_in_tool_result, parse_numbers, unverified_numbers

__all__ = ["MIN_CHECKED", "REL_TOL", "numbers_in_tool_result", "parse_numbers", "unverified_numbers"]
