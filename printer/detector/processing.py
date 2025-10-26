import numpy as np
from PIL import Image, ImageDraw, ImageFont
import os

def iou(boxA, boxB):
    xA = max(boxA[0], boxB[0]); yA = max(boxA[1], boxB[1])
    xB = min(boxA[2], boxB[2]); yB = min(boxA[3], boxB[3])
    interW = max(0, xB - xA); interH = max(0, yB - yA)
    interArea = interW * interH
    boxAArea = max(1, (boxA[2]-boxA[0])) * max(1, (boxA[3]-boxA[1]))
    boxBArea = max(1, (boxB[2]-boxB[0])) * max(1, (boxB[3]-boxB[1]))
    return interArea / float(boxAArea + boxBArea - interArea + 1e-9)

def draw_boxes_and_save(img_bgr, detections, out_path_base):
    img_rgb = img_bgr[..., ::-1]
    pil = Image.fromarray(img_rgb)
    draw = ImageDraw.Draw(pil)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 16)
    except Exception:
        font = ImageFont.load_default()

    # рисуем рамки
    min_conf = 1.0
    for d in detections:
        x1, y1, x2, y2 = d["box"]
        conf = float(d.get("conf", 0.0))
        min_conf = min(min_conf, conf)
        label = f"spaghetti {conf:.2f}"
        draw.rectangle([x1, y1, x2, y2], outline="red", width=3)
        draw.text((x1 + 4, y1 + 4), label, fill="red", font=font)

    # добавляем уверенность к имени файла
    base, ext = os.path.splitext(out_path_base)
    out_path = f"{base}_{min_conf:.2f}{ext}"

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    pil.save(out_path)

    return out_path  # важно: возвращаем путь с уверенностью
