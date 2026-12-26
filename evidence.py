"""Checks on the files themselves: site photos and PDFs that were changed after they were saved.

Every result is a question. A crop, a new date or a second save can have an honest reason.
"""
from base64 import b64decode, b64encode
from collections import Counter
from datetime import datetime
from decimal import Decimal
from io import BytesIO
from math import asin, cos, radians, sin, sqrt
import re

import numpy as np
from PIL import Image, ImageFilter, ImageOps

from project_checks import NOT_CHECKED, PASSED, QUESTION, bank_source, money, number
from texts import T

SIZE = (64, 48)
SAME_PHOTO = 0.70  # On 48 open photos: 192 of 192 edited copies found, 0 of 700 different pairs matched.
# Fields that matter if they differ between two versions of one PDF.
WATCHED = ("invoice_id", "date", "supplier", "seller_tin", "buyer", "buyer_tin", "contract", "amount", "requested_amount", "paid_before", "borrower", "contractor", "claimed_stage", "approved_cost", "review_id", "review_result")


def paper_share(image):
    """The share of the picture that looks like white paper. A document is mostly paper, a site photo is not."""
    small = image.convert("HSV").resize((96, 96))
    pixels = np.asarray(small, dtype=int)
    return ((pixels[..., 1] < 45) & (pixels[..., 2] > 150)).mean()


def fingerprint(image):
    """A tiny grey copy of the photo, small enough for the bank's project file."""
    grey = ImageOps.exif_transpose(image).convert("L").resize(SIZE, Image.BOX)
    return b64encode(np.asarray(grey, dtype=np.uint8).tobytes()).decode()


def unpack(text):
    try:
        data = b64decode(str(text), validate=True)
    except ValueError:
        return None
    return np.frombuffer(data, dtype=np.uint8).reshape(SIZE[1], SIZE[0]) if len(data) == SIZE[0] * SIZE[1] else None


def detail(grid):
    """Remove light and sky, which look alike on every site. Only edges and shapes are left."""
    image = Image.fromarray(grid)
    flat = np.asarray(image, dtype=float) - np.asarray(image.filter(ImageFilter.GaussianBlur(4)), dtype=float)
    flat -= flat.mean()
    size = np.sqrt((flat ** 2).sum())
    return flat / size if size else flat


def one_way(whole, part):
    """The best match of `part` inside `whole`, for crops down to 60% of the width."""
    best, picture = 0.0, Image.fromarray(whole)
    target = Image.fromarray(part)
    for share in np.arange(1.0, 0.59, -0.05):
        width, height = round(SIZE[0] * share), round(SIZE[1] * share)
        small = detail(np.asarray(target.resize((width, height), Image.BOX)))
        for y in range(0, SIZE[1] - height + 1):
            for x in range(0, SIZE[0] - width + 1):
                window = whole[y:y + height, x:x + width]
                best = max(best, float((small * detail(window)).sum()))
    return best


def likeness(first, second):
    """0 is unrelated, 1 is the same photo. It works after resizing, compression, light changes and crops."""
    a, b = unpack(first), unpack(second)
    if a is None or b is None:
        return 0.0
    return max(one_way(a, b), one_way(b, a))


def read_photo(path):
    """Date, place and fingerprint of a site photo. Messengers usually remove the date and the place."""
    with Image.open(path) as image:
        result = {"fingerprint": fingerprint(image)}
        exif = image.getexif()
        taken = exif.get_ifd(0x8769).get(0x9003) or exif.get(0x0132)
        gps = exif.get_ifd(0x8825)
    try:
        result["taken"] = datetime.strptime(str(taken)[:19], "%Y:%m:%d %H:%M:%S").date().isoformat()
    except ValueError:
        pass
    try:
        place = [sum(float(v) / 60 ** i for i, v in enumerate(gps[key])) * (-1 if gps.get(side) in ("S", "W") else 1) for key, side in ((2, 1), (4, 3))]
        if abs(place[0]) <= 90 and abs(place[1]) <= 180 and any(place):
            result["latitude"], result["longitude"] = (round(v, 6) for v in place)
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        pass
    return result


def distance(a, b):
    """Metres between two points given in degrees."""
    (lat1, lon1), (lat2, lon2) = (tuple(map(radians, p)) for p in (a, b))
    return 2 * 6371000 * asin(sqrt(sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2))


