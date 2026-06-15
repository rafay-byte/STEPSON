import pandas as pd
import os

# Folder where the files are stored
folder = r"C:\PY PROJECTS\STEPSON"

# Specific file paths
es_file = os.path.join(folder, "MDPI_EE_50.xlsx")      # File with emails (main)
esaf_file = os.path.join(folder, "EE_FINAL_AF.xlsx")   # File with affiliations
output_file = os.path.join(folder, "EE_MERGED_FINAL.xlsx")

try:
    # Load Excel files
    print(f"📄 Reading: {os.path.basename(es_file)}")
    es_df = pd.read_excel(es_file)

    print(f"📄 Reading: {os.path.basename(esaf_file)}")
    esaf_df = pd.read_excel(esaf_file)

    # Standardize names for merging
    es_df['Name'] = es_df['Name'].astype(str).str.strip().str.lower()
    esaf_df['Name'] = esaf_df['Name'].astype(str).str.strip().str.lower()

    # Merge based on 'Name', keeping all from es_df
    merged_df = pd.merge(es_df, esaf_df[['Name', 'Affiliation']], on='Name', how='left')

    # Move 'Affiliation' next to 'Name'
    if 'Affiliation' in merged_df.columns:
        cols = merged_df.columns.tolist()
        cols.remove('Affiliation')
        cols.insert(1, 'Affiliation')
        merged_df = merged_df[cols]

    # Save the result
    merged_df.to_excel(output_file, index=False)
    print(f"\n✅ Merged and saved: {output_file}")

except Exception as e:
    print(f"❌ Failed to merge files: {e}")
