from bs4 import BeautifulSoup
import pandas as pd

"""Doesn't parse complete table..."""

# Load the HTML file
with open("TCEQ Search Air Emission Event Reports.html", "r", encoding="ISO-8859-1") as file:
    soup = BeautifulSoup(file, "html.parser")

# Extracting general information
incident_number = soup.find(text="Incident Tracking Number:").find_next("td").text.strip()
incident_status = soup.find(text="Incident Status:").find_next("td").text.strip()
report_date = soup.find(text="Report Date:").find_next("td").text.strip()
# owner = soup.find(text="Name of Owner or Operator:").find_next("td").text.strip()
# regulated_entity = soup.find(text="Regulated Entity Name:").find_next("td").text.strip()
event_start = soup.find(text="Date and Time Event Discovered or Scheduled Activity Start:").find_next("td").text.strip()
event_end = soup.find(text="Date and Time Event or Scheduled Activity Ended:").find_next("td").text.strip()

# Extracting gas emission data
# emission_table = soup.find("table", summary=lambda x: x and "List of Air Contaminant Compounds" in x)
emission_table = soup.find_all("table")[0]
gas_data = []

if emission_table:
    rows = emission_table.find_all("tr")[2:]  # Skip the first two header rows
    for row in rows:
        cols = row.find_all("td")
        if len(cols) >= 3:
            gas_data.append({
                "Description": cols[0].text.strip(),
                "Est. Quantity/Opacity": cols[1].text.strip(),
                "Units": cols[2].text.strip()
            })

# Creating a DataFrame
df = pd.DataFrame(gas_data)

# Extracting additional event details
cause = soup.find(text="Cause of Emission Event or Excess Opacity Event, or Reason for Scheduled Activity:").find_next("td").text.strip()
actions_taken = soup.find(text="Actions Taken, or Being Taken, to Minimize Emissions And/or Correct the Situation:").find_next("td").text.strip()

# Display extracted data
print("Incident Number:", incident_number)
print("Incident Status:", incident_status)
print("Report Date:", report_date)
# print("Owner:", owner)
# print("Regulated Entity:", regulated_entity)
print("Event Start:", event_start)
print("Event End:", event_end)
print("Cause:", cause)
print("Actions Taken:", actions_taken)

# Display emission data
import ace_tools as tools
tools.display_dataframe_to_user(name="Emission Data", dataframe=df)
