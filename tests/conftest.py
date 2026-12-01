import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["LLM_PROVIDER"] = "none"          # the test suite never calls a model

from src.run_sql import DB, build  # noqa: E402


@pytest.fixture(scope="session")
def con():
    if not DB.exists():
        build(verbose=False)
    from src.agents.tools import open_readonly
    c = open_readonly()
    yield c
    c.close()


@pytest.fixture(scope="session")
def agents(con):
    from src.agents import get_agent
    return {a: get_agent(a, mode="none", con=con, write_traces=False) for a in ("finance", "sales", "marketing")}


@pytest.fixture()
def tools(con):
    from src.agents.tools import Tools
    from src.agents.tracing import Tracer
    return Tools(Tracer("test", write=False), con)
