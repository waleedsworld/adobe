"""Thin client around the RapidAPI Midjourney-experience endpoints."""

import time

import requests

from config import RAPIDAPI_HOST, rapidapi_headers

BASE_URL = f"https://{RAPIDAPI_HOST}"


def get_image_url(task_id):
    """Return the finished image URL for a task, or ``None`` if not ready."""
    url = f"{BASE_URL}/task/"
    querystring = {"taskId": f"{task_id}"}
    try:
        response = requests.get(
            url, headers=rapidapi_headers(), params=querystring, timeout=45
        )
        response_data = response.json()
        return response_data.get("imageUrl")  # .get() avoids KeyError
    except requests.exceptions.Timeout:
        return None
    except (KeyError, ValueError):
        return None


def get_task_id(prompt):
    """Submit a prompt for generation and return its task id."""
    url = f"{BASE_URL}/imagine"
    payload = {"prompt": f"{prompt}"}
    response = requests.post(
        url, json=payload, headers=rapidapi_headers(json_body=True), timeout=45
    )
    response_data = response.json()
    return response_data["taskId"]


def get_image(i):
    """Best-effort fetch of a single image, with backoff retries."""
    retry_count = 0
    while retry_count < 3:
        print("Loop begin")
        try:
            image_url = get_image_url(i)
            print(image_url)
            if image_url is None:
                print("Error: image_url is None. Skipping to the next task.")
                break
            print("Got image")
        except Exception as e:
            print(f"Error while fetching image for task {i}: {e}")
            if retry_count < 2:
                retry_count += 1
                wait_time = 75 if retry_count == 1 else 120
                print(f"Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
            else:
                print(f"Max retries reached for task {i}. Moving on.")
                break


def fetchtask(query):
    """Submit a query with retries; return the task id or ``[]`` on failure."""
    retry_count = 0
    while retry_count < 3:
        try:
            return get_task_id(query)
        except Exception as e:
            print(f"Error while fetching task IDs for query '{query}': {e}")
            if retry_count < 2:
                retry_count += 1
                wait_time = 75 if retry_count == 1 else 120
                print(f"Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
            else:
                print(f"Max retries reached for query '{query}'. Skipping.")
                return []
