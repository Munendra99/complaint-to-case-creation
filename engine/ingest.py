"""Multi-format complaint ingestion (text, Word, scanned PDF, image, audio recording)."""

from __future__ import annotations

import base64
import io
import os
import re
import zlib
from pathlib import Path

from docx import Document
from PIL import Image

from .models import QualityAssessment, SourceFormat


def detect_source_format(filename: str, explicit_format: str | None = None) -> SourceFormat:
    ext = Path(filename or "").suffix.lower()
    if ext in {".docx", ".doc"}:
        return "word_document"
    if ext == ".pdf":
        return "scanned_document"
    if ext in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff"}:
        return "image"
    if ext in {".wav", ".mp3", ".m4a", ".ogg", ".webm"}:
        return "recording"
    if explicit_format in {
        "text",
        "scanned_document",
        "image",
        "word_document",
        "recording",
    }:
        return explicit_format  # type: ignore[return-value]
    return "text"


def _is_readable_text(s: str) -> bool:
    """Reject binary Mojibake or compressed stream bytes disguised as text."""
    stripped = (s or "").strip()
    if len(stripped) < 1:
        return False
    if any((ord(ch) < 32 and ch not in "\t\n\r") or ch == "\ufffd" for ch in stripped):
        return False
    good = sum(
        1
        for ch in stripped
        if (32 <= ord(ch) <= 126)
        or ch in "\t\n\r"
        or (0x0900 <= ord(ch) <= 0x097F)
        or (0x2000 <= ord(ch) <= 0x20CF)
    )
    return (good / len(stripped)) >= 0.85


def _looks_like_noisy_ocr(text: str) -> bool:
    """Detect broken stamp-only OCR fragments so full-page Vision OCR still runs."""
    stripped = (text or "").strip()
    if len(stripped) < 250:
        return True
    tokens = re.findall(r"[A-Za-z\u0900-\u097F]+", stripped)
    if len(tokens) < 25:
        return True
    long_alpha_words = sum(1 for t in tokens if len(t) >= 3)
    return (long_alpha_words / len(tokens)) < 0.50


def _decode_pdf_literal(raw_bytes: bytes) -> str:
    """Decode a PDF literal string (...) handling escapes and optional UTF-16BE BOM."""
    if raw_bytes.startswith(b"\xfe\xff"):
        try:
            return raw_bytes[2:].decode("utf-16-be", errors="ignore")
        except Exception:
            return ""
    out = bytearray()
    i = 0
    n = len(raw_bytes)
    while i < n:
        b = raw_bytes[i]
        if b == 92 and i + 1 < n:
            nxt = raw_bytes[i + 1]
            if nxt == ord("n"):
                out.append(10)
                i += 2
                continue
            if nxt == ord("r"):
                out.append(13)
                i += 2
                continue
            if nxt == ord("t"):
                out.append(9)
                i += 2
                continue
            if nxt in (ord("("), ord(")"), 92):
                out.append(nxt)
                i += 2
                continue
            if 48 <= nxt <= 55:
                oct_digits = bytes([nxt])
                j = i + 2
                while j < min(n, i + 4) and 48 <= raw_bytes[j] <= 55:
                    oct_digits += bytes([raw_bytes[j]])
                    j += 1
                out.append(int(oct_digits, 8) & 0xFF)
                i = j
                continue
            i += 2
            continue
        out.append(b)
        i += 1
    try:
        return out.decode("utf-8")
    except UnicodeDecodeError:
        return out.decode("latin-1", errors="ignore")


def _decode_pdf_hex(hex_bytes: bytes) -> str:
    cleaned = re.sub(rb"\s+", b"", hex_bytes)
    if len(cleaned) % 2 == 1:
        cleaned += b"0"
    try:
        raw = bytes.fromhex(cleaned.decode("ascii"))
    except Exception:
        return ""
    if raw.startswith(b"\xfe\xff"):
        return raw[2:].decode("utf-16-be", errors="ignore")
    # Check if UTF-16BE without BOM (every second byte is 0x00 for ASCII)
    if len(raw) >= 4 and len(raw) % 2 == 0 and sum(1 for k in range(0, len(raw), 2) if raw[k] == 0) >= len(raw) // 4:
        return raw.decode("utf-16-be", errors="ignore")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1", errors="ignore")


