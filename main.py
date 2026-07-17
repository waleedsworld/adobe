"""End-to-end pipeline orchestrator.

Flow, top to bottom:

  1. Turn each category into a rich prompt (``ai``).
  2. Submit every prompt to the Midjourney API and collect task ids.
  3. Poll each task for its finished grid image URL.
  4. Chop every 2x2 grid into four standalone images (``grid``).
  5. Upscale everything with RealESRGAN (``upscale``).
  6. (Optionally) push the results to Adobe Stock (``upload``).

Run with:  ``python main.py``
"""

import time

from ai import ai
from api import get_image_url, get_task_id
from grid import chop_and_save_images
from notifications import post
from upscale import process_folder

# Topics to generate imagery for. Edit freely.
CATEGORIES = [
    "business",
    "finance",
    "AI Ml",
    "smart home",
    "future homes",
    "IOT",
    "architecture",
    "esthetics",
    "futuristic architecture",
    "AI effect on industries",
    "Neural networks",
    "IT future",
    "AI taking over",
    "AI chatbot",
    "food edible items",
    "health and hygiene",
    "fresh organic",
    "agriculture",
    "dream living",
    "luxury living",
    "travel vacation",
    "No Human",
    "water splash",
    "splashes color splash isolated on a white background",
    "microscopic bloop cells biology",
    "modern interior designs",
    "cars",
    "computers chips etc",
    "seasonal shots",
    "diseases",
    "world famous destinations",
    "weddings",
    "lungs",
    "time",
]

# Seconds to wait between submitting a prompt and the next one, to respect
# rate limits on the generation API.
SUBMIT_DELAY = 45


def build_prompts(categories):
    """Turn every category into a generation-ready prompt."""
    prompts = [ai(category) for category in categories]
    if prompts:
        print("\nSample prompt:", prompts[0])
        post(f"created all prompts, sample prompt: {prompts[0]}")
    return prompts


def submit_prompts(prompts):
    """Submit prompts and return their task ids."""
    task_ids = []
    for query in prompts:
        print("Submitting:", query)
        task_ids.append(get_task_id(query))
        time.sleep(SUBMIT_DELAY)
    return task_ids


def collect_images(task_ids):
    """Resolve task ids into finished image URLs."""
    images = []
    for task_id in task_ids:
        image_url = get_image_url(task_id)
        print("Image URL:", image_url)
        if image_url:
            images.append(image_url)
    return images


def run():
    prompts = build_prompts(CATEGORIES)
    task_ids = submit_prompts(prompts)
    images = collect_images(task_ids)

    for image_url in images:
        chop_and_save_images(image_url)

    if images:
        post(f"first image url {images[0]}")
    if task_ids:
        post(f"first task id {task_ids[0]}")

    print("starting image upscale")
    process_folder("output")
    print("Pipeline finished. Run upload.py to push results to Adobe Stock.")


if __name__ == "__main__":
    run()
