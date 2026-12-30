import logging
import os
import time

import psycopg
from fastapi import HTTPException

from main import app  # Load the same environment as the API.
from relay import advance_expired_offers


def run():
    logging.basicConfig(level=logging.INFO)
    poll_seconds = max(0.5, float(os.getenv("RELAY_WORKER_POLL_SECONDS", "2")))
    while True:
        try:
            advance_expired_offers()
        except (psycopg.Error, HTTPException):
            logging.warning("Relay expiry check failed; retrying")
        time.sleep(poll_seconds)


if __name__ == "__main__":
    run()
