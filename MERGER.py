import os
import re
import pandas as pd

# Folder containing the Excel files
FOLDER_PATH = 'C:/Users/SCORPIO/Documents/MDPI5'
OUTPUT_FILE = os.path.join(FOLDER_PATH, 'merged_mdpi_emails5.xlsx')

# Extract number from ESAFINAL filenames
def extract_mdafe_number(filename):
    match = re.search(r'EBAFINAL(\d+)', filename, re.IGNORECASE)
    return int(match.group(1)) if match else float('inf')

# Get and sort ESAFINAL Excel files
files = [f for f in os.listdir(FOLDER_PATH) if f.lower().startswith('ebafinal') and f.lower().endswith('.xlsx')]
files.sort(key=extract_mdafe_number)

# Merge all files while preserving 'Affiliation'
all_data = []
for file in files:
    path = os.path.join(FOLDER_PATH, file)
    print(f"📄 Reading: {file}")
    try:
        df = pd.read_excel(path)
        df.columns = df.columns.str.strip()  # Clean column names

        if 'Affiliation' not in df.columns:
            df['Affiliation'] = None

        all_data.append(df)
    except Exception as e:
        print(f"❌ Failed to read {file}: {e}")

# Combine and add serial numbers
if all_data:
    merged_df = pd.concat(all_data, ignore_index=True)
    merged_df.insert(0, 'S.No', range(1, len(merged_df) + 1))
    merged_df.to_excel(OUTPUT_FILE, index=False)
    print(f"\n✅ Merged and saved as: {OUTPUT_FILE}")
    print(f"🔢 Total files merged: {len(all_data)}")
else:
    print("⚠️ No files to merge.")
