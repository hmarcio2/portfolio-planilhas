"""Shim de compatibilidade: re-exporta app/domain/report.py."""

from app.domain.report import build_report

__all__ = ["build_report"]