def _extract_pdf_text_operators(stream_bytes: bytes) -> list[str]:
    """Extract readable text from BT ... ET blocks, handling Tj, TJ kerning, and hex strings."""
    chunks: list[str] = []
    bt_blocks = re.findall(rb"\bBT\b(.*?)\bET\b", stream_bytes, re.S)
    for block in bt_blocks:
        parts: list[str] = []
        i = 0
        n = len(block)
        while i < n:
            ch = block[i]
            if ch == ord("("):
                depth = 1
                i += 1
                start = i
                while i < n and depth > 0:
                    if block[i] == 92 and i + 1 < n:
                        i += 2
                        continue
                    if block[i] == ord("("):
                        depth += 1
                    elif block[i] == ord(")"):
                        depth -= 1
                        if depth == 0:
                            break
                    i += 1
                decoded = _decode_pdf_literal(block[start:i])
                if _is_readable_text(decoded):
                    parts.append(decoded)
            elif ch == ord("<") and i + 1 < n and block[i + 1] != ord("<"):
                end_hex = block.find(b">", i + 1)
                if end_hex != -1:
                    decoded = _decode_pdf_hex(block[i + 1 : end_hex])
                    if _is_readable_text(decoded):
                        parts.append(decoded)
                    i = end_hex
            elif ch == ord("["):
                # TJ array: collect strings and add spaces only on large negative kerning (<-120) or end
                end_arr = block.find(b"]", i + 1)
                if end_arr != -1:
                    arr_slice = block[i + 1 : end_arr]
                    arr_buf: list[str] = []
                    k = 0
                    m = len(arr_slice)
                    while k < m:
                        if arr_slice[k] == ord("("):
                            depth = 1
                            k += 1
                            st = k
                            while k < m and depth > 0:
                                if arr_slice[k] == 92 and k + 1 < m:
                                    k += 2
                                    continue
                                if arr_slice[k] == ord("("):
                                    depth += 1
                                elif arr_slice[k] == ord(")"):
                                    depth -= 1
                                    if depth == 0:
                                        break
                                k += 1
                            dec = _decode_pdf_literal(arr_slice[st:k])
                            if _is_readable_text(dec):
                                arr_buf.append(dec)
                        elif arr_slice[k] == ord("<"):
                            eh = arr_slice.find(b">", k + 1)
                            if eh != -1:
                                dec = _decode_pdf_hex(arr_slice[k + 1 : eh])
                                if _is_readable_text(dec):
                                    arr_buf.append(dec)
                                k = eh
                        elif arr_slice[k] in b"-0123456789":
                            num_m = re.match(rb"-?\d+(?:\.\d+)?", arr_slice[k:])
                            if num_m:
                                val = float(num_m.group(0))
                                if val <= -120 and arr_buf and not arr_buf[-1].endswith(" "):
                                    arr_buf.append(" ")
                                k += len(num_m.group(0)) - 1
                        k += 1
                    joined = "".join(arr_buf).strip()
                    if joined and _is_readable_text(joined):
                        parts.append(joined)
                    i = end_arr
            i += 1

        line = " ".join(p.strip() for p in parts if p.strip())
        line = re.sub(r"\s+", " ", line).strip()
        if line and _is_readable_text(line) and any(c.isalnum() for c in line):
            chunks.append(line)
    return chunks


def _extract_balanced_pdf_dict(data: bytes, stream_pos: int) -> bytes:
    """Walk backward from `stream` keyword to capture the full enclosing `<< ... >>` dict."""
    lookback = data[max(0, stream_pos - 2000) : stream_pos].rstrip()
    if not lookback.endswith(b">>"):
        return b""
    depth = 0
    i = len(lookback) - 2
    while i >= 0:
        two = lookback[i : i + 2]
        if two == b">>":
            depth += 1
            i -= 2
            continue
        if two == b"<<":
            depth -= 1
            if depth == 0:
                return lookback[i:]
            i -= 2
            continue
        i -= 1
    return b""