def earlier_versions(data):
    """Older versions kept inside a PDF. An edit that is only added at the end leaves the old version in place."""
    ends, start = [], data.find(b"%%EOF")
    while start != -1:
        ends.append(start + 5)
        start = data.find(b"%%EOF", start + 5)
    # The last end is the file itself. A web-optimised file has an early end that is not a version.
    return [data[:end] for end in ends[:-1] if b"startxref" in data[max(0, end - 60):end] and b"/Linearized" not in data[:1200]][-5:]


def changes(old, new):
    """Fields that two versions of one document read differently."""
    clear = lambda f, k: None if f.get(k + "_ambiguous") or f.get(k + "_invalid") else f.get(k)
    return {k: (str(clear(old, k)), str(clear(new, k))) for k in WATCHED if clear(old, k) and clear(new, k) and clear(old, k) != clear(new, k)}


def replaced_numbers(old, new):
    """Numbers that stood on the page and are gone in the later version, and what came instead.

    A stamp, a note or a signature only adds text. An edit takes the old number away. So this finds
    an edit even when the new total does not add up and cannot be used as a field.
    """
    before, after = ([w[4] for page in doc for w in page.get_text("words")] for doc in (old, new))
    def groups(words, places):
        """Neighbours such as 260 000 000.00 are joined."""
        found, last = [], -2
        for i in places:
            found[-1:] = [found[-1] + " " + words[i]] if last == i - 1 else found[-1:] + [words[i]]
            last = i
        return list(dict.fromkeys(found))
    gone, came = groups(before, only_in(before, after)), groups(after, only_in(after, before))
    return (", ".join(gone[:4]), ", ".join(came[:4]) or "-") if gone else None


def only_in(first, second):
    """Places of the numbers that `first` has and `second` has not, or has fewer times."""
    left, places = Counter(second), []
    for i, word in enumerate(first):
        if left[word] > 0:
            left[word] -= 1
        elif re.search(r"\d", word):
            places.append(i)
    return places


def version_pictures(old, new):
    """The changed rows of the older and the sent version, with the changed numbers marked. Two PNG pictures."""
    for before, after in zip(old, new):
        words = [page.get_text("words") for page in (before, after)]
        marks = [[words[i][k][:4] for k in only_in([w[4] for w in words[i]], [w[4] for w in words[1 - i]])] for i in (0, 1)]
        if not marks[0]:
            continue
        both = marks[0] + marks[1]
        top, bottom = max(min(m[1] for m in both) - 60, before.rect.y0), min(max(m[3] for m in both) + 25, before.rect.y1)
        pictures = []
        for page, places in zip((before, after), marks):
            for place in places:
                page.draw_rect(place, color=(0.85, 0.35, 0), fill=(1, 0.85, 0.3), fill_opacity=0.35, width=0.6)
            pictures.append(page.get_pixmap(dpi=170, clip=(page.rect.x0, top, page.rect.x1, bottom)).tobytes("png"))
        return pictures
    return None


def picture_size(data):
    """Width and height as a viewer shows them. A phone can store a tall photo lying on its side."""
    with Image.open(BytesIO(data)) as image:
        return ImageOps.exif_transpose(image).size


def earlier_picture(photo, project, shape=(4, 3)):
    """The small grey copy of the most similar earlier photo in the bank's file, in the shape of the new photo."""
    rows = [(likeness(photo["fingerprint"], r["fingerprint"]), r) for r in project.get("earlier_photos") or [] if r.get("fingerprint")]
    best, row = max(rows, key=lambda x: x[0], default=(0, None))
    if best < SAME_PHOTO:
        return None
    return Image.frombytes("L", SIZE, b64decode(row["fingerprint"])).resize((480, round(480 * shape[1] / shape[0])), Image.BICUBIC), str(row.get("where") or "")


def show(key, value):
    return money(Decimal(value), "") if key in ("amount", "requested_amount", "paid_before", "approved_cost") else value


