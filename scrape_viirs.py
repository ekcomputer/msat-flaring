import os
import re
from getpass import getpass
from pathlib import Path

import requests

# --- Configuration ---
# IDMYC from manual identification
IDS = [11229, 11321, 11332, 11343, 11356, 11374, 11429, 11439, 11404, 11486, 11504, 11657, 11729]

BASE_URL = "https://eogdata.mines.edu/wwwdata/downloads/vnf_profiles/profiles_multiyear"
OUTPUT_DIR = Path(
    "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VNG/timeseries/scraped"
)

# Create output directory if it doesn't exist
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}


def login(session: requests.Session, username: str, password: str) -> None:
    """
    Authenticate against the EOG Keycloak SSO.
    Navigates to a protected page, parses the Keycloak login form action URL,
    then POSTs credentials. Raises on failure.
    """
    # Hit a protected resource to get redirected to the Keycloak login page
    probe_url = f"{BASE_URL}/site_{IDS[0]}_multiyear_vnf_series.csv"
    resp = session.get(probe_url, headers=HEADERS, allow_redirects=True)
    resp.raise_for_status()

    # Extract the Keycloak form action URL from the login page HTML
    match = re.search(r'action="([^"]+)"', resp.text)
    if not match:
        raise RuntimeError("Could not find login form action URL in response.")
    action_url = match.group(1).replace("&amp;", "&")

    # POST credentials
    login_resp = session.post(
        action_url,
        data={"username": username, "password": password},
        headers=HEADERS,
        allow_redirects=True,
    )
    login_resp.raise_for_status()

    # Verify we are no longer on the login page
    if "<title>Sign in to eog</title>" in login_resp.text:
        raise RuntimeError("Login failed: still on login page. Check credentials.")

    print("Logged in successfully.")


def download_file(
    session: requests.Session, url: str, output_path: Path, timeout: int = 60
) -> None:
    """Download a file via HTTP streaming and save to disk."""
    with session.get(url, stream=True, timeout=timeout, headers=HEADERS) as response:
        response.raise_for_status()
        # Guard: if the server still returned HTML, something went wrong
        content_type = response.headers.get("Content-Type", "")
        if "text/html" in content_type:
            raise RuntimeError(f"Got HTML instead of file content (Content-Type: {content_type})")
        with open(output_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)


def main():
    username = os.environ.get("EOG_USER") or input("EOG username: ")
    password = os.environ.get("EOG_PW") or getpass("EOG password: ")

    session = requests.Session()
    login(session, username, password)

    for site_id in IDS:
        files = {
            "csv": f"site_{site_id}_multiyear_vnf_series.csv",
            "png": f"site_{site_id}_multiyear_vnf_dashboard.png",
        }

        for ext, filename in files.items():
            url = f"{BASE_URL}/{filename}"
            output_path = OUTPUT_DIR / filename

            try:
                if output_path.exists():
                    print(f"  - {filename} already exists, skipping.")
                    continue
                download_file(session, url, output_path)
                print(f"  ✓ Downloaded {filename}")
            except RuntimeError as e:
                print(f"  ✗ {filename}: {e}")
            except requests.HTTPError as e:
                print(f"  ✗ HTTP error for {filename}: {e}")
            except requests.RequestException as e:
                print(f"  ✗ Request failed for {filename}: {e}")

    print("Download process completed.")


if __name__ == "__main__":
    main()
