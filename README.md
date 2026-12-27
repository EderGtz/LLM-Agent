# AI Agent - Autonomous Coding Assistant

A small command-line agent that reads, runs and fixes Python code. Gemini decides the next step, and four local tools carry it out: list files, read a file, write a file, and run a Python file.

I built it to understand how tools like Claude Code or OpenCode work inside.

![The agent finds and fixes an operator precedence bug](docs/demo.gif)

## How it works

1. The prompt and the description of the tools are sent to the model.
2. The model answers with the functions it wants to call.
3. The agent runs them and sends the results back, including the traceback when a program fails.
4. The loop ends when the model gives a final answer, or after 20 iterations.

## Safety

The model writes the code that runs, so that code is treated as untrusted:

- **Files:** every tool resolves links and rejects paths outside the working directory.
- **Execution:** programs run in a Docker container without network or privileges, with limits on memory, CPU, processes and time. It can read the working directory but not change it.
- **No fallback:** without Docker, the code does not run.

Limits to keep in mind: the agent can overwrite any file inside the working directory, so use it on a project under version control. The files it reads are sent to the Gemini API. A container reduces the risk, but it is not a virtual machine.

## Setup

You need Python 3.12, [uv](https://docs.astral.sh/uv/), Docker on Linux or macOS, and a [Gemini API key](https://aistudio.google.com/apikey).

```bash
uv sync
docker pull python:3.12-slim
echo 'GEMINI_API_KEY=your-key' > .env
```

## Usage

```bash
uv run main.py "Fix the bug: 3 + 7 * 2 should be 17"
uv run main.py "Explain how the calculator works" --verbose
```

The agent works on the sample application in `calculator/`. Change `WORKING_DIR` in `config.py` to use another folder, and `MODEL` to use another model.

## Tests

```bash
uv run python -m unittest discover -s tests -t .
```

The sandbox tests are skipped if Docker or the image is not available. They do not call the Gemini API.
