import os
import subprocess
import uuid
from google.genai import types

from config import MAX_CHARS, RUN_TIMEOUT_SECONDS, SANDBOX_IMAGE
from functions.paths import resolve_inside

DOCKER_ERROR_CODE = 125
TIMEOUT_CODE = 124

#The model writes the code that runs here, so it cannot be trusted. The container
#has no network, no privileges, and can read the working directory but not change it
def build_command(container_name, path_to_wd, relative_path, args):
    return [
        "docker", "run", "--rm", "--pull", "never", "--name", container_name,
        "--network", "none",
        "--read-only", "--tmpfs", "/tmp:size=16m",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "--memory", "256m", "--memory-swap", "256m", "--cpus", "1", "--pids-limit", "64",
        "--user", f"{os.getuid()}:{os.getgid()}",
        "--env", "PYTHONDONTWRITEBYTECODE=1",
        "--mount", f"type=bind,src={path_to_wd},dst=/workspace,readonly",
        "--workdir", "/workspace",
        SANDBOX_IMAGE,
        "timeout", "-k", "1", str(RUN_TIMEOUT_SECONDS),
        "python3", relative_path, *args,
    ]

def shorten(text):
    if len(text) <= MAX_CHARS:
        return text
    #Python prints the cause of an error at the end
    return f"[...first {len(text) - MAX_CHARS} characters removed]\n{text[-MAX_CHARS:]}"

def run_python_file(working_directory, file_path, args=None):

    path_to_wd = resolve_inside(working_directory, ".")
    path_to_file = resolve_inside(working_directory, file_path)

    if path_to_file is None:
        return f'Error: Cannot execute "{file_path}" as it is outside the permitted working directory'

    if not os.path.isfile(path_to_file):
        return f'Error: File "{file_path}" not found.'

    if not path_to_file.endswith(".py"):
        return f'Error: "{file_path}" is not a Python file.'

    container_name = f"llm-agent-{uuid.uuid4().hex}"
    relative_path = os.path.relpath(path_to_file, path_to_wd)
    command = build_command(container_name, path_to_wd, relative_path, args or [])

    try:
        result = subprocess.run(
            command,
            timeout=RUN_TIMEOUT_SECONDS + 15,
            capture_output=True,
            text=True,
            errors="replace")
    except FileNotFoundError:
        return "Error: Docker is not installed, and code only runs inside a container"
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "kill", container_name], capture_output=True)
        return "Error: the container did not finish in time"

    if result.returncode == DOCKER_ERROR_CODE:
        return f"Error: Docker could not start the container: {shorten(result.stderr)}"

    if result.returncode == TIMEOUT_CODE:
        return f"Error: the program took more than {RUN_TIMEOUT_SECONDS} seconds"

    if not result.stdout and not result.stderr and result.returncode == 0:
        return "No output produced"

    #The traceback is in STDERR, and the model needs it to fix the program
    return (
        f"Exit code: {result.returncode}\n"
        f"STDOUT:\n{shorten(result.stdout)}\n"
        f"STDERR:\n{shorten(result.stderr)}"
    )


schema_run_python_file = types.FunctionDeclaration(
    name = "run_python_file",
    description="Executes a Python script at the specified path within the working directory. It runs in a container without network that cannot change files. Returns the exit code, STDOUT and STDERR.",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "file_path": types.Schema(
                type=types.Type.STRING,
                description="The path of the Python file, relative to the working directory.",
            ),
            "args": types.Schema(
                type=types.Type.ARRAY,
                items=types.Schema(type=types.Type.STRING),
                description="Optional arguments to pass to the Python file."
            ),
        },
        required=["file_path"]
    ),
)
