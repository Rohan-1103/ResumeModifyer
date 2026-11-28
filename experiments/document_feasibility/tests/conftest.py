import pytest

from experiments.document_feasibility.extract_pdf import extract_pdf
from experiments.document_feasibility.generate_fixtures import generate


@pytest.fixture(scope="session")
def corpus(tmp_path_factory):
    path = tmp_path_factory.mktemp("synthetic")
    return path, generate(path)


@pytest.fixture
def basic(corpus):
    path, _ = corpus
    return extract_pdf(path / "single_01.pdf").require()