def _decode_png_predictor(raw_px: bytes, width: int, channels: int) -> bytes:
    """Unfilter PNG Predictor 10-15 rows (1 filter byte + width*channels bytes per row)."""
    stride = width * channels
    row_len = stride + 1
    if len(raw_px) % row_len != 0:
        return b""
    height = len(raw_px) // row_len
    out = bytearray(height * stride)
    prev_row = bytearray(stride)
    for r in range(height):
        offset = r * row_len
        ftype = raw_px[offset]
        cur = raw_px[offset + 1 : offset + row_len]
        recon = bytearray(stride)
        if ftype == 0:
            recon[:] = cur
        elif ftype == 1:
            for c in range(stride):
                left = recon[c - channels] if c >= channels else 0
                recon[c] = (cur[c] + left) & 0xFF
        elif ftype == 2:
            for c in range(stride):
                recon[c] = (cur[c] + prev_row[c]) & 0xFF
        elif ftype == 3:
            for c in range(stride):
                left = recon[c - channels] if c >= channels else 0
                recon[c] = (cur[c] + ((left + prev_row[c]) >> 1)) & 0xFF
        elif ftype == 4:
            for c in range(stride):
                a = recon[c - channels] if c >= channels else 0
                b = prev_row[c]
                cc = prev_row[c - channels] if c >= channels else 0
                p = a + b - cc
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - cc)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else cc)
                recon[c] = (cur[c] + pr) & 0xFF
        else:
            return b""
        out[r * stride : (r + 1) * stride] = recon
        prev_row = recon
    return bytes(out)


def _try_groq_vision_ocr(image_bytes: bytes, mime_type: str = "image/jpeg") -> tuple[str, str]:
    """Optionally transcribe a scanned page or image using Groq Vision if configured."""
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if not groq_key or groq_key.startswith("gsk_your_"):
        return "", "GROQ_API_KEY not configured"
    try:
        from groq import Groq

        b64 = base64.b64encode(image_bytes).decode("ascii")
        client = Groq(api_key=groq_key, timeout=20.0)
        completion = client.chat.completions.create(
            model="meta-llama/llama-4-scout-17b-16e-instruct",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": (
                                "Transcribe ALL readable text from this police complaint / FIR document image verbatim, "
                                "including headers, dates, complainant/suspect names, phone numbers, addresses, "
                                "bank/UPI details, and the full narrative body. If a phrase is illegible, mark only "
                                "that phrase as [illegible]. Return plain text only."
                            ),
                        },
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{mime_type};base64,{b64}"},
                        },
                    ],
                }
            ],
            temperature=0.0,
            max_tokens=2400,
        )
        content = (completion.choices[0].message.content or "").strip()
        if content and _is_readable_text(content):
            return content, ""
        return "", "Vision OCR returned empty or non-text output"
    except Exception as exc:
        return "", f"{type(exc).__name__}: {str(exc)[:140]}"


def _extract_with_pymupdf(data: bytes) -> tuple[str, list[bytes], int, bool] | None:
    """Use PyMuPDF if installed for complete font-mapped text + page image rendering."""
    try:
        import pymupdf  # type: ignore
    except ImportError:
        return None

    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception:
        return None

    page_count = len(doc)
    if page_count == 0:
        return None

    page_texts: list[str] = []
    rendered_pages: list[bytes] = []
    has_images = False
    for idx, page in enumerate(doc):
        txt = (page.get_text("text") or "").strip()
        if txt:
            page_texts.append(txt)
        if page.get_images(full=False):
            has_images = True
        if idx < 8:
            pix = page.get_pixmap(dpi=200)
            rendered_pages.append(pix.tobytes("jpeg"))
    joined = "\n\n".join(page_texts).strip()
    return joined, rendered_pages, page_count, has_images


