import os

import pandas as pd
import requests
from tqdm import tqdm


def download_incident_html(df, url_base, out_dir):
    """
    Downloads incident HTML pages given a DataFrame with an 'Incident Id' column.

    Parameters:
    df (pd.DataFrame): DataFrame containing an 'Incident Id' column.
    out_dir (str): Directory to save the downloaded HTML files.
    """

    # Ensure output directory exists
    os.makedirs(out_dir, exist_ok=True)

    # Iterate over each Incident Id and download the HTML page
    for incident_id in tqdm(df["Incident Id"], desc="Downloading Incidents"):
        if pd.isna(incident_id):
            continue  # Skip if incident_id is missing

        url = f"{url_base}{incident_id}"
        output_file = os.path.join(out_dir, f"{incident_id}.html")

        try:
            response = requests.get(url, timeout=10)  # Fetch HTML
            response.raise_for_status()  # Raise error for bad responses

            # Save HTML to file
            with open(output_file, "w", encoding="utf-8") as file:
                file.write(response.text)

        except requests.RequestException as e:
            print(f"Failed to download Incident {incident_id}: {e}")


# Example usage
df = pd.read_excel(
    "/Volumes/metis/Salata-industry-emissions/new-mexico-ocd/Incidents.xlsx")  # Assuming input DataFrame is stored as CSV
out_dir = "/Volumes/metis/Salata-industry-emissions/new-mexico-ocd/html_scraping"

# Run the function
download_incident_html(df, "https://wwwapps.emnrd.nm.gov/OCD/OCDPermitting/Data/Incidents/IncidentDetails.aspx?id=", out_dir)
