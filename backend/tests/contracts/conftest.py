from __future__ import annotations

import pytest
from example_material import load_example
from support import build_projection, build_snapshot


@pytest.fixture(scope="session")
def material():
    return load_example()


@pytest.fixture(scope="session")
def projection(material):
    return build_projection(material)


@pytest.fixture(scope="session")
def snapshot(material, projection):
    return build_snapshot(material, projection)
