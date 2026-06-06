"""Split a 2x2 Midjourney grid into four separate images.

Downloads the grid from a URL, chops it into quadrants, saves them into the
next numbered ``output/`` subfolder, and keeps a dated backup copy.
"""

import os
from datetime import datetime
from io import BytesIO

import requests
from PIL import Image


def chop_and_save_images(image_url):
    if not image_url:
        print("[grid] No image URL provided; skipping.")
        return

    # Download and validate *before* creating any output folders, so a failed
    # fetch never litters an empty numbered directory behind it.
    try:
        response = requests.get(image_url, timeout=60)
    except requests.RequestException as err:
        print(f"[grid] Could not download {image_url}: {err}")
        return

    if response.status_code != 200:
        print(
            f"[grid] Failed to download the image "
            f"(HTTP {response.status_code}). Please check the URL."
        )
        return

    try:
        img = Image.open(BytesIO(response.content))
        img.load()
    except Exception as err:
        print(f"[grid] Downloaded data is not a valid image ({err}); skipping.")
        return

    output_dir = create_next_directory("output")
    bk_dir = create_bk_directory()

    width, height = img.size
    half_w, half_h = width // 2, height // 2

    boxes = [
        (0, 0, half_w, half_h),
        (half_w, 0, width, half_h),
        (0, half_h, half_w, height),
        (half_w, half_h, width, height),
    ]

    output_subdir = os.path.join(output_dir, "processed_images")
    os.makedirs(output_subdir, exist_ok=True)

    bk_date_subdir = os.path.join(bk_dir, datetime.now().strftime("%Y-%m-%d"))
    os.makedirs(bk_date_subdir, exist_ok=True)

    for i, box in enumerate(boxes, start=1):
        crop = img.crop(box)
        crop.save(os.path.join(output_subdir, f"chopped_image_{i}.png"))
        # Fixed: back up each distinct quadrant (the original saved the last
        # crop four times).
        crop.save(os.path.join(bk_date_subdir, f"backup_image_{i}.png"))

    print("Done chopping and saving files in directory:", output_subdir)


def create_next_directory(base_dir):
    i = 1
    while True:
        new_dir_path = os.path.join(base_dir, str(i))
        if not os.path.exists(new_dir_path):
            os.makedirs(new_dir_path)
            return new_dir_path
        i += 1


def create_bk_directory():
    return "bk"  # backup root, kept alongside output/
