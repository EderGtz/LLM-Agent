from pathlib import Path

#Every tool uses this check, so the limit is the same for all of them
def resolve_inside(working_directory, path):
    """Return the absolute path, or None if it is outside the working directory.

    Links are followed first, and whole folder names are compared, so
    "calculator_secrets" is not accepted as part of "calculator"."""
    root = Path(working_directory).resolve()
    target = (root / path).resolve()
    if target.is_relative_to(root):
        return str(target)
    return None
