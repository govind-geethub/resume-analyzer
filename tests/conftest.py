import os
from pathlib import Path
from types import SimpleNamespace

# must run BEFORE package is imported, config raises error when GROQ_API_KEY is missing
os.environ.setdefault("GROQ_API_KEY", "test-key")

import pytest

from resume_analyzer import llm
from resume_analyzer.readers import ResumeFile


class BlockedClient:
    """Installed in every test, so nothing can reach the API by accident"""
    def __init__(self):
        self.chat = SimpleNamespace(completions = SimpleNamespace(create = self._blocked))

    @staticmethod
    def _blocked(**kwargs):
        raise AssertionError("A test tried to call the real LLM API")

@pytest.fixture(autouse = True)
def block_real_api(monkeypatch):
    monkeypatch.setattr(llm, "client", BlockedClient())

class ScriptedClient:
    """A fake Groq client. Each returns next scripted item"""

    def __init__(self, script):
        self.script = list(script)
        self.calls = 0
        self.last_kwargs = None
        self.chat = SimpleNamespace(completions = SimpleNamespace(create = self._create))

    def _create(self, **kwargs):
        self.calls += 1
        self.last_kwargs = kwargs
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item

        # mimic response.choices[0].message.content
        message = SimpleNamespace(content = item)
        return SimpleNamespace(choices = [SimpleNamespace(message = message)])

@pytest.fixture
def script_llm(monkeypatch):
    """Usage: client = script_llm('{"a": 1}', SomeError(), ...)"""
    def install(*script):
        client = ScriptedClient(script)
        monkeypatch.setattr(llm, "client", client)
        monkeypatch.setattr(llm.time, "sleep", lambda seconds: None)    # no real time waiting
        return client
    return install

@pytest.fixture
def make_file():
    """Build a ResumeFile from plain text, without needing a real PDF"""
    def factory(text, pages = 1, tables = False):
        return ResumeFile(path = Path("test.pdf"), file_type = "pdf", text = text, page_count = pages, has_tables = tables)
    return factory