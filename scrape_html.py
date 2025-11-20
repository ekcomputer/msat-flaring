import os

import geopandas as gpd
import pandas as pd
import requests
from shapely.geometry import Point
from tqdm import tqdm

from parse_nm_ocd_function import parse_incident_html


def download_html(incident_id, out_dir, url_base):
    """
    Downloads an HTML file for a given Incident ID if it does not already exist.

    Parameters:
    incident_id (str): The incident ID to download.
    out_dir (str): Directory to save the downloaded HTML file.
    url_base (str): Base URL to construct the full download path.
    """
    # Construct URL and output file path
    url = f"{url_base}{incident_id}"
    output_file = os.path.join(out_dir, f"{incident_id}.html")

    # Check if file already exists
    if os.path.exists(output_file):
        print(f"File already exists: {output_file}, skipping...")
        return

    try:
        response = requests.get(url, timeout=10)  # Fetch HTML
        response.raise_for_status()  # Raise error for bad responses

        # Save HTML to file
        with open(output_file, "w", encoding="utf-8") as file:
            file.write(response.text)

        print(f"Downloaded: {incident_id}")

    except requests.RequestException as e:
        print(f"Failed to download Incident {incident_id}: {e}")


def download_incidents(df, out_dir, url_base):
    """
    Iterates over a DataFrame containing Incident IDs and downloads HTML files.

    Parameters:
    df (pd.DataFrame): DataFrame containing an 'Incident Id' column.
    out_dir (str): Directory to save the downloaded HTML files.
    url_base (str): Base URL for constructing download links.
    """

    # Ensure output directory exists
    os.makedirs(out_dir, exist_ok=True)

    # Iterate over each Incident Id and download the HTML page
    for incident_id in tqdm(df["Incident Id"].dropna().astype(str), desc="Downloading Incidents"):
        download_html(incident_id, out_dir, url_base)


def parse_incidents_to_geospatial(out_dir, gdb_path, gdb_layer):
    """
    Parses all HTML files in out_dir, extracts data, converts to GeoDataFrame, and exports as .gdb.

    Parameters:
    out_dir (str): Directory containing downloaded incident HTML files.
    gdb_path (str): Path to the output file geodatabase (.gdb).
    gdb_layer (str): Name of the output layer in the .gdb.
    """

    # List all HTML files in the output directory
    html_files = [f for f in os.listdir(out_dir) if f.endswith(".html")]

    # Initialize an empty list to store parsed data
    all_data = []

    # Parse each HTML file and append the result to the list
    for html_file in html_files:
        html_path = os.path.join(out_dir, html_file)
        try:
            df = parse_incident_html(html_path)  # Using the existing parsing function
            all_data.append(df)
        except Exception as e:
            print(f"Error parsing {html_file}: {e}")

    # Combine all extracted data into a single DataFrame
    if not all_data:
        print("No valid data extracted. Exiting function.")
        return

    full_df = pd.concat(all_data, ignore_index=True)

    # Convert to GeoDataFrame using lat/lon
    full_df["Latitude"] = pd.to_numeric(full_df["Latitude"], errors="coerce")
    full_df["Longitude"] = pd.to_numeric(full_df["Longitude"], errors="coerce")

    # Drop rows where lat/lon are missing
    full_df = full_df.dropna(subset=["Latitude", "Longitude"])

    # Convert to GeoDataFrame
    gdf = gpd.GeoDataFrame(
        full_df,
        geometry=gpd.points_from_xy(full_df["Longitude"], full_df["Latitude"]),
        crs="EPSG:4326",
    )

    # Export to File Geodatabase
    gdf.to_file(gdb_path, layer=gdb_layer)

    print(f"Exported to {gdb_path}, layer: {gdb_layer}")


if __name__ == "__main__":

    # Example Usage for scraping:
    df = pd.read_excel("/Volumes/metis/Salata-industry-emissions/new-mexico-ocd/Incidents.xlsx")
    out_dir = "/Volumes/metis/Salata-industry-emissions/new-mexico-ocd/html_scraping"
    url_base = (
        "https://wwwapps.emnrd.nm.gov/OCD/OCDPermitting/Data/Incidents/IncidentDetails.aspx?id="
    )

    # Run the function
    # download_incidents(df, out_dir, url_base)

    # Example Usage for gdb:
    spatial_path = "/Volumes/metis/Salata-industry-emissions/new-mexico-ocd/html_scraping/shp/nm_incidents.gpkg"
    layer_name = "EmissionsIncidentData"  # Layer name in the .gdb

    # Run the function
    parse_incidents_to_geospatial(out_dir, spatial_path, layer_name)
