from pathlib import Path

import requests

# --- Configuration ---
# IDMYC from manual identification
IDS = [11229, 11321, 11332, 11343, 11356, 11374, 11429, 11469, 11486, 11504, 11657, 11729]

BASE_URL = "https://eogdata.mines.edu/wwwdata/downloads/vnf_profiles/profiles_multiyear"
OUTPUT_DIR = Path(
    "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VNG/timeseries/scraped"
)

# Create output directory if it doesn't exist
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def download_file(
    url: str, output_path: Path, timeout: int = 60, username: str = None, password: str = None
) -> None:
    """
    Download a file via HTTP streaming and save to disk.
    Raises for HTTP errors.
    """
    auth = (username, password) if username and password else None
    with requests.get(url, stream=True, timeout=timeout, auth=auth) as response:
        response.raise_for_status()
        with open(output_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)


def main():
    for site_id in IDS:
        # print(f"Processing site {site_id}...")

        files = {
            "csv": f"site_{site_id}_multiyear_vnf_series.csv",
            "png": f"site_{site_id}_multiyear_vnf_dashboard.png",
        }

        for ext, filename in files.items():
            url = f"{BASE_URL}/{filename}"
            output_path = OUTPUT_DIR / filename

            try:
                if output_path.exists():
                    print(f"  - {filename} already exists, skipping download.")
                    continue
                print(url)
                # download_file(
                #     url,
                #     output_path,

                # )
                # print(f"  ✓ Downloaded {filename}")
            except requests.HTTPError as e:
                print(f"  ✗ HTTP error for {filename}: {e}")
            except requests.RequestException as e:
                print(f"  ✗ Request failed for {filename}: {e}")

    print("Download process completed.")


if __name__ == "__main__":
    main()
