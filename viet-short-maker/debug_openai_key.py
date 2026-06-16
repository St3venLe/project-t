from __future__ import annotations

import getpass
import os

import requests


def main() -> None:
    print("OpenAI key diagnostic")
    print("Paste a NEW key here. It will not be saved to disk.")
    key = getpass.getpass("OPENAI_API_KEY: ").strip()
    org_id = input("OPENAI_ORG_ID optional, press Enter to skip: ").strip()
    project_id = input("OPENAI_PROJECT_ID optional, press Enter to skip: ").strip()

    if not key:
        print("No key provided.")
        return

    headers = {"Authorization": f"Bearer {key}"}
    if org_id:
        headers["OpenAI-Organization"] = org_id
    if project_id:
        headers["OpenAI-Project"] = project_id

    print("\nTesting official OpenAI endpoint: https://api.openai.com/v1/models")
    print(f"Key prefix: {key[:8]}..., length: {len(key)}, suffix: ...{key[-4:]}")
    print(f"Org header: {'yes' if org_id else 'no'}")
    print(f"Project header: {'yes' if project_id else 'no'}")

    try:
        response = requests.get("https://api.openai.com/v1/models", headers=headers, timeout=30)
    except Exception as exc:
        print(f"Network/request failed: {exc}")
        return

    print(f"HTTP status: {response.status_code}")
    print(f"x-request-id: {response.headers.get('x-request-id')}")
    if response.status_code == 200:
        data = response.json()
        print(f"OpenAI auth OK. Model count: {len(data.get('data', []))}")
        return

    print("OpenAI rejected the request:")
    print(response.text[:1000])


if __name__ == "__main__":
    main()

