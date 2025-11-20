import re

import pandas as pd
from bs4 import BeautifulSoup

"""Works! Now, TODO: just convert to function, scrape html files and run over 4k files"""
# Load the HTML file
with open("OCD Permitting - Incidents.html", "r", encoding="utf-8") as file:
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


# Extracting start and end dates
def extract_text(label):
    element = soup.find("label", text=label)
    return element.find_next("span").text.strip() if element else None


start_date = extract_text("Date of Discovery:")
start_time = extract_text("Time of Discovery:")
end_date = extract_text("Date of Termination:")
end_time = extract_text("Time of Termination:")


# Extracting latitude and longitude
lat_long_text = extract_text("Lat/Long:").replace("NAD83", "")
lat_long = re.findall(r"[-+]?\d*\.\d+|\d+", lat_long_text)  # Extract numbers (ignore NAD83)
lat_long = list(map(float, lat_long)) if lat_long else None  # Convert to float


# Extracting the "Incident Materials" table
materials_data = extract_table_data("Materials Reported for this Incident")
materials_df = pd.DataFrame(
    materials_data,
    columns=["Cause", "Source", "Material", "Unk.", "Released", "Recovered", "Lost", "Units"],
)

# Extracting "Compositional Analysis of Vented and/or Flared Natural Gas" table
composition_data = extract_table_data("Compositional Analysis of Vented and/or Flared Natural Gas")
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
materials_df = materials_df.loc[materials_df["Material"] == "Natural Gas Vented", :]

# Print extracted data
print("Start Date:", start_date, start_time)
print("End Date:", end_date, end_time)
print(f"{lat_long=}")

# Display data
print(f"{materials_df=}")
print(f"{composition_df=}")

pass
