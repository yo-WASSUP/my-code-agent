"""FastAPI application for code analysis service."""

import os
import tempfile
import shutil
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, UploadFile, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from core import CodeAnalysisReport, analyze_code
from utils import extract_zip_safely
from utils.zip_handler import ZipExtractionError

# Load environment variables from .env file
load_dotenv()

app = FastAPI(
    title="Code Analysis Service",
    description="AI-powered code analysis service that maps features to implementations",
    version="1.0.0",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "code-analyzer"}


@app.post("/analyze", response_model=CodeAnalysisReport)
async def analyze(
    problem_description: str = Form(..., description="Description of features to analyze"),
    code_zip: UploadFile = File(..., description="ZIP file containing the code to analyze"),
    run_tests: bool = Form(False, description="Whether to run functional verification tests"),
):
    """
    Analyze code against feature requirements.

    - **problem_description**: Markdown or plain text describing the features to locate
    - **code_zip**: ZIP archive of the source code
    - **run_tests**: Optional flag to enable functional verification (requires Docker)

    Returns a structured JSON report with feature-to-implementation mappings.
    """
    # Validate file type
    if not code_zip.filename.endswith('.zip'):
        raise HTTPException(
            status_code=400,
            detail="Uploaded file must be a ZIP archive"
        )

    temp_dir = None
    try:
        # Create temp directory
        temp_dir = tempfile.mkdtemp(prefix="code_analysis_")
        zip_path = Path(temp_dir) / "code.zip"
        extract_path = Path(temp_dir) / "code"

        # Save uploaded file
        with open(zip_path, "wb") as f:
            content = await code_zip.read()
            f.write(content)

        # Extract ZIP safely
        try:
            extract_zip_safely(zip_path, extract_path)
        except ZipExtractionError as e:
            raise HTTPException(status_code=400, detail=str(e))

        # Find the actual code directory (handle single root folder case)
        code_dir = extract_path
        entries = list(extract_path.iterdir())
        if len(entries) == 1 and entries[0].is_dir():
            code_dir = entries[0]

        # Run analysis
        report = await analyze_code(
            problem_description=problem_description,
            code_directory=str(code_dir),
            run_tests=run_tests,
        )

        return report

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")
    finally:
        # Cleanup temp directory
        if temp_dir and os.path.exists(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Global exception handler."""
    return JSONResponse(
        status_code=500,
        content={"detail": f"Internal server error: {str(exc)}"},
    )
