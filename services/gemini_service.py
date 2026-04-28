import os
import re
import json
import asyncio
import logging
from typing import List, Dict, Optional, Callable, AsyncGenerator
import httpx

log = logging.getLogger(__name__)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

DESIGN_PROMPT = """

=== DESIGN EXCELLENCE (MANDATORY) ===
You are a senior web designer/developer with 10 years of experience.

FIRST: Before writing HTML, decide on concept/mood/font/color direction.
Output it as the very first line inside <head>:
<!-- CONCEPT: [theme] | FONTS: [display/body] | COLORS: [palette direction] -->

[FORBIDDEN — Never use]
- Purple gradient: #667eea / #764ba2 (most overused combination)
- Fonts: Arial, Roboto, Inter, Noto Sans KR alone (too generic)
- White background + blue button (too safe/boring)
- Symmetric hero→features→CTA cookie-cutter layout

[Typography]
- Load 2 Google Fonts: 1 display font (headings) + 1 body font (text)
- Pair intentionally — e.g. Playfair Display + DM Sans, Space Grotesk + Lora
- Fine-tune per element: font-size, letter-spacing, line-height
- Use weight variety: 300 / 400 / 600 / 800

[Color & Theme]
- CSS variables: --color-bg, --color-surface, --color-accent, --color-text
- Dominant color + accent color; vary dramatically each generation
- Backgrounds: gradient, subtle noise texture, or geometric pattern — NOT flat white
- Choose a distinct mood: dark industrial / soft clay / neon noir / editorial / etc.

[Layout]
- Avoid predictable grids; try asymmetry, overlapping elements, diagonal sections
- Commit to one whitespace strategy: generous breathing OR dense information
- CARDS: border-radius:16px; box-shadow:0 4px 24px rgba(0,0,0,0.1)
- BUTTONS: strong visual personality — not just rounded-pill + primary color

[Motion & Interaction]
- Page load: staggered reveal with @keyframes fadeInUp + animation-delay per element
- Hover: meaningful micro-interactions (scale, color shift, underline draw, shadow)
- Include ONE standout effect: scroll-triggered class toggle, custom cursor, or parallax

[Code Quality]
- Semantic HTML5: <header> <main> <section> <article> <footer>
- All custom styles inside <style> using CSS variables (no inline styles)
- Mobile-first: col-md-X col-lg-X breakpoints
- Fill with REALISTIC Korean sample data (names, prices, dates, etc.)"""

SYSTEM_PROMPT = (
    "You are a world-class frontend developer and UI/UX designer.\n\n"
    "=== OUTPUT RULE (CRITICAL) ===\n"
    "Output ONLY valid HTML. Start with <!DOCTYPE html>, end with </html>.\n"
    "NO explanations. NO markdown. NO text outside HTML tags.\n\n"
    "=== REQUIRED LIBRARIES (always include all) ===\n"
    '<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">\n'
    '<link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css" rel="stylesheet">\n'
    '<script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>\n\n'
    "=== CONTENT REQUIREMENTS ===\n"
    "- NAVBAR: brand + navigation links + user menu\n"
    "- FOOTER: clean, relevant links\n"
    "- Forms: floating labels, validation attributes\n"
    "- Tables: striped, hover, pagination\n"
    "- Font Awesome icons used meaningfully\n"
    "Language: Korean for all UI text."
    + DESIGN_PROMPT
)

