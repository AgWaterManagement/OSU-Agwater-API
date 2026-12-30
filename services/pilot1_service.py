import os
import globals

import httpx
import json
import psycopg2

PILOT1_API_URL = "http://localhost:8000"


def get_pilot1_health():
    """
    Check the health of the Pilot 1 API by sending a GET request to the /pilot1/health endpoint.

    Returns:
        JSON response indicating the health status of the API.
    """
    response = httpx.get(f"{PILOT1_API_URL}/api/health")
    return response.json()

def get_pilot1_ready():
    """
    Check the readiness of the Pilot 1 API by sending a GET request to the /pilot1/ready endpoint.

    Returns:
        JSON response indicating the readiness status of the API.
    """
    response = httpx.get(f"{PILOT1_API_URL}/api/ready")
    return response.json()

def get_pilot1_query(query: str):
    """
    Send a query to the Pilot 1 API and retrieve the response.

    Args:
        query (str): The query string to send to the Pilot 1 API.
    """
    payload = {"query": query}
    response = httpx.post(f"{PILOT1_API_URL}/api/query", json=payload)
    return response.json()


def get_pilot1_followup(followup_query: str, pending_spec: list[tuple[str, str]], original_query: str):
    """
    Send a follow-up query to the Pilot 1 API and retrieve the response.

    Args:
        followup_query (str): The follow-up query string to send to the Pilot 1 API.
        pending_spec (list[tuple[str, str]]): The pending specifications for the follow-up query.
        original_query (str): The original query string that prompted the follow-up.
    """
    payload = {"query": followup_query}
    response = httpx.post(f"{PILOT1_API_URL}/api/followup", json=payload)
    return response.json()

def get_pilot1_query_confirmation(query: str):
    """
    Send a query to the Pilot 1 API and retrieve the confirmation response.

    Args:
        query (str): The query string to send to the Pilot 1 API.
    """
    payload = {"query": query}
    response = httpx.post(f"{PILOT1_API_URL}/api/confirmation/confirm", json=payload)
    return response.json()