"""Run model-generated tests in isolation.

This is the security boundary. The agent executes *untrusted, model-written
code*, so the default runner is a Docker container with:
  - no network access            (--network none)
  - a hard memory cap            (--memory)
  - a CPU cap                    (--cpus)
  - a wall-clock timeout         (subprocess timeout around `docker run`)
  - a read-only-ish bind mount    (the repo is copied in, not mounted live)

If Docker is unavailable, we fall back to a plain subprocess with a timeout and
log a loud warning — that fallback is for local demos only and is NOT a security
boundary. Choose the runner explicitly so this is never ambiguous.
"""

from __future__ import annotations

import shutil
import subprocess
import time
from typing import List

from .config import Config
from .models import TestResult

DEFAULT_TEST_CMD = "python -m pytest -q"


def docker_available() -> bool:
    if shutil.which("docker") is None:
        return False
    try:
        subprocess.run(
            ["docker", "info"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=10,
            check=True,
        )
        return True
    except (subprocess.SubprocessError, OSError):
        return False


def ensure_sandbox_image(config: Config) -> None:
    """Build the sandbox image from Dockerfile.sandbox if it isn't present."""
    exists = subprocess.run(
        ["docker", "image", "inspect", config.sandbox_image],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if exists.returncode == 0:
        return
    import os

    dockerfile = os.path.join(os.path.dirname(__file__), "..", "..", "Dockerfile.sandbox")
    subprocess.run(
        ["docker", "build", "-t", config.sandbox_image, "-f", dockerfile, "."],
        check=True,
    )


def run_tests(
    repo_path: str,
    config: Config,
    test_cmd: str = DEFAULT_TEST_CMD,
    force_runner: str = "auto",
) -> TestResult:
    if force_runner == "docker" or (force_runner == "auto" and docker_available()):
        return _run_in_docker(repo_path, config, test_cmd)
    return _run_in_subprocess(repo_path, config, test_cmd)


def _run_in_docker(repo_path: str, config: Config, test_cmd: str) -> TestResult:
    ensure_sandbox_image(config)
    start = time.time()
    # The repo is bind-mounted read-only into /work, then copied to a writable
    # /sandbox inside the container so generated code can't mutate the host copy.
    inner = f"cp -r /work /sandbox && cd /sandbox && {test_cmd}"
    cmd = [
        "docker", "run", "--rm",
        "--network", "none",
        "--memory", config.sandbox_memory,
        "--cpus", config.sandbox_cpus,
        "--pids-limit", "256",
        "-v", f"{repo_path}:/work:ro",
        config.sandbox_image,
        "sh", "-c", inner,
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=config.sandbox_timeout,
        )
        return TestResult(
            passed=proc.returncode == 0,
            exit_code=proc.returncode,
            stdout=proc.stdout,
            stderr=proc.stderr,
            duration_s=time.time() - start,
            runner="docker",
        )
    except subprocess.TimeoutExpired:
        return TestResult(
            passed=False,
            exit_code=124,
            stdout="",
            stderr=f"Sandbox timed out after {config.sandbox_timeout}s",
            duration_s=time.time() - start,
            runner="docker",
        )


def _run_in_subprocess(repo_path: str, config: Config, test_cmd: str) -> TestResult:
    print(
        "WARNING: Docker not available — running tests in a plain subprocess. "
        "This is NOT a security sandbox; use it only for trusted local demos."
    )
    start = time.time()
    try:
        proc = subprocess.run(
            test_cmd,
            shell=True,
            cwd=repo_path,
            capture_output=True,
            text=True,
            timeout=config.sandbox_timeout,
        )
        return TestResult(
            passed=proc.returncode == 0,
            exit_code=proc.returncode,
            stdout=proc.stdout,
            stderr=proc.stderr,
            duration_s=time.time() - start,
            runner="subprocess",
        )
    except subprocess.TimeoutExpired:
        return TestResult(
            passed=False,
            exit_code=124,
            stdout="",
            stderr=f"Subprocess timed out after {config.sandbox_timeout}s",
            duration_s=time.time() - start,
            runner="subprocess",
        )
