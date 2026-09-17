"""The Python snippets published in the docs must at least compile.

A syntax error in a README is a defect users copy straight into their bot, so
this gate compiles every fenced ``python`` block of both READMEs.
"""

import pathlib
import re

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
READMES = ("readme.md", "PYPI_README.md")
FENCED_PYTHON = re.compile(r"```python\n(.*?)```", re.DOTALL)


def _snippets(filename):
    return FENCED_PYTHON.findall((REPO_ROOT / filename).read_text())


@pytest.mark.parametrize("filename", READMES)
def test_the_readme_ships_code_samples(filename):
    assert len(_snippets(filename)) >= 5


@pytest.mark.parametrize("filename", READMES)
def test_every_python_snippet_compiles(filename):
    for index, snippet in enumerate(_snippets(filename), start=1):
        body = "".join(f"    {line}\n" for line in snippet.split("\n"))
        source = f"async def _snippet_{index}():\n{body}"
        try:
            compile(source, f"{filename}#snippet{index}", "exec")
        except SyntaxError as error:
            pytest.fail(f"{filename} snippet {index} is not valid Python: {error}")
