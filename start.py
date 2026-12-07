#!/usr/bin/env python3
"""One-command Shrinkhala installer, verifier and local demo launcher.

Local computer:
    python start.py

Google Colab (build + tests + Drive-backed SQLite; no public web server):
    !python start.py --mode colab

One-line bootstrap (Linux/macOS):
    curl -fsSL https://raw.githubusercontent.com/Diptoraj2004/Shrinkhala/feature/colab-launcher-sqlite/start.py | python -

PowerShell:
    (Invoke-WebRequest -UseBasicParsing 'https://raw.githubusercontent.com/Diptoraj2004/Shrinkhala/feature/colab-launcher-sqlite/start.py').Content | py -

Colab is for interactive development and verification, not permanent web hosting.
"""
from __future__ import annotations

import argparse
import os
import platform
import shutil
import socket
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

REPOSITORY = "https://github.com/Diptoraj2004/Shrinkhala.git"
BRANCH = "feature/colab-launcher-sqlite"
NODE_VERSION = "v26.13.0"
MIN_PYTHON = (3, 10)


def say(message: str = "") -> None:
    print(message, flush=True)


def is_colab() -> bool:
    return "COLAB_RELEASE_TAG" in os.environ or (
        Path("/content").exists() and "google.colab" in sys.modules
    )


def project_root() -> Path | None:
    candidate = Path(__file__).resolve().parent
    if (candidate / "pyproject.toml").is_file() and (candidate / "src").is_dir():
        return candidate
    cwd = Path.cwd().resolve()
    if (cwd / "pyproject.toml").is_file() and (cwd / "src").is_dir():
        return cwd
    return None


