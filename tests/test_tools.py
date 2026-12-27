import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from config import SANDBOX_IMAGE
from functions import run_python_file as runner
from functions.get_file_content import get_file_content
from functions.get_files_info import get_files_info
from functions.run_python_file import run_python_file
from functions.write_file import write_file


def sandbox_available():
    try:
        return subprocess.run(["docker", "image", "inspect", SANDBOX_IMAGE], capture_output=True).returncode == 0
    except FileNotFoundError:
        return False


class ToolTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        self.project = root / "project"
        self.project.mkdir()
        #Same beginning as the working directory: the old check accepted it
        self.neighbor = root / "project_secrets"
        self.neighbor.mkdir()
        self.secret = self.neighbor / "secret.py"
        self.secret.write_text("print('private')")

    def write(self, name, content):
        (self.project / name).write_text(content)


class PathLimitTest(ToolTest):
    def outside_paths(self):
        (self.project / "link.py").symlink_to(self.secret)
        return ["../project_secrets/secret.py", str(self.secret), "link.py"]

    def test_read_is_limited(self):
        for path in self.outside_paths():
            with self.subTest(path=path):
                self.assertIn("outside the permitted", get_file_content(self.project, path))

    def test_write_is_limited(self):
        for path in self.outside_paths():
            with self.subTest(path=path):
                self.assertIn("outside the permitted", write_file(self.project, path, "changed"))
        self.assertEqual(self.secret.read_text(), "print('private')")

    def test_run_is_limited(self):
        for path in self.outside_paths():
            with self.subTest(path=path):
                self.assertIn("outside the permitted", run_python_file(self.project, path))

    def test_list_is_limited(self):
        for path in ["..", "../project_secrets", "/"]:
            with self.subTest(path=path):
                self.assertIn("outside the permitted", get_files_info(self.project, path))


class FileToolTest(ToolTest):
    def test_write_then_read_and_list(self):
        self.assertIn("Successfully wrote", write_file(self.project, "a.txt", "hello"))
        self.assertEqual(get_file_content(self.project, "a.txt"), "hello")
        self.assertIn("a.txt: file_size=5 bytes, is_dir=False", get_files_info(self.project))

    def test_missing_file(self):
        self.assertIn("not found", get_file_content(self.project, "missing.txt"))
        self.assertIn("not found", run_python_file(self.project, "missing.py"))

    def test_only_python_files_run(self):
        self.write("a.txt", "hello")
        self.assertIn("is not a Python file", run_python_file(self.project, "a.txt"))

    def test_code_never_runs_without_docker(self):
        self.write("a.py", "print('ran')")
        with patch.object(runner.subprocess, "run", side_effect=FileNotFoundError):
            result = run_python_file(self.project, "a.py")
        self.assertIn("Docker is not installed", result)


@unittest.skipUnless(sandbox_available(), f"needs Docker and the image {SANDBOX_IMAGE}")
class SandboxTest(ToolTest):
    def run_code(self, code, args=None):
        self.write("program.py", code)
        return run_python_file(self.project, "program.py", args)

    def test_returns_output_and_arguments(self):
        result = self.run_code("import sys; print(sys.argv[1])", ["3 + 5"])
        self.assertIn("Exit code: 0", result)
        self.assertIn("3 + 5", result)

    def test_returns_the_traceback(self):
        result = self.run_code("print('before')\n1 / 0")
        self.assertIn("Exit code: 1", result)
        self.assertIn("before", result)
        self.assertIn("ZeroDivisionError", result)

    def test_cannot_change_the_project(self):
        self.assertIn("Read-only file system", self.run_code("open('new.txt', 'w')"))
        self.assertFalse((self.project / "new.txt").exists())

    def test_cannot_see_other_folders(self):
        result = self.run_code(f"print(open({str(self.secret)!r}).read())")
        self.assertIn("FileNotFoundError", result)

    def test_has_no_network(self):
        result = self.run_code("import socket; socket.create_connection(('1.1.1.1', 53), 3)")
        self.assertIn("Network is unreachable", result)

    def test_stops_a_program_that_does_not_end(self):
        with patch.object(runner, "RUN_TIMEOUT_SECONDS", 1):
            self.assertIn("more than 1 seconds", self.run_code("while True: pass"))


if __name__ == "__main__":
    unittest.main()
