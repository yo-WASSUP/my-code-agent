"""Core module for code analysis agent."""

from .schemas import (
    ImplementationLocation,
    FeatureAnalysis,
    ExecutionResult,
    FunctionalVerification,
    CodeAnalysisReport,
)

__all__ = [
    "ImplementationLocation",
    "FeatureAnalysis",
    "ExecutionResult",
    "FunctionalVerification",
    "CodeAnalysisReport",
]


def analyze_code(*args, **kwargs):
    """Lazy import to avoid circular imports."""
    from .agent import analyze_code as _analyze_code
    return _analyze_code(*args, **kwargs)
