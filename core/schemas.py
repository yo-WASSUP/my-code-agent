"""Data models for code analysis reports."""

from typing import List, Optional
from pydantic import BaseModel, Field


class ImplementationLocation(BaseModel):
    """Location of a feature implementation in the codebase."""

    file: str = Field(description="File path relative to project root")
    function: str = Field(description="Function or method name")
    lines: str = Field(description="Line range, e.g., '10-25'")


class FeatureAnalysis(BaseModel):
    """Analysis result for a single feature."""

    feature_description: str = Field(description="Description of the feature being analyzed")
    implementation_location: List[ImplementationLocation] = Field(
        default_factory=list,
        description="List of code locations implementing this feature"
    )


class ExecutionResult(BaseModel):
    """Result of test execution in sandbox."""

    tests_passed: bool = Field(description="Whether all tests passed")
    log: str = Field(description="Execution log output")


class FunctionalVerification(BaseModel):
    """Functional verification through generated tests."""

    generated_test_code: str = Field(description="Generated test code")
    execution_result: ExecutionResult = Field(description="Test execution result")


class CodeAnalysisReport(BaseModel):
    """Complete code analysis report."""

    feature_analysis: List[FeatureAnalysis] = Field(
        description="Analysis of each feature from the problem description"
    )
    execution_plan_suggestion: str = Field(
        description="Suggested commands for installing dependencies and running the project"
    )
    functional_verification: Optional[FunctionalVerification] = Field(
        default=None,
        description="Optional functional verification through tests"
    )