def _extract_pdf_text(data: bytes) -> tuple[str, list[str]]:
    warnings: list[str] = []
    page_count = 1
    has_page_images = False
    preserve_page_order = False

    fitz_result = _extract_with_pymupdf(data)
    if fitz_result is not None:
        text, rendered_pages, page_count, has_page_images = fitz_result
        embedded_images = rendered_pages
        preserve_page_order = True
    else:
        lines: list[str] = []
        embedded_images = []

        for match in re.finditer(rb"stream\r?\n(.*?)\r?\n?endstream", data, re.S):
            dict_bytes = _extract_balanced_pdf_dict(data, match.start())
            stream_raw = match.group(1)

            # Extract embedded JPEGs anywhere in an Image or DCTDecode stream
            if b"\xff\xd8\xff" in stream_raw and (
                re.search(rb"/Subtype\s*/Image|/DCTDecode", dict_bytes) or not dict_bytes
            ):
                start_jpg = stream_raw.find(b"\xff\xd8\xff")
                end_jpg = stream_raw.rfind(b"\xff\xd9")
                if end_jpg > start_jpg:
                    embedded_images.append(stream_raw[start_jpg : end_jpg + 2])
                continue

            if re.search(rb"/Subtype\s*/Image|/JBIG2Decode|/JPXDecode|/FontFile", dict_bytes):
                if b"/Subtype" in dict_bytes and b"/Image" in dict_bytes and b"/FlateDecode" in dict_bytes:
                    w_m = re.search(rb"/Width\s+(\d+)", dict_bytes)
                    h_m = re.search(rb"/Height\s+(\d+)", dict_bytes)
                    if w_m and h_m:
                        try:
                            w, h = int(w_m.group(1)), int(h_m.group(1))
                            raw_px = zlib.decompress(stream_raw)
                            channels = 3 if b"/DeviceRGB" in dict_bytes else 1
                            if len(raw_px) == w * h * 3:
                                mode, img_bytes = "RGB", raw_px
                            elif len(raw_px) == w * h:
                                mode, img_bytes = "L", raw_px
                            elif len(raw_px) == (w * channels + 1) * h:
                                img_bytes = _decode_png_predictor(raw_px, w, channels)
                                mode = "RGB" if channels == 3 else "L"
                            else:
                                mode, img_bytes = "", b""
                            if mode and img_bytes and w >= 120 and h >= 120:
                                im = Image.frombytes(mode, (w, h), img_bytes)
                                buf = io.BytesIO()
                                im.convert("RGB").save(buf, format="JPEG", quality=88)
                                embedded_images.append(buf.getvalue())
                        except Exception:
                            pass
                continue

            candidate = stream_raw
            if b"/FlateDecode" in dict_bytes or (len(stream_raw) >= 2 and stream_raw[0] == 0x78):
                try:
                    candidate = zlib.decompress(stream_raw)
                except Exception:
                    continue

            lines.extend(_extract_pdf_text_operators(candidate))

        text = "\n".join(lines).strip()

    if not preserve_page_order:
        # Sort raw XObject images largest-first so full-page scans precede small logos/stamps
        embedded_images.sort(key=len, reverse=True)

    sparse_scanned_ocr = has_page_images and (len(text) / max(1, page_count)) < 220

    # If extracted text is missing, sparse on an image PDF, or looks like partial stamp OCR, run Vision OCR
    if embedded_images and (_looks_like_noisy_ocr(text) or sparse_scanned_ocr):
        ocr_pages: list[str] = []
        ocr_errors: list[str] = []
        for img_bytes in embedded_images[:8]:
            ocr_text, err = _try_groq_vision_ocr(img_bytes, "image/jpeg")
            if ocr_text:
                ocr_pages.append(ocr_text)
            elif err and err not in ocr_errors:
                ocr_errors.append(err)

        combined_ocr = "\n\n".join(ocr_pages).strip()
        if len(combined_ocr) > len(text):
            text = combined_ocr
            warnings.append(
                f"Scanned PDF transcribed via Vision OCR ({len(ocr_pages)} page(s)). "
                "Verify names, phone numbers, and amounts against the original scan."
            )
        elif ocr_errors:
            warnings.append(
                f"Scanned PDF contains {len(embedded_images)} page image(s), but Vision OCR could not run "
                f"({'; '.join(ocr_errors[:2])})."
            )

    if len(text) < 35:
        text = ""
        warnings.append(
            "PDF has no extractable text layer (or uses non-JPEG/CCITT scanned encoding). "
            "Please paste the complaint narrative or upload a clearer JPEG/PNG scan."
        )
    elif _looks_like_noisy_ocr(text) and not embedded_images:
        warnings.append(
            "PDF uses custom/subset font encoding or partial OCR text layer; full text could not be decoded. "
            "Install PyMuPDF (fitz) or upload page images (.png/.jpg) for complete OCR."
        )

    return text, warnings


def _inspect_image(data: bytes, filename: str) -> tuple[str, list[str]]:
    warnings: list[str] = []
    ocr_text = ""
    try:
        img = Image.open(io.BytesIO(data))
        width, height = img.size
        mode = img.mode
        ext = Path(filename or "").suffix.lower()
        mime = "image/png" if ext == ".png" else "image/jpeg"
        ocr_text, ocr_err = _try_groq_vision_ocr(data, mime)

        if width < 320 or height < 240:
            warnings.append(
                f"Low-resolution image ({width}x{height}px) for {filename}. "
                "Handwriting or printed identifiers may be unreadable."
            )
        elif ocr_text:
            warnings.append(
                f"Image '{filename}' ({width}x{height}px, {mode}) transcribed via Vision OCR. "
                "Verify extracted details against the visual scan before approval."
            )
        else:
            extra = f" ({ocr_err})" if ocr_err else ""
            warnings.append(
                f"Image attachment '{filename}' ({width}x{height}px, {mode}) ingested{extra}. "
                "Verify or paste the transcript against the visual scan before approval."
            )
    except Exception:
        warnings.append(f"Could not decode image '{filename}'. Please re-upload a clearer scan.")
    return ocr_text, warnings


