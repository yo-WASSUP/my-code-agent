"""Docker sandbox executor for running tests safely."""

import asyncio
import uuid
from pathlib import Path
from typing import Optional, Literal
from dataclasses import dataclass

try:
    import docker
    from docker.errors import DockerException, ContainerError, ImageNotFound
    DOCKER_AVAILABLE = True
except ImportError:
    DOCKER_AVAILABLE = False


@dataclass
class SandboxResult:
    """Result of sandbox execution."""
    success: bool
    output: str
    exit_code: int
    error: Optional[str] = None


class SandboxExecutor:
    """Execute code in Docker sandbox containers."""

    # Image names for different project types
    IMAGES = {
        "nodejs": "code-analyzer-sandbox-node",
        "python": "code-analyzer-sandbox-python",
    }

    # Default commands for different project types
    DEFAULT_COMMANDS = {
        "nodejs": {
            "install": "npm install",
            "test": "npm test",
            "start": "npm start",
        },
        "python": {
            "install": "pip install -r requirements.txt",
            "test": "pytest",
            "start": "python main.py",
        },
    }

    def __init__(self, timeout_seconds: int = 120):
        """
        Initialize sandbox executor.

        Args:
            timeout_seconds: Maximum execution time (default: 120)
        """
        self.timeout = timeout_seconds
        self._client = None

    @property
    def client(self):
        """Get Docker client, initializing if needed."""
        if not DOCKER_AVAILABLE:
            raise RuntimeError("Docker package not installed. Run: pip install docker")

        if self._client is None:
            try:
                self._client = docker.from_env()
                # Test connection
                self._client.ping()
            except DockerException as e:
                raise RuntimeError(f"Cannot connect to Docker: {e}")

        return self._client

    def is_available(self) -> bool:
        """Check if Docker is available."""
        if not DOCKER_AVAILABLE:
            return False
        try:
            _ = self.client
            return True
        except Exception:
            return False

    def _ensure_image(self, project_type: Literal["nodejs", "python"]) -> str:
        """Ensure the sandbox image exists, building if necessary."""
        image_name = self.IMAGES[project_type]

        try:
            self.client.images.get(image_name)
            return image_name
        except ImageNotFound:
            # Build the image
            dockerfile_name = f"Dockerfile.{'node' if project_type == 'nodejs' else 'python'}"
            sandbox_dir = Path(__file__).parent.parent / "sandbox"
            dockerfile_path = sandbox_dir / dockerfile_name

            if not dockerfile_path.exists():
                raise RuntimeError(f"Dockerfile not found: {dockerfile_path}")

            print(f"Building sandbox image: {image_name}...")
            self.client.images.build(
                path=str(sandbox_dir),
                dockerfile=dockerfile_name,
                tag=image_name,
                rm=True,
            )
            return image_name

    async def run_command(
        self,
        project_type: Literal["nodejs", "python"],
        code_directory: str,
        command: str,
        env_vars: Optional[dict] = None,
    ) -> SandboxResult:
        """
        Run a command in the sandbox container.

        Args:
            project_type: Type of project ("nodejs" or "python")
            code_directory: Path to the code directory to mount
            command: Command to execute
            env_vars: Optional environment variables

        Returns:
            SandboxResult with execution output
        """
        if not self.is_available():
            return SandboxResult(
                success=False,
                output="",
                exit_code=-1,
                error="Docker is not available",
            )

        code_path = Path(code_directory).resolve()
        if not code_path.exists():
            return SandboxResult(
                success=False,
                output="",
                exit_code=-1,
                error=f"Code directory not found: {code_directory}",
            )

        container_name = f"sandbox-{uuid.uuid4().hex[:8]}"

        try:
            image_name = self._ensure_image(project_type)

            # Run in thread pool to not block
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                self._run_container,
                image_name,
                container_name,
                str(code_path),
                command,
                env_vars or {},
            )
            return result

        except Exception as e:
            return SandboxResult(
                success=False,
                output="",
                exit_code=-1,
                error=str(e),
            )

    def _run_container(
        self,
        image: str,
        name: str,
        code_path: str,
        command: str,
        env_vars: dict,
    ) -> SandboxResult:
        """Run container synchronously (called from thread pool)."""
        container = None
        try:
            container = self.client.containers.run(
                image=image,
                name=name,
                command=f"/bin/bash -c '{command}'",
                volumes={
                    code_path: {"bind": "/workspace", "mode": "rw"},
                },
                working_dir="/workspace",
                environment=env_vars,
                detach=True,
                mem_limit="512m",
                cpu_period=100000,
                cpu_quota=50000,  # 50% CPU
                network_mode="bridge",
                user="sandbox",
            )

            # Wait for completion with timeout
            result = container.wait(timeout=self.timeout)
            logs = container.logs().decode("utf-8", errors="replace")

            exit_code = result.get("StatusCode", -1)

            return SandboxResult(
                success=exit_code == 0,
                output=logs,
                exit_code=exit_code,
            )

        except Exception as e:
            return SandboxResult(
                success=False,
                output="",
                exit_code=-1,
                error=str(e),
            )
        finally:
            # Always cleanup container
            if container:
                try:
                    container.remove(force=True)
                except Exception:
                    pass

    async def run_tests(
        self,
        project_type: Literal["nodejs", "python"],
        code_directory: str,
        test_code: Optional[str] = None,
        test_file_name: str = "generated_test",
    ) -> SandboxResult:
        """
        Run tests in the sandbox, optionally with generated test code.

        Args:
            project_type: Type of project
            code_directory: Path to code directory
            test_code: Optional generated test code to write
            test_file_name: Name for the generated test file

        Returns:
            SandboxResult with test output
        """
        code_path = Path(code_directory)

        # Write generated test code if provided
        if test_code:
            if project_type == "nodejs":
                # Check if this is a TypeScript project
                has_ts_deps = (code_path / "package.json").exists()

                if has_ts_deps:
                    import json
                    try:
                        pkg_json = json.loads((code_path / "package.json").read_text())
                        # Check if ts-jest or TypeScript is in dependencies
                        all_deps = {**pkg_json.get("dependencies", {}), **pkg_json.get("devDependencies", {})}
                        is_typescript = "typescript" in all_deps or "ts-jest" in all_deps or "@types/node" in all_deps

                        # Determine test file pattern from Jest config
                        jest_config = pkg_json.get("jest", {})
                        root_dir = jest_config.get("rootDir", "")

                        if is_typescript:
                            # TypeScript project - use .spec.ts
                            test_dir = code_path / root_dir if root_dir else code_path
                            test_file = test_dir / f"{test_file_name}.spec.ts"
                        else:
                            # JavaScript project - use .test.js
                            test_file = code_path / f"{test_file_name}.test.js"
                    except Exception:
                        # Fallback to .test.js
                        test_file = code_path / f"{test_file_name}.test.js"
                else:
                    test_file = code_path / f"{test_file_name}.test.js"
            else:
                test_file = code_path / f"test_{test_file_name}.py"

            # Ensure parent directory exists
            test_file.parent.mkdir(parents=True, exist_ok=True)
            test_file.write_text(test_code, encoding="utf-8")

        # Install dependencies first
        install_cmd = self.DEFAULT_COMMANDS[project_type]["install"]
        install_result = await self.run_command(
            project_type, code_directory, install_cmd
        )

        if not install_result.success:
            return SandboxResult(
                success=False,
                output=install_result.output,
                exit_code=install_result.exit_code,
                error=f"Dependency installation failed: {install_result.error or install_result.output}",
            )

        # Run tests
        test_cmd = self.DEFAULT_COMMANDS[project_type]["test"]
        return await self.run_command(project_type, code_directory, test_cmd)


# Module-level instance for convenience
_executor: Optional[SandboxExecutor] = None


def get_sandbox_executor(timeout_seconds: int = 120) -> SandboxExecutor:
    """Get or create sandbox executor instance."""
    global _executor
    if _executor is None:
        _executor = SandboxExecutor(timeout_seconds)
    return _executor
