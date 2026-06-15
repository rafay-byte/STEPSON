import pandas as pd
import os

# Folder where all files are stored
folder = r"C:\PY PROJECTS\STEPSON\EA"

# Number of file pairs (change this as needed)
file_count = 1  # for ES1 to ES5

for i in range(1, file_count + 1):
    es_file = os.path.join(folder, f"EA{i}.xlsx")
    esaf_file = os.path.join(folder, f"EAAF{i}.xlsx")
    output_file = os.path.join(folder, f"EAAFINAL{i}.xlsx")

    try:
        # Load Excel files
        es_df = pd.read_excel(es_file)
        esaf_df = pd.read_excel(esaf_file)

        # Standardize names for matching
        es_df['Name'] = es_df['Name'].str.strip().str.lower()
        esaf_df['Name'] = esaf_df['Name'].str.strip().str.lower()

        # Merge on 'Name'
        merged_df = pd.merge(es_df, esaf_df[['Name', 'Affiliation']], on='Name', how='left')

        # Move Affiliation column next to Name
        cols = merged_df.columns.tolist()
        cols.remove('Affiliation')
        cols.insert(1, 'Affiliation')
        merged_df = merged_df[cols]

        # Save the result
        merged_df.to_excel(output_file, index=False)
        print(f"✅ Merged and saved: {output_file}")

    except Exception as e:
        print(f"❌ Failed to process ES{i}: {e}")
