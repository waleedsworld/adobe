"""Upload finished PNGs to the Adobe Stock contributor SFTP endpoint.

Credentials come from the environment (see ``config.py`` / ``.env.example``).
A small on-disk cache prevents re-uploading the same file twice.
"""

import os
import pickle

import paramiko

from config import (
    ADOBE_SFTP_HOST,
    ADOBE_SFTP_PASSWORD,
    ADOBE_SFTP_PORT,
    ADOBE_SFTP_USER,
)
from notifications import post

SOURCE_FOLDER = "results"
FILE_EXTENSION = ".png"
CACHE_FILE = "cache.pkl"


def _load_cache(path):
    if os.path.exists(path):
        with open(path, "rb") as fh:
            return pickle.load(fh)
    return set()


def _save_cache(path, cache):
    with open(path, "wb") as fh:
        pickle.dump(cache, fh)


def upload_results(source_folder=SOURCE_FOLDER, remote_folder="/"):
    """Upload every new PNG under ``source_folder`` to Adobe Stock."""
    if not (ADOBE_SFTP_USER and ADOBE_SFTP_PASSWORD):
        raise RuntimeError(
            "ADOBE_SFTP_USER / ADOBE_SFTP_PASSWORD are not set. "
            "See .env.example."
        )

    cache = _load_cache(CACHE_FILE)

    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(
        ADOBE_SFTP_HOST,
        ADOBE_SFTP_PORT,
        ADOBE_SFTP_USER,
        ADOBE_SFTP_PASSWORD,
    )
    sftp = ssh.open_sftp()

    try:
        for root, _, files in os.walk(source_folder):
            for file in files:
                if not file.endswith(FILE_EXTENSION):
                    continue
                file_path = os.path.join(root, file)
                name = os.path.basename(file_path)
                if name in cache:
                    print(f"Skipping already uploaded: {name}")
                    continue
                remote_path = os.path.join(remote_folder, name)
                sftp.put(file_path, remote_path)
                cache.add(name)
                print(f"Uploaded: {name}")
    finally:
        sftp.close()
        ssh.close()
        _save_cache(CACHE_FILE, cache)

    post("All images uploaded to Adobe Stock")


if __name__ == "__main__":
    upload_results()
