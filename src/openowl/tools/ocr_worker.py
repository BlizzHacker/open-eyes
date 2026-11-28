"""Run both OCR passes in one short-lived process to release native memory."""
import json
import sys

from PIL import Image, ImageOps

_MAX_DIMENSION = 4096


def words_from_results(results, scale_factor: float) -> list[dict]:
    if not results:
        return []
    # Convert line-level results to word-level dicts
    words = []
    min_confidence = 0.3
    for box_points, text, confidence in results:
        if confidence < min_confidence:
            continue
        xs = [p[0] for p in box_points]
        ys = [p[1] for p in box_points]
        line_x = round(min(xs))
        line_y = round(min(ys))
        line_w = round(max(xs) - min(xs))
        line_h = round(max(ys) - min(ys))

        parts = text.split()
        if not parts:
            continue
        if len(parts) == 1:
            words.append({
                "text": text.strip(),
                "x": line_x, "y": line_y,
                "width": line_w, "height": line_h,
            })
        else:
            total_chars = sum(len(p) for p in parts)
            if total_chars == 0:
                continue
            cursor_x = line_x
            for part in parts:
                frac = len(part) / total_chars
                part_w = round(line_w * frac)
                words.append({
                    "text": part,
                    "x": cursor_x, "y": line_y,
                    "width": part_w, "height": line_h,
                })
                cursor_x += part_w

    # Rescale coordinates back to original resolution
    if scale_factor < 1.0:
        inv = 1.0 / scale_factor
        for item in words:
            item["x"] = round(item["x"] * inv)
            item["y"] = round(item["y"] * inv)
            item["width"] = round(item["width"] * inv)
            item["height"] = round(item["height"] * inv)

    return words


def scan(path: str) -> tuple[list[dict], list[dict]]:
    import numpy as np
    from rapidocr_onnxruntime import RapidOCR

    with Image.open(path) as source:
        image = source.convert("RGB")
    scale = min(1.0, _MAX_DIMENSION / max(image.size))
    if scale < 1:
        image = image.resize(tuple(max(1, round(x * scale)) for x in image.size), Image.LANCZOS)

    engine = RapidOCR(intra_op_num_threads=1, inter_op_num_threads=1)
    normal, _ = engine(np.asarray(image))
    inverted, _ = engine(np.asarray(ImageOps.invert(image)))
    return words_from_results(normal, scale), words_from_results(inverted, scale)


if __name__ == "__main__":
    # ASCII-only JSON keeps the pipe encoding independent of the host locale.
    print(json.dumps(scan(sys.argv[1])))
