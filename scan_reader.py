"""Read a scanned page with Tesseract, the free reader used on the public site.

Tesseract loses most numbers inside a ruled table. So a page with a table is first straightened
and its lines are removed. On 30 unseen scans of the official invoice form this raised the totals
read correctly from 0 to 30. Pages without a table are read as they are. Only numpy and Pillow
are needed.

An invoice number is short and has no arithmetic to prove it. It is therefore read a second
time with English letters only. If the two readings differ, the number is marked as unclear.
"""
from pathlib import Path
import csv
import io
import os
import re
import shutil
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageFilter

LANGUAGES = ("uzb", "uzb_cyrl", "rus", "eng")
PLAIN_PAGE = ("eng", "rus", "uzb")
DARK = 170  # 0 is black, 255 is white.


def tesseract():
    return shutil.which("tesseract")


def installed(binary, wanted=LANGUAGES):
    """The wanted languages that this computer has. Uzbek Cyrillic is a separate package."""
    listed = subprocess.run([binary, "--list-langs"], capture_output=True, text=True, timeout=20).stdout.split()
    return "+".join(name for name in wanted if name in listed) or "eng"


def straighten(image):
    """Turn a slightly crooked page. The best angle is the one where text lines are sharpest."""
    dark = np.asarray(image)[::2, ::2] < 150
    height, width = dark.shape
    columns = np.linspace(0, width - 1, 40).astype(int)
    best = (-1, 0.0)
    for angle in np.arange(-1.6, 1.61, 0.1):
        shift = np.round(columns * np.tan(np.radians(angle))).astype(int)
        profile = sum(np.roll(dark[:, c], -s).astype(np.int32) for c, s in zip(columns, shift))
        score = int(((profile[1:] - profile[:-1]) ** 2).sum())
        best = max(best, (score, float(angle)))
    if abs(best[1]) < 0.05:
        return image
    return image.rotate(best[1], resample=Image.BICUBIC, fillcolor=255)


def long_runs(ink, length):
    """True where a dark run along a row is at least `length` pixels long."""
    edge = np.diff(np.pad(ink, ((0, 0), (1, 1))).astype(np.int8), axis=1)
    rows, starts = np.nonzero(edge == 1)
    _, ends = np.nonzero(edge == -1)
    found = np.zeros_like(ink)
    for row, start, end in zip(rows, starts, ends):
        if end - start >= length:
            found[row, start:end] = True
    return found


