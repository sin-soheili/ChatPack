"""Check the runnable examples and keep README readers pointed to the website."""

import pathlib
import re

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("filename", ["readme.md", "PYPI_README.md"])
def test_product_readmes_link_to_both_website_languages(filename):
    text = (REPO_ROOT / filename).read_text(encoding="utf-8")
    documentation = text.split("## Documentation", 1)[1].split("## Installation", 1)[0]
    assert "https://chatpack.setayesh-soheili.ir/docs/" in documentation
    assert "https://chatpack.setayesh-soheili.ir/fa/docs/" in documentation


@pytest.mark.parametrize("framework", ["pyrogram", "telethon", "aiogram"])
def test_runnable_quickstarts_compile(framework):
    path = REPO_ROOT / "examples" / f"{framework}_bot.py"
    compile(path.read_text(encoding="utf-8-sig"), str(path), "exec")


def test_repository_guide_examples_compile():
    guide = REPO_ROOT / "docs" / "README.md"
    snippets = re.findall(r"```python\n(.*?)```", guide.read_text(encoding="utf-8"), re.DOTALL)
    assert snippets
    for index, snippet in enumerate(snippets, start=1):
        body = "".join(f"    {line}\n" for line in snippet.splitlines())
        compile(f"async def example():\n{body}", f"{guide}#{index}", "exec")
