"""메뉴 분석 라우터: POST /menu/analyze"""

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.ai.chains.image_analyzer import analyze_image
from app.ai.chains.menu_analyzer import analyze_menu

router = APIRouter(prefix="/menu", tags=["Menu"])

_ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
_MAX_SIZE = 5 * 1024 * 1024  # 5MB


@router.post("/analyze")
async def menu_analyze(image: UploadFile = File(...)):
    """한국 메뉴판 이미지를 업로드하면 각 메뉴 설명·알레르기·맵기 등을 반환합니다."""
    if image.content_type not in _ALLOWED_TYPES:
        raise HTTPException(status_code=415, detail=f"Unsupported image type: {image.content_type}")

    image_bytes = await image.read()
    if len(image_bytes) > _MAX_SIZE:
        raise HTTPException(status_code=413, detail="Image too large (max 5MB)")

    result = await analyze_menu(image_bytes, media_type=image.content_type)

    if "error" in result and "items" not in result:
        raise HTTPException(status_code=422, detail=result["error"])

    return result


@router.post("/image/analyze")
async def image_analyze(image: UploadFile = File(...), lang: str = Form("en")):
    """이미지를 업로드하면 타입을 감지해 메뉴 카드 또는 텍스트 설명을 반환합니다."""
    if image.content_type not in _ALLOWED_TYPES:
        raise HTTPException(status_code=415, detail=f"Unsupported image type: {image.content_type}")

    image_bytes = await image.read()
    if len(image_bytes) > _MAX_SIZE:
        raise HTTPException(status_code=413, detail="Image too large (max 5MB)")

    result = await analyze_image(image_bytes, media_type=image.content_type, lang=lang)

    if result.get("type") == "menu" and "error" in result and "items" not in result:
        raise HTTPException(status_code=422, detail=result["error"])

    return result
