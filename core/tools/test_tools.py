"""Test execution tools for code analysis."""

import os
import json
from pathlib import Path
from typing import Optional, Literal
from agents import function_tool

from utils.sandbox import get_sandbox_executor, SandboxResult


def _detect_project_type_impl(directory: str) -> str:
    """
    Internal implementation of project type detection.

    Args:
        directory: Path to the project directory

    Returns:
        JSON string with detected project type and configuration details
    """
    directory = Path(directory)
    if not directory.exists():
        return json.dumps({"error": f"Directory not found: {directory}"})

    result = {
        "project_type": None,
        "package_manager": None,
        "test_framework": None,
        "entry_point": None,
        "details": {},
    }

    # Check for Node.js project
    package_json = directory / "package.json"
    if package_json.exists():
        try:
            with open(package_json, 'r', encoding='utf-8') as f:
                pkg = json.load(f)

            result["project_type"] = "nodejs"
            result["details"]["name"] = pkg.get("name", "unknown")
            result["details"]["version"] = pkg.get("version", "unknown")

            # Detect package manager
            if (directory / "yarn.lock").exists():
                result["package_manager"] = "yarn"
            elif (directory / "pnpm-lock.yaml").exists():
                result["package_manager"] = "pnpm"
            else:
                result["package_manager"] = "npm"

            # Detect test framework
            dev_deps = pkg.get("devDependencies", {})
            deps = pkg.get("dependencies", {})
            all_deps = {**deps, **dev_deps}

            if "jest" in all_deps:
                result["test_framework"] = "jest"
            elif "mocha" in all_deps:
                result["test_framework"] = "mocha"
            elif "vitest" in all_deps:
                result["test_framework"] = "vitest"

            # Get scripts
            scripts = pkg.get("scripts", {})
            result["details"]["scripts"] = scripts
            result["entry_point"] = pkg.get("main", "index.js")

            return json.dumps(result, indent=2)

        except Exception as e:
            result["details"]["parse_error"] = str(e)

    # Check for Python project
    requirements_txt = directory / "requirements.txt"
    pyproject_toml = directory / "pyproject.toml"
    setup_py = directory / "setup.py"

    if requirements_txt.exists() or pyproject_toml.exists() or setup_py.exists():
        result["project_type"] = "python"

        # Detect package manager
        if pyproject_toml.exists():
            result["package_manager"] = "poetry" if "poetry" in pyproject_toml.read_text() else "pip"
        else:
            result["package_manager"] = "pip"

        # Check for pytest
        if requirements_txt.exists():
            req_content = requirements_txt.read_text().lower()
            if "pytest" in req_content:
                result["test_framework"] = "pytest"
            elif "unittest" in req_content:
                result["test_framework"] = "unittest"
            else:
                result["test_framework"] = "pytest"  # Default

        # Find entry point
        for entry in ["main.py", "app.py", "run.py", "__main__.py"]:
            if (directory / entry).exists():
                result["entry_point"] = entry
                break

        return json.dumps(result, indent=2)

    # Unknown project type
    result["error"] = "Could not detect project type. No package.json or requirements.txt found."
    return json.dumps(result, indent=2)


@function_tool
def detect_project_type(directory: str) -> str:
    """
    Detect the project type (Node.js or Python) based on project files.

    Args:
        directory: Path to the project directory

    Returns:
        JSON string with detected project type and configuration details
    """
    return _detect_project_type_impl(directory)


async def _execute_in_sandbox(
    executor,
    project_type: str,
    directory: str,
    test_code: Optional[str],
    custom_command: Optional[str]
) -> SandboxResult:
    """Execute tests in sandbox."""
    if custom_command:
        return await executor.run_command(
            project_type=project_type,
            code_directory=directory,
            command=custom_command,
        )
    else:
        return await executor.run_tests(
            project_type=project_type,
            code_directory=directory,
            test_code=test_code,
        )


async def _run_test_in_sandbox_impl(
    directory: str,
    project_type: str,
    test_code: Optional[str] = None,
    custom_command: Optional[str] = None
) -> str:
    """
    Internal implementation of sandbox test execution.

    Args:
        directory: Path to the project directory
        project_type: Project type ('nodejs' or 'python')
        test_code: Optional generated test code to execute
        custom_command: Optional custom command to run instead of default test command

    Returns:
        JSON string with test execution results
    """
    if project_type not in ["nodejs", "python"]:
        return json.dumps({
            "success": False,
            "error": f"Unsupported project type: {project_type}. Use 'nodejs' or 'python'."
        })

    directory_path = Path(directory)
    if not directory_path.exists():
        return json.dumps({
            "success": False,
            "error": f"Directory not found: {directory}"
        })

    executor = get_sandbox_executor()

    # Check if Docker is available
    if not executor.is_available():
        return json.dumps({
            "success": False,
            "error": "Docker is not available. Please ensure Docker is installed and running.",
            "tests_passed": False,
            "log": ""
        })

    try:
        result: SandboxResult = await _execute_in_sandbox(
            executor, project_type, str(directory_path), test_code, custom_command
        )

        return json.dumps({
            "success": result.success,
            "tests_passed": result.success,
            "exit_code": result.exit_code,
            "log": result.output,
            "error": result.error,
        }, indent=2)

    except Exception as e:
        return json.dumps({
            "success": False,
            "tests_passed": False,
            "error": str(e),
            "log": ""
        })


@function_tool
def run_test_in_sandbox(
    directory: str,
    project_type: str,
    test_code: Optional[str] = None,
    custom_command: Optional[str] = None
) -> str:
    """
    Run tests in a Docker sandbox environment.

    Args:
        directory: Path to the project directory
        project_type: Project type ('nodejs' or 'python')
        test_code: Optional generated test code to execute
        custom_command: Optional custom command to run instead of default test command

    Returns:
        JSON string with test execution results
    """
    return _run_test_in_sandbox_impl(directory, project_type, test_code, custom_command)
