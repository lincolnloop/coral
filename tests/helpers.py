"""Load a script from bin/, which has no .py extension, as a module."""

import importlib.machinery
import importlib.util
import sys
from pathlib import Path
from types import ModuleType

sys.dont_write_bytecode = True  # keep bin/ free of __pycache__
BIN = Path(__file__).resolve().parent.parent / 'bin'
sys.path.insert(0, str(BIN))  # the scripts import coral_env, as they do when run from bin/

import coral_env  # noqa: E402

# The tests never read a real .env: what the person running them has set isn't theirs to see.
coral_env.ENV_FILE = Path('/nonexistent/.env')


def load(name: str) -> ModuleType:
    module_name = f'coral_{name.replace("-", "_")}'
    loader = importlib.machinery.SourceFileLoader(module_name, str(BIN / name))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module