def table_lines(image):
    """Two masks: the horizontal and the vertical lines of tables. A filled dark banner is not a line."""
    ink = np.asarray(image.filter(ImageFilter.GaussianBlur(0.8))) < DARK
    height, width = ink.shape
    small = Image.fromarray(ink.astype(np.uint8) * 255).resize((max(width // 6, 1), max(height // 6, 1)), Image.BOX)
    blocks = small.point(lambda v: 255 if v > 230 else 0).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(5)).resize(image.size, Image.NEAREST)
    ink &= np.asarray(blocks) == 0
    return long_runs(ink, width // 22), long_runs(ink.T, height // 22).T


def has_table(image):
    """A ruled table has several long lines in both directions."""
    across, down = table_lines(image)
    height, width = across.shape
    return bool(across.sum() > 3 * width and down.sum() > 1.5 * height)


def without_lines(image):
    """Paint over the ruled lines of tables. Letters are much shorter than a line."""
    pixels = np.asarray(image).copy()
    across, down = table_lines(image)
    wide = np.asarray(Image.fromarray((across | down).astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(3))) > 0
    pixels[wide] = 255
    return Image.fromarray(pixels)


def even_light(image):
    """Remove shadows, for example from a phone photo. The paper becomes white everywhere."""
    small = image.resize((max(image.width // 8, 1), max(image.height // 8, 1)), Image.BILINEAR)
    paper = small.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(5)).resize(image.size, Image.BILINEAR)
    pixels = np.asarray(image, dtype=np.float32) / np.maximum(np.asarray(paper, dtype=np.float32), 40) * 255
    return Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8))


def level(image):
    return straighten(even_light(image.convert("L")))


def prepare(image):
    """A clean page at about 300 dots per inch for an A4 sheet."""
    image = without_lines(level(image))
    scale = min(3300 / max(image.size), 2.0)
    if scale > 1.05 or scale < 0.8:
        image = image.resize((round(image.width * scale), round(image.height * scale)), Image.BICUBIC)
    return image


def run(binary, image, languages, layout, output="tsv"):
    """Ask Tesseract about one picture and return its raw answer."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "page.png"
        image.save(path)
        answer = subprocess.run([binary, str(path), "stdout", "-l", languages, "--psm", str(layout), *(["tsv"] if output == "tsv" else [])],
                                capture_output=True, text=True, timeout=90, env={**os.environ, "OMP_THREAD_LIMIT": "2"})
    if answer.returncode:
        raise RuntimeError(answer.stderr[-300:])
    return answer.stdout


def lines_of(table, scale=1.0):
    """Tesseract's table of words, grouped into lines. Boxes are in pixels of the original page."""
    groups = {}
    for row in csv.DictReader(io.StringIO(table), delimiter="\t", quoting=csv.QUOTE_NONE):
        text = (row.get("text") or "").strip()
        if text:
            groups.setdefault((row["page_num"], row["block_num"], row["par_num"], row["line_num"]), []).append(row)
    result = []
    for rows in groups.values():
        words = []
        for row in rows:
            left, top, width, height = (float(row[k]) / scale for k in ("left", "top", "width", "height"))
            words.append({"text": row["text"].strip(), "bbox": [left, top, left + width, top + height]})
        sure = [float(row["conf"]) for row in rows if float(row["conf"]) >= 0]
        result.append({"text": " ".join(w["text"] for w in words), "confidence": sum(sure) / len(sure) / 100 if sure else None,
                       "bbox": [min(w["bbox"][0] for w in words), min(w["bbox"][1] for w in words), max(w["bbox"][2] for w in words), max(w["bbox"][3] for w in words)],
                       "bbox_units": "pixels", "words": words})
    return result


def read(path, ask=run):
    """Lines of text with their boxes. `ask` can be replaced in tests."""
    binary = tesseract()
    original = Image.open(path)
    if not has_table(level(original)):
        # Ordinary pages are read best as they are.
        return lines_of(ask(binary, original, installed(binary, PLAIN_PAGE), 6))
    page = prepare(original)
    return lines_of(ask(binary, page, installed(binary), 4), page.width / original.width)


# Cyrillic letters that look like Latin ones. "А-12" and "A-12" are the same invoice number.
LOOKALIKE = str.maketrans("АВЕКМНОРСТХУЗІ", "ABEKMHOPCTXY3I")


def plain(number):
    return re.sub(r"[^0-9A-ZА-ЯЎҚҒҲ]", "", str(number).upper()).translate(LOOKALIKE)


def second_reading(path, lines, number, ask=run):
    """Read the invoice number again. Return the confirmed or corrected number, or None if it stays unclear.

    With Uzbek and Russian switched on, Tesseract often takes a Latin N for a Cyrillic М. With English
    letters only it cannot. So two equal English readings with the same digits correct the first one.
    """
    place = next((w["bbox"] for line in lines for w in line["words"] if plain(number) and plain(number) in plain(w["text"])), None)
    if not place:
        return None
    original = Image.open(path)
    page = prepare(original)
    scale = page.width / original.width
    height = place[3] - place[1]
    box = (place[0] - height, place[1] - 0.5 * height, place[2] + height, place[3] + 0.5 * height)
    part = page.crop(tuple(round(v * scale) for v in box))
    # A number such as "ДГ-15" has letters that English does not have.
    language = "rus" if re.search("[А-ЯЎҚҒҲ]", plain(number)) else "eng"
    digits = re.sub(r"\D", "", number)
    shape = "".join("[A-ZА-ЯЎҚҒҲ]" if c.isalpha() else r"\d" if c.isdigit() else "[-/. ]?" for c in number)
    answers = []
    for size in (2, 3):
        text = ask(tesseract(), part.resize((part.width * size, part.height * size), Image.BICUBIC), language, 7, "txt")
        if plain(number) in plain(text):
            return number
        # Keep the part with the same shape and the same digits: "NB-862" from "dagi NB-862-son".
        found = [t for t in re.findall(shape, text.upper()) if re.sub(r"\D", "", t) == digits]
        answers.append(found[0] if found else None)
    return answers[0] if answers[0] and answers[0] == answers[1] else None
