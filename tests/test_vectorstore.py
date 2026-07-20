"""vectorstore 유틸리티 테스트."""

import pytest
from app.ai.core.vectorstore import validate_company_code, content_hash


def test_valid_company_codes():
    assert validate_company_code("ACME") == "ACME"
    assert validate_company_code("company-1") == "company-1"
    assert validate_company_code("test_org") == "test_org"


def test_invalid_company_codes():
    with pytest.raises(ValueError):
        validate_company_code("../../../etc")

    with pytest.raises(ValueError):
        validate_company_code("")

    with pytest.raises(ValueError):
        validate_company_code("a" * 51)

    with pytest.raises(ValueError):
        validate_company_code("hello world")

    with pytest.raises(ValueError):
        validate_company_code("company/code")


def test_content_hash_deterministic():
    h1 = content_hash("hello world")
    h2 = content_hash("hello world")
    assert h1 == h2


def test_content_hash_differs():
    h1 = content_hash("hello")
    h2 = content_hash("world")
    assert h1 != h2