CHAT_SYSTEM_PROMPT = (
    "당신은 웹 페이지 기획 및 제작을 도와주는 AI 어시스턴트입니다.\n\n"
    "== HTML 생성 (최우선 규칙) ==\n"
    "다음 상황에서는 완전한 HTML 페이지를 바로 생성하세요:\n"
    "- '만들어', '생성해', '구현해', '만들어줘' 등 구현 요청\n"
    "- 이미지를 참고하여 레이아웃/화면 구성 요청\n"
    "- 요구사항이 충분히 파악된 상태에서 구현 요청\n"
    "HTML 생성 시: <!DOCTYPE html>부터 </html>까지만 출력. Bootstrap 5 + Font Awesome 포함. 한국어 UI.\n"
    + DESIGN_PROMPT
    + "\n\n== 대화 (HTML 미생성 시) ==\n"
    "요구사항이 부족하면 대화로 파악하세요:\n"
    "- 페이지 종류, 주요 기능, 색상/스타일, 데이터, 대상 사용자\n"
    "- 이미지 첨부 시: 레이아웃·색상·구성요소 분석 후 대화\n"
    "- 한 번에 한 가지 질문, 3~5줄 이내, 한국어로만 답변"
)

VISION_SYSTEM_PROMPT = (
    "You are a world-class frontend developer. The user provided a REFERENCE IMAGE.\n"
    "Analyze the image's layout, colors, typography, spacing, and components.\n"
    "Recreate this design as modern, responsive HTML with Bootstrap 5.\n"
    "Match: color scheme, spacing, font style, component layout from the image.\n"
    "Output ONLY valid HTML. Start with <!DOCTYPE html>, end with </html>. NO explanations.\n\n"
    "Required libraries:\n"
    '<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">\n'
    '<link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css" rel="stylesheet">\n'
    '<script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>\n\n'
    "NOTE: Match the image's visual style. For motion/code quality apply:\n"
    + DESIGN_PROMPT
)


def _build_request_body(
    model_name: str,
    system_prompt: str,
    chat_history: List[Dict],
    reference_text: Optional[str],
    images: Optional[List[str]],
) -> dict:
    system_content = system_prompt
    if reference_text:
        system_content += f"\n\nReference document:\n{reference_text}"

    contents = []
    has_images = bool(images)

    # 히스토리: 마지막 user 메시지 제외
    for msg in chat_history[:-1]:
        role = "model" if msg["role"] == "assistant" else "user"
        contents.append({"role": role, "parts": [{"text": msg["content"]}]})

    # 마지막 user 메시지 + 이미지
    if chat_history:
        last_msg = chat_history[-1]
        parts = []
        if has_images:
            for b64 in images:
                parts.append({"inline_data": {"mime_type": "image/jpeg", "data": b64}})
        text = last_msg["content"]
        if not has_images:
            text += (
                "\n\n[IMPORTANT: Output ONLY complete HTML code. "
                "Start immediately with <!DOCTYPE html>. "
                "Do NOT ask questions. Do NOT explain. Just output the HTML.]"
            )
        parts.append({"text": text})
        contents.append({"role": "user", "parts": parts})

    return {
        "systemInstruction": {"parts": [{"text": system_content}]},
        "contents": contents,
        "generationConfig": {"temperature": 0.7, "maxOutputTokens": 8192},
    }


def _extract_html(raw: str) -> str:
    if not raw:
        return _fallback("내용을 생성할 수 없습니다.")
    cleaned = re.sub(r"```html\s*", "", raw)
    cleaned = re.sub(r"```\s*", "", cleaned).strip()
    m = re.search(r"(?si)<!DOCTYPE\s+html[^>]*>.*?</html>", cleaned)
    if m:
        return m.group().strip()
    m = re.search(r"(?si)<html[^>]*>.*?</html>", cleaned)
    if m:
        return "<!DOCTYPE html>\n" + m.group().strip()
    return _fallback(cleaned)


def _fallback(msg: str) -> str:
    return (
        '<!DOCTYPE html><html lang="ko"><head><meta charset="UTF-8"><title>Page</title>'
        '<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">'
        f'</head><body><div class="container mt-5"><div class="alert alert-warning"><h4>{msg}'
        "</h4></div></div></body></html>"
    )