def _transcribe_audio_if_possible(data: bytes, filename: str) -> tuple[str, list[str]]:
    warnings: list[str] = []
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if groq_key and not groq_key.startswith("gsk_your_"):
        try:
            from groq import Groq

            client = Groq(api_key=groq_key)
            resp = client.audio.transcriptions.create(
                file=(filename or "recording.wav", data),
                model="whisper-large-v3-turbo",
            )
            transcript = getattr(resp, "text", "") or ""
            if transcript.strip():
                return transcript.strip(), warnings
        except Exception as exc:
            warnings.append(f"Audio auto-transcription unavailable ({type(exc).__name__}); using provided notes.")
    else:
        warnings.append(
            f"Audio recording '{filename}' attached. Automatic speech-to-text requires GROQ_API_KEY "
            "or a manual officer transcript in the complaint box."
        )
    return "", warnings


def assess_text_quality(text: str, base_warnings: list[str]) -> QualityAssessment:
    warnings = list(base_warnings)
    stripped = (text or "").strip()
    alpha_chars = sum(c.isalnum() for c in stripped)
    illegible_markers = len(re.findall(r"\[illegible|unreadable|\?\?\?|\.\.\.", stripped, re.I))

    score = 92
    readable = True

    if alpha_chars < 35:
        readable = False
        score = 20
        warnings.append("Complaint content is too short or unreadable to form reliable case facts.")
    elif alpha_chars < 110:
        score -= 30
        warnings.append("Complaint narrative is brief; missing timeline, suspect, or identifier details.")

    if illegible_markers > 0:
        readable = False if alpha_chars < 180 else True
        score -= min(45, illegible_markers * 20)
        warnings.append(
            f"Detected {illegible_markers} illegible/redacted marker(s) in source document. "
            "Manual verification required before FIR or case registration."
        )

    return QualityAssessment(
        readable=readable,
        completeness_score=max(10, min(100, score)),
        warnings=warnings,
    )


def parse_uploaded_complaint(
    *,
    raw_text: str = "",
    file_bytes: bytes | None = None,
    filename: str = "",
    explicit_format: str | None = None,
) -> tuple[str, SourceFormat, QualityAssessment]:
    """Parse complaint payload across text, Word, PDF, image, and recording formats."""
    source_format = detect_source_format(filename, explicit_format)
    warnings: list[str] = []
    extracted_text = (raw_text or "").strip()

    if file_bytes:
        ext = Path(filename or "").suffix.lower()
        if ext in {".txt", ".md", ".csv", ".json"}:
            file_text = file_bytes.decode("utf-8", errors="replace").strip()
            extracted_text = f"{extracted_text}\n\n{file_text}".strip() if extracted_text else file_text
        elif ext == ".docx":
            try:
                doc = Document(io.BytesIO(file_bytes))
                paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
                doc_text = "\n".join(paragraphs)
                extracted_text = f"{extracted_text}\n\n{doc_text}".strip() if extracted_text else doc_text
            except Exception:
                warnings.append(f"Failed to parse Word document '{filename}'.")
        elif ext == ".pdf":
            pdf_text, pdf_warnings = _extract_pdf_text(file_bytes)
            warnings.extend(pdf_warnings)
            if pdf_text:
                extracted_text = f"{extracted_text}\n\n{pdf_text}".strip() if extracted_text else pdf_text
        elif source_format == "image":
            img_text, img_warnings = _inspect_image(file_bytes, filename)
            warnings.extend(img_warnings)
            if img_text:
                extracted_text = f"{extracted_text}\n\n{img_text}".strip() if extracted_text else img_text
        elif source_format == "recording":
            transcript, audio_warnings = _transcribe_audio_if_possible(file_bytes, filename)
            warnings.extend(audio_warnings)
            if transcript:
                extracted_text = f"{extracted_text}\n\n{transcript}".strip() if extracted_text else transcript
        else:
            fallback_text = file_bytes.decode("utf-8", errors="ignore").strip()
            if fallback_text and _is_readable_text(fallback_text):
                extracted_text = f"{extracted_text}\n\n{fallback_text}".strip() if extracted_text else fallback_text

    quality = assess_text_quality(extracted_text, warnings)
    return extracted_text, source_format, quality
