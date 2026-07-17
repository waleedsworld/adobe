"""RealESRGAN upscaling helpers.

The model (and its weights) are loaded lazily the first time they are needed,
so importing this module is cheap and never crashes just because the weights
have not been downloaded yet.
"""

import io
import os
import tarfile
from io import BytesIO

import numpy as np
import torch
from PIL import Image

from config import MODEL_SCALE

UPLOAD_FOLDER = "inputs"
RESULT_FOLDER = "results"
IMAGE_FORMATS = (".png", ".jpg", ".jpeg", ".tiff", ".bmp", ".gif")
ASPECT_RATIO = (16, 9)

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(RESULT_FOLDER, exist_ok=True)

_model = None


def get_model():
    """Load the RealESRGAN model once and reuse it afterwards."""
    global _model
    if _model is None:
        from RealESRGAN import RealESRGAN

        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        print("device initialized before run:", device)
        _model = RealESRGAN(device, scale=int(MODEL_SCALE))
        _model.load_weights(f"weights/RealESRGAN_x{MODEL_SCALE}.pth")
    return _model


def image_to_tar_format(img, image_name):
    buff = BytesIO()
    if ".png" in image_name.lower():
        img = img.convert("RGBA")
        img.save(buff, format="PNG")
    else:
        img.save(buff, format="JPEG")
    buff.seek(0)
    fp = io.BufferedReader(buff)
    img_tar_info = tarfile.TarInfo(name=image_name)
    img_tar_info.size = len(buff.getvalue())
    return img_tar_info, fp


def process_tar(path_to_tar):
    model = get_model()
    processing_tar = tarfile.open(path_to_tar, mode="r")
    result_tar_path = os.path.join("results/", os.path.basename(path_to_tar))
    save_tar = tarfile.open(result_tar_path, "w")

    for c, member in enumerate(processing_tar):
        print(f"{c}, processing {member.name}")
        if not member.name.endswith(IMAGE_FORMATS):
            continue
        try:
            img_bytes = BytesIO(processing_tar.extractfile(member.name).read())
            img_lr = Image.open(img_bytes, mode="r").convert("RGB")
        except Exception:
            print(f"Unable to open file {member.name}, skipping")
            continue
        img_sr = model.predict(np.array(img_lr))
        img_tar_info, fp = image_to_tar_format(img_sr, member.name)
        save_tar.addfile(img_tar_info, fp)

    processing_tar.close()
    save_tar.close()
    print(f"Finished! Archive saved to {result_tar_path}")


def process_input(filename, image_counter):
    if not os.path.exists(RESULT_FOLDER):
        os.makedirs(RESULT_FOLDER)

    # Ensure a unique output filename.
    while os.path.exists(os.path.join(RESULT_FOLDER, f"{image_counter}.png")):
        image_counter += 1
    result_image_path = os.path.join(RESULT_FOLDER, f"{image_counter}.png")

    try:
        image = Image.open(filename).convert("RGB")
        # Crop-resize to the target aspect ratio before upscaling.
        width, height = image.size
        new_width = int((height / ASPECT_RATIO[1]) * ASPECT_RATIO[0])
        image = image.resize((new_width, height))

        sr_image = get_model().predict(np.array(image))
        sr_image.save(result_image_path)
        print(f"Finished! Image saved to {result_image_path}")
    except Exception as e:
        print(f"Error: {e}")


def process_folder(input_folder):
    print("start processing")
    image_counter = 1
    for root, _dirs, files in os.walk(input_folder):
        for file in files:
            if file.lower().endswith(".png"):
                filename = os.path.join(root, file)
                process_input(filename, image_counter)
                image_counter += 1


if __name__ == "__main__":
    process_folder("output")