def bootstrap_repository(argv: list[str]) -> None:
    destination = (Path.cwd() / "Shrinkhala").resolve()
    if destination.exists():
        if (destination / "pyproject.toml").is_file():
            os.execv(
                sys.executable,
                [sys.executable, str(destination / "start.py"), *argv],
            )
        raise RuntimeError(
            f"{destination} exists but is not a Shrinkhala checkout. "
            "Choose another working directory; existing files were not overwritten."
        )

    say(f"Downloading Shrinkhala branch {BRANCH} ...")
    if shutil.which("git"):
        result = subprocess.run(
            [
                "git", "clone", "--depth", "1", "--branch", BRANCH,
                REPOSITORY, str(destination),
            ],
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeError(
                "Git clone failed. Check your internet connection and repository access."
            )
    else:
        archive_url = (
            "https://github.com/Diptoraj2004/Shrinkhala/archive/refs/heads/"
            f"{BRANCH}.zip"
        )
        with tempfile.TemporaryDirectory(prefix="shrinkhala-bootstrap-") as temp:
            archive_path = Path(temp) / "source.zip"
            urllib.request.urlretrieve(archive_url, archive_path)
            with zipfile.ZipFile(archive_path) as archive:
                names = archive.namelist()
                if not names:
                    raise RuntimeError("Repository archive was empty.")
                root_name = names[0].split("/", 1)[0]
                base = Path(temp).resolve()
                for member in names:
                    target = (Path(temp) / member).resolve()
                    if base not in target.parents and target != base:
                        raise RuntimeError("Repository archive contains an unsafe path.")
                archive.extractall(temp)
                source = Path(temp) / root_name
                if not (source / "pyproject.toml").is_file():
                    raise RuntimeError("Repository archive did not contain the expected project.")
                shutil.copytree(source, destination)

    os.execv(
        sys.executable,
        [sys.executable, str(destination / "start.py"), *argv],
    )


def check_python() -> None:
    if sys.version_info < MIN_PYTHON:
        raise RuntimeError(
            f"Python 3.10 or newer is required. Found {platform.python_version()}."
        )


def venv_python(root: Path) -> Path:
    if os.name == "nt":
        return root / ".venv" / "Scripts" / "python.exe"
    return root / ".venv" / "bin" / "python"


def enter_local_venv(root: Path, argv: list[str]) -> None:
    if os.environ.get("SHRINKHALA_IN_VENV") == "1":
        return
    environment = root / ".venv"
    interpreter = venv_python(root)
    if not interpreter.exists():
        say("Creating the isolated Python environment ...")
        subprocess.run(
            [sys.executable, "-m", "venv", str(environment)],
            check=True,
        )
    if Path(sys.prefix).resolve() != environment.resolve():
        env = os.environ.copy()
        env["SHRINKHALA_IN_VENV"] = "1"
        os.execve(
            str(interpreter),
            [str(interpreter), str(Path(__file__).resolve()), *argv],
            env,
        )


def supported_node_version(node: str) -> bool:
    try:
        version = subprocess.run(
            [node, "--version"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip().lstrip("v")
        parts = tuple(int(piece) for piece in version.split(".")[:2])
    except Exception:
        return False
    return parts >= (22, 12)


def node_platform() -> tuple[str, str, str]:
    system = platform.system().lower()
    machine = platform.machine().lower()
    arch_map = {
        "x86_64": "x64",
        "amd64": "x64",
        "aarch64": "arm64",
        "arm64": "arm64",
    }
    if machine not in arch_map:
        raise RuntimeError(
            f"Automatic Node.js setup does not support CPU architecture {machine}."
        )
    arch = arch_map[machine]
    if system == "windows":
        return "win", arch, "zip"
    if system == "darwin":
        return "darwin", arch, "tar.gz"
    if system == "linux":
        return "linux", arch, "tar.xz"
    raise RuntimeError(
        f"Automatic Node.js setup does not support {platform.system()}."
    )


def safe_extract(archive_path: Path, destination: Path, archive_type: str) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    base = destination.resolve()
    if archive_type == "zip":
        with zipfile.ZipFile(archive_path) as archive:
            for member in archive.infolist():
                target = (destination / member.filename).resolve()
                if base not in target.parents and target != base:
                    raise RuntimeError("Node.js archive contains an unsafe path.")
            archive.extractall(destination)
        return

    with tarfile.open(archive_path, "r:*") as archive:
        for member in archive.getmembers():
            target = (destination / member.name).resolve()
            if base not in target.parents and target != base:
                raise RuntimeError("Node.js archive contains an unsafe path.")
            if member.issym() or member.islnk():
                link_target = (target.parent / member.linkname).resolve()
                if base not in link_target.parents and link_target != base:
                    raise RuntimeError("Node.js archive contains an unsafe link.")
            elif not (member.isfile() or member.isdir()):
                raise RuntimeError("Node.js archive contains an unsupported special file.")
        archive.extractall(destination)


def npm_prefix_for_system(npm_path: str) -> list[str]:
    if os.name == "nt" and npm_path.lower().endswith((".cmd", ".bat")):
        return ["cmd", "/c", npm_path]
    return [npm_path]


def ensure_node() -> tuple[str, list[str]]:
    system_node = shutil.which("node")
    system_npm = shutil.which("npm")
    if system_node and system_npm and supported_node_version(system_node):
        return system_node, npm_prefix_for_system(system_npm)

    operating_system, architecture, extension = node_platform()
    filename = (
        f"node-{NODE_VERSION}-{operating_system}-{architecture}.{extension}"
    )
    url = f"https://nodejs.org/dist/{NODE_VERSION}/{filename}"

    if os.name == "nt":
        cache_base = (
            Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
            / "Shrinkhala" / "tool-cache"
        )
    else:
        cache_base = (
            Path(os.environ.get("XDG_CACHE_HOME", str(Path.home() / ".cache")))
            / "shrinkhala"
        )
    install_dir = (
        cache_base /
        f"node-{NODE_VERSION}-{operating_system}-{architecture}"
    )
    binary_name = "node.exe" if operating_system == "win" else "node"
    candidates = list(install_dir.rglob(binary_name)) if install_dir.exists() else []
    for candidate in candidates:
        npm_cli = candidate.parent / "node_modules" / "npm" / "bin" / "npm-cli.js"
        if npm_cli.is_file() and supported_node_version(str(candidate)):
            return str(candidate), [str(candidate), str(npm_cli)]

    cache_base.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="shrinkhala-node-") as temp:
        archive_path = Path(temp) / filename
        say(f"System Node.js was not suitable; downloading Node.js {NODE_VERSION} ...")
        urllib.request.urlretrieve(url, archive_path)
        staging = Path(temp) / "extract"
        safe_extract(archive_path, staging, extension)
        extracted_roots = [item for item in staging.iterdir() if item.is_dir()]
        if not extracted_roots:
            raise RuntimeError("Node.js archive did not contain an installation directory.")
        if install_dir.exists():
            shutil.rmtree(install_dir)
        shutil.copytree(extracted_roots[0], install_dir)

    node_binary = next(install_dir.rglob(binary_name), None)
    if node_binary is None:
        raise RuntimeError("Node.js binary was not found after extraction.")
    npm_cli = node_binary.parent / "node_modules" / "npm" / "bin" / "npm-cli.js"
    if not npm_cli.is_file():
        raise RuntimeError("npm CLI was not found in the Node.js distribution.")
    return str(node_binary), [str(node_binary), str(npm_cli)]


def run_step(
    label: str,
    command: list[str],
    cwd: Path,
    log_path: Path | None = None,
) -> None:
    say(f"\n[{label}] {' '.join(command)}")
    process = subprocess.Popen(
        command,
        cwd=str(cwd),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )
    assert process.stdout is not None
    captured: list[str] = []
    for line in process.stdout:
        print(line, end="", flush=True)
        captured.append(line)
    code = process.wait()
    if log_path:
        with log_path.open("a", encoding="utf-8") as handle:
            handle.write(f"\n===== {label} (exit {code}) =====\n")
            handle.writelines(captured)
    if code:
        raise RuntimeError(f"{label} failed with exit code {code}.")


def colab_storage_paths(root: Path) -> tuple[Path, Path | None, Path, Path | None]:
    """Use a local SQLite file while running; checkpoint it to Drive after tests.

    Google Drive's mounted filesystem is not used as SQLite's live WAL filesystem.
    The SQLite backup API copies a consistent database snapshot to Drive at the end.
    """
    runtime_dir = root / "data"
    runtime_dir.mkdir(parents=True, exist_ok=True)
    runtime_db = runtime_dir / "shrinkhala.sqlite3"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_utc")
    runtime_log = runtime_dir / f"run_{stamp}.log"
    try:
        from google.colab import drive  # type: ignore
        drive.mount("/content/drive", force_remount=False)
        drive_dir = Path("/content/drive/MyDrive/Shrinkhala")
        drive_dir.mkdir(parents=True, exist_ok=True)
        drive_db = drive_dir / "shrinkhala.sqlite3"
        drive_log = drive_dir / f"run_{stamp}.log"
        if drive_db.is_file() and not runtime_db.exists():
            with sqlite3.connect(str(drive_db)) as source:
                with sqlite3.connect(str(runtime_db)) as target:
                    source.backup(target)
        say(f"SQLite runs locally and is checkpointed to Drive: {drive_db}")
        return runtime_db, drive_db, runtime_log, drive_log
    except Exception as exc:
        say(
            f"Google Drive was not mounted ({type(exc).__name__}); "
            "database and report will remain in temporary runtime storage."
        )
        return runtime_db, None, runtime_log, None


def backup_colab_state(
    runtime_db: Path,
    drive_db: Path | None,
    runtime_log: Path,
    drive_log: Path | None,
) -> None:
    if drive_db is not None:
        with sqlite3.connect(str(runtime_db)) as source:
            with sqlite3.connect(str(drive_db)) as target:
                source.backup(target)
        if drive_log is not None and runtime_log.is_file():
            shutil.copy2(runtime_log, drive_log)
        say(f"Drive database checkpoint: {drive_db}")
        if drive_log is not None:
            say(f"Drive run report: {drive_log}")


def choose_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def start_server(root: Path) -> int:
    port = choose_port()
    url = f"http://127.0.0.1:{port}/"
    health_url = f"http://127.0.0.1:{port}/api/health"
    env = os.environ.copy()
    env.setdefault(
        "SHRINKHALA_DB_PATH",
        str(root / "data" / "shrinkhala.sqlite3"),
    )
    command = [
        sys.executable, "-m", "uvicorn", "shrinkhala_api.app:app",
        "--host", "127.0.0.1", "--port", str(port), "--log-level", "info",
    ]
    process = subprocess.Popen(command, cwd=str(root), env=env)
    try:
        deadline = time.time() + 30
        while time.time() < deadline:
            if process.poll() is not None:
                raise RuntimeError(
                    f"FastAPI stopped during startup (exit {process.returncode})."
                )
            try:
                with urllib.request.urlopen(health_url, timeout=1) as response:
                    if response.status == 200:
                        break
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                time.sleep(0.4)
        else:
            raise RuntimeError("FastAPI did not become healthy within 30 seconds.")

        with urllib.request.urlopen(url, timeout=3) as response:
            content_type = response.headers.get("Content-Type", "")
            if response.status != 200 or "text/html" not in content_type:
                raise RuntimeError(
                    "The root route did not return the React application."
                )

        say("\n" + "=" * 58)
        say("SHRINKHALA IS READY")
        say("=" * 58)
        say(f"Application: {url}")
        say(f"API docs:    {url}docs")
        say("Access:      this computer only")
        say("Stop:        Ctrl+C")
        say("=" * 58)
        try:
            import webbrowser
            webbrowser.open(url)
        except Exception:
            pass
        while process.poll() is None:
            time.sleep(0.5)
        return int(process.returncode or 0)
    except KeyboardInterrupt:
        say("\nStopping Shrinkhala ...")
        return 0
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                process.kill()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Install, verify and start Shrinkhala."
    )
    parser.add_argument(
        "--mode",
        choices=("auto", "local", "colab"),
        default="auto",
    )
    parser.add_argument(
        "--skip-tests",
        action="store_true",
        help="Skip automated tests (not recommended for demonstrations).",
    )
    args = parser.parse_args()

    check_python()
    root = project_root()
    if root is None:
        bootstrap_repository(sys.argv[1:])
        return 0

    use_colab = args.mode == "colab" or (
        args.mode == "auto" and is_colab()
    )
    if args.mode == "local" and is_colab():
        raise RuntimeError(
            "Colab managed runtimes are not used as public web hosts. "
            "Use --mode colab for checks, or run the browser demo on a teammate's computer."
        )

    if not use_colab:
        enter_local_venv(root, sys.argv[1:])

    drive_database_path = None
    drive_log_path = None
    if use_colab:
        (
            database_path,
            drive_database_path,
            log_path,
            drive_log_path,
        ) = colab_storage_paths(root)
    else:
        database_path = root / "data" / "shrinkhala.sqlite3"
        database_path.parent.mkdir(parents=True, exist_ok=True)
        log_path = root / "data" / "last_start.log"

    os.environ["SHRINKHALA_DB_PATH"] = str(database_path)
    say(f"Repository: {root}")
    say(f"Python:     {platform.python_version()}")
    say(f"Mode:       {'Colab build and test' if use_colab else 'local browser demo'}")

    run_step(
        "Install Python dependencies",
        [sys.executable, "-m", "pip", "install", "--upgrade", "pip"],
        root,
    )
    run_step(
        "Install Shrinkhala and API/test extras",
        [sys.executable, "-m", "pip", "install", "-e", ".[api,test]"],
        root,
        log_path,
    )

    node_binary, npm_prefix = ensure_node()
    frontend = root / "frontend-react"
    say(f"\nNode.js: {node_binary}")
    previous_path = os.environ.get("PATH", "")
    os.environ["PATH"] = str(Path(node_binary).parent) + os.pathsep + previous_path
    try:
        run_step(
            "Install React dependencies",
            [*npm_prefix, "install", "--no-audit", "--no-fund"],
            frontend,
            log_path,
        )
        run_step(
            "Build React frontend",
            [*npm_prefix, "run", "build"],
            frontend,
            log_path,
        )
        run_step(
            "Initialise SQLite database",
            [
                sys.executable, "-c",
                "from shrinkhala_api.storage import SQLiteSessionStore; "
                "store=SQLiteSessionStore(); print('SQLite ready:', store.path)",
            ],
            root,
            log_path,
        )
        if not args.skip_tests:
            run_step(
                "Python test suite",
                [sys.executable, "-m", "pytest", "-q"],
                root,
                log_path,
            )
            run_step(
                "Frontend integrity tests",
                [node_binary, str(root / "frontend" / "test_audit.js")],
                root,
                log_path,
            )
    finally:
        os.environ["PATH"] = previous_path

    if use_colab:
        backup_colab_state(
            database_path,
            drive_database_path,
            log_path,
            drive_log_path,
        )
        say("\nColab checks completed. No web server or public tunnel was started.")
        say(f"Runtime SQLite file: {database_path}")
        say("Run python start.py on the teammate's computer for the browser demonstration.")
        return 0

    return start_server(root)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        say("\nCancelled.")
        raise SystemExit(130)
    except Exception as error:
        say(f"\nStartup failed: {type(error).__name__}: {error}")
        raise SystemExit(1)
