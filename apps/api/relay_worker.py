import logging
import time

import psycopg

from main import app  # Load the same environment as the API.
from relay import advance_expired_offers
from fastapi import HTTPException


def run():
    logging.basicConfig(level=logging.INFO)
    while True:
        try:
            advance_expired_offers()
        except (psycopg.Error, HTTPException):
            logging.warning("Relay expiry check failed; retrying")
        time.sleep(2)


if __name__ == "__main__":
    run()
