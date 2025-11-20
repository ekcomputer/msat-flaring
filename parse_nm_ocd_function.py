import re

import pandas as pd
from bs4 import BeautifulSoup

"""V2 as function. TODO: convert material released and percentages to floats, datetimes in standard format, add more metadata from html and incident number"""

def parse_incident_html(file_path):
    """Extracts relevant fields from an incident HTML file and returns a DataFrame with materials concatenated properly.

    1 mcf ch4 is 20.3 kg
    """

    # Load the HTML file
    with open(file_path, "r", encoding="utf-8") as file:
        soup = BeautifulSoup(file, "html.parser")

    # Helper function to extract table data
    def extract_table_data(table_summary):
        table = soup.find("table", summary=lambda x: x and table_summary in x)
        data = []
        if table:
            rows = table.find_all("tr")[1:]  # Skip header row
            for row in rows:
                cols = row.find_all("td")
                if cols:
                    data.append([col.text.strip() for col in cols])
        return data

    # Extracting text after a given label
    def extract_text(label):
        element = soup.find("label", text=label)
        return element.find_next("span").text.strip() if element else None

    # Extracting start and end dates and times
    start_date = extract_text("Date of Discovery:")
    start_time = extract_text("Time of Discovery:")
    end_date = extract_text("Date of Termination:")
    end_time = extract_text("Time of Termination:")

    # Extracting latitude and longitude
    lat_long_text = extract_text("Lat/Long:")
    lat_long = re.findall(r"[-+]?\d*\.\d+|\d+", lat_long_text)  # Extract numbers (ignore NAD83)
    lat_long = (
        list(map(float, lat_long)) if lat_long else [None, None]
    )  # Convert to float, default to None

    # Extracting "Incident Materials" table
    materials_data = extract_table_data("Materials Reported for this Incident")
    materials_df = pd.DataFrame(
        materials_data,
        columns=["Cause", "Source", "Material", "Unk.", "Released", "Recovered", "Lost", "Units"],
    )
    materials_df = materials_df.loc[materials_df["Material"] == "Natural Gas Vented", :]

    # Extracting "Compositional Analysis of Vented and/or Flared Natural Gas" table
    composition_data = extract_table_data(
        "Compositional Analysis of Vented and/or Flared Natural Gas"
    )
    composition_df = pd.DataFrame(
        composition_data,
        columns=[
            "Type",
            "Date",
            "Methane (CH4) %",
            "Nitrogen (N2) %",
            "Hydrogen Sulfide (H2S) PPM",
            "Carbon Dioxide (CO2) %",
            "Oxygen (O2) %",
        ],
    )

    # Base row dictionary for general fields
    base_row = {
        "Start Date": start_date,
        "Start Time": start_time,
        "End Date": end_date,
        "End Time": end_time,
        "Latitude": lat_long[0],
        "Longitude": lat_long[1],
    }

    # Handling multiple rows in materials_df
    if not materials_df.empty:
        materials_expanded = materials_df.add_prefix("Material_")
    else:
        materials_expanded = pd.DataFrame(
            columns=[
                f"Material_{col}"
                for col in [
                    "Cause",
                    "Source",
                    "Material",
                    "Unk.",
                    "Released",
                    "Recovered",
                    "Lost",
                    "Units",
                ]
            ]
        )

    # Handling multiple rows in composition_df
    if not composition_df.empty:
        composition_expanded = composition_df.add_prefix("Composition_")
    else:
        composition_expanded = pd.DataFrame(
            columns=[
                f"Composition_{col}"
                for col in [
                    "Type",
                    "Date",
                    "Methane (CH4) %",
                    "Nitrogen (N2) %",
                    "Hydrogen Sulfide (H2S) PPM",
                    "Carbon Dioxide (CO2) %",
                    "Oxygen (O2) %",
                ]
            ]
        )

    # Concatenating general fields with material and composition data
    final_df = pd.concat(
        [pd.DataFrame([base_row]), materials_expanded, composition_expanded], axis=1
    )

    return final_df

if __name__ == "__main__":
    # Example Usage for single file:
    df = parse_incident_html("OCD Permitting - Incidents.html")
    pass

    # Example Usage for single file:
