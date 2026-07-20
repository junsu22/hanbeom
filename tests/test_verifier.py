from app.services.no_result import detect_no_result


def test_detect_no_result_positive():
    assert detect_no_result("등록된 문서에서 관련 내용을 찾지 못했습니다.") is True
    assert detect_no_result("해당 정보가 없습니다.") is True
    assert detect_no_result("확인되지 않습니다.") is True


def test_detect_no_result_negative():
    assert detect_no_result("결과는 다음과 같습니다.") is False
    assert detect_no_result("해당 정책은 2024년부터 시행됩니다.") is False