def check_files(report, project, documents, request, today, limits):
    group = "Files and photos"
    pdfs = [d for d in documents if d["file"].lower().endswith(".pdf")]
    photos = [d for d in documents if d["kind"] == "photo"]

    # 1. A PDF that says something else in an older version of itself.
    changed = [d for d in pdfs if d.get("changes")]
    for d in changed:
        pairs = [T("{field}: {old} → {new}", field=T(k), old=show(k, old), new=show(k, new)) for k, (old, new) in d["changes"].items()]
        report.find("file_changed", T("This PDF was changed after it was first saved. The older version is still inside the file. {pairs}. Compare it with the original in the state invoice system.", pairs=pairs),
                    [{"file": d["file"], "page": 1}], pairs=[(k, show(k, old), show(k, new)) for k, (old, new) in d["changes"].items()], file=d["file"])
    if not pdfs:
        report.check(group, "Changes after saving", NOT_CHECKED, T("No PDF was added."))
    else:
        report.check(group, "Changes after saving", QUESTION if changed else PASSED, T("Changed after saving: {files}.", files=[d["file"] for d in changed]) if changed else T("No older version with other values was found in {n} PDF(s). A file that was rewritten completely keeps no trace.", n=len(pdfs)))

    if not photos:
        for name in ("Repeated photos", "Photo date and place"):
            report.check(group, name, NOT_CHECKED, T("No site photo was added."))
        return

    # 2. The same photo again, also after a crop or a change of light.
    earlier = [r for r in project.get("earlier_photos") or [] if r.get("fingerprint")]
    repeated = []
    for i, d in enumerate(photos):
        mark = d["photo"]["fingerprint"]
        for other in photos[i + 1:]:
            if likeness(mark, other["photo"]["fingerprint"]) >= SAME_PHOTO:
                repeated.append(d["file"])
                report.find("photo_repeated", T("The photos {file} and {other} look like the same picture. Ask for a new photo.", file=d["file"], other=other["file"]), [{"file": d["file"], "page": 1}, {"file": other["file"], "page": 1}], file=d["file"], where=other["file"])
        for row in earlier:
            if likeness(mark, row["fingerprint"]) >= SAME_PHOTO:
                repeated.append(d["file"])
                where = str(row.get("where") or "").strip() or T("earlier request")
                report.find("photo_repeated", T("The photo {file} looks like a picture that was already used in {where}. It may be cropped or resized. Ask for a new photo.", file=d["file"], where=where), [{"file": d["file"], "page": 1}, bank_source(T("earlier photo, {where}", where=where))], file=d["file"], where=where)
                break
    if repeated:
        report.check(group, "Repeated photos", QUESTION, T("Already used: {files}.", files=repeated))
    elif len(photos) < 2 and not earlier:
        report.check(group, "Repeated photos", NOT_CHECKED, T("There is no earlier photo to compare with."))
    else:
        report.check(group, "Repeated photos", PASSED, T("Compared with {n} other photo(s).", n=len(photos) - 1 + len(earlier)))

    # 3. When and where the photo was taken, if the file still says so.
    site = [number(project.get(k)) for k in ("site_latitude", "site_longitude")]
    asked, bad, blank = request.get("day") or today, [], []
    for d in photos:
        photo, parts = d["photo"], []
        taken = datetime.fromisoformat(photo["taken"]).date() if photo.get("taken") else None
        if taken and taken > today:
            taken = None
        if taken and (asked - taken).days > limits["photo_age_days"]:
            bad.append(d["file"])
            report.find("photo_old", T("The photo {file} was taken on {date}, {n} days before the request. Ask for a new one.", file=d["file"], date=f"{taken:%d.%m.%Y}", n=(asked - taken).days), [{"file": d["file"], "page": 1}], file=d["file"], date=f"{taken:%d.%m.%Y}", n=(asked - taken).days)
        far = distance((photo["latitude"], photo["longitude"]), tuple(map(float, site))) if "latitude" in photo and None not in site else None
        if far is not None and far > limits["photo_distance_m"]:
            bad.append(d["file"])
            km = f"{far / 1000:.1f} km"
            report.find("photo_far", T("The photo {file} was taken {km} from the site. Ask where it was taken.", file=d["file"], km=km), [{"file": d["file"], "page": 1}, bank_source(T("site location"))], file=d["file"], km=km)
        if taken is None or far is None:
            blank.append(d["file"])
    if bad:
        report.check(group, "Photo date and place", QUESTION, T("Ask about: {files}.", files=list(dict.fromkeys(bad))))
    elif blank:
        report.check(group, "Photo date and place", NOT_CHECKED, T("No date or place in the photo, or no site location in the project file: {files}. Messengers remove these details.", files=blank))
    else:
        report.check(group, "Photo date and place", PASSED, T("Taken close to the site and close to the request date."))
