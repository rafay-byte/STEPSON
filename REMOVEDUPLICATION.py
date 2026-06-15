import pandas as pd

# Load Excel file
df = pd.read_excel('C:\PY PROJECTS\STEPSON\EEAF_MultiPage_Output.xlsx')

# Clean column names (remove leading/trailing spaces)
df.columns = df.columns.str.strip()

# Normalize the Name column (case-insensitive and space-trimmed)
df['Name'] = df['Name'].astype(str).str.strip().str.lower()

# Drop duplicates based only on Name column
df_unique = df.drop_duplicates(subset='Name', keep='first')

# Reindex S.No column
df_unique = df_unique.reset_index(drop=True)
df_unique['S.No'] = range(1, len(df_unique) + 1)

# Save cleaned file
df_unique.to_excel('merged_mdpi_emails_cleaned.xlsx', index=False)

print("✅ Duplicate names removed and saved to 'merged_mdpi_emails_cleaned.xlsx'")