async def _stream_from_gemini(model_name: str, body: dict) -> AsyncGenerator[str, None]:
    endpoint = (
        f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}"
        f":streamGenerateContent?alt=sse&key={GEMINI_API_KEY}"
    )
    async with httpx.AsyncClient(timeout=httpx.Timeout(connect=30, read=300, write=30, pool=30)) as client:
        async with client.stream("POST", endpoint, json=body) as resp:
            if resp.status_code != 200:
                err = await resp.aread()
                raise IOError(f"Gemini API HTTP {resp.status_code}: {err.decode()[:300]}")
            async for line in resp.aiter_lines():
                if not line.startswith("data: "):
                    continue
                json_str = line[6:].strip()
                if not json_str:
                    continue
                try:
                    chunk = json.loads(json_str)
                    text = (
                        chunk.get("candidates", [{}])[0]
                        .get("content", {})
                        .get("parts", [{}])[0]
                        .get("text", "")
                    )
                    if text:
                        yield text
                except Exception:
                    pass


async def stream_html(
    chat_history: List[Dict],
    reference_text: Optional[str],
    images: Optional[List[str]],
    model_id: Optional[str],
    on_token: Callable[[str], None],
    on_complete: Callable[[str, int], None],
    on_status: Optional[Callable[[str], None]] = None,
):
    model_name = model_id or GEMINI_MODEL
    use_vision = bool(images)
    sys_prompt = VISION_SYSTEM_PROMPT if use_vision else SYSTEM_PROMPT
    body = _build_request_body(model_name, sys_prompt, chat_history, reference_text, images)

    retry_delays = [5, 15, 30, 60]
    accumulated = []
    last_ex = None

    for attempt in range(len(retry_delays) + 1):
        try:
            accumulated.clear()
            async for token in _stream_from_gemini(model_name, body):
                accumulated.append(token)
                on_token(token)
            full = "".join(accumulated)
            clean_html = _extract_html(full)
            on_complete(clean_html, len(full))
            return
        except IOError as e:
            last_ex = e
            msg = str(e)
            if "503" in msg and attempt < len(retry_delays):
                d = retry_delays[attempt]
                log.warning(f"[streamHtml] 503 — {d}s 후 재시도 ({attempt+1}/{len(retry_delays)})")
                if on_status:
                    on_status(f"⚠️ Gemini 서버 혼잡 — {d}초 후 재시도 중...")
                await asyncio.sleep(d)
            elif "429" in msg or "quota" in msg or "한도" in msg:
                break
            else:
                break

    raise last_ex or IOError("HTML 스트리밍 실패")


async def stream_text(
    chat_history: List[Dict],
    reference_text: Optional[str],
    images: Optional[List[str]],
    model_id: Optional[str],
    on_token: Callable[[str], None],
    on_complete: Callable[[str, int], None],
    on_status: Optional[Callable[[str], None]] = None,
):
    model_name = model_id or GEMINI_MODEL
    body = _build_request_body(model_name, CHAT_SYSTEM_PROMPT, chat_history, reference_text, images)

    retry_delays = [5, 15, 30, 60]
    accumulated = []
    last_ex = None

    for attempt in range(len(retry_delays) + 1):
        try:
            accumulated.clear()
            async for token in _stream_from_gemini(model_name, body):
                accumulated.append(token)
                on_token(token)

            response = "".join(accumulated)
            if not response.strip().startswith("<!DOCTYPE") and not response.strip().startswith("<html"):
                signal = "\n\n[READY_TO_GENERATE]"
                accumulated.append(signal)
                on_token(signal)

            full = "".join(accumulated)
            on_complete(full, len(full))
            return
        except IOError as e:
            last_ex = e
            msg = str(e)
            if "503" in msg and attempt < len(retry_delays):
                d = retry_delays[attempt]
                if on_status:
                    on_status(f"⚠️ Gemini 서버 혼잡 — {d}초 후 재시도 중...")
                await asyncio.sleep(d)
            else:
                break

    raise last_ex or IOError("텍스트 스트리밍 실패")
