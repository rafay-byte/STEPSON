import pandas as pd

# Load your Excel file
file_path = 'C:\PY PROJECTS\STEPSON\EAAFINAL1.xlsx'  # Replace with the actual path to your Excel file
df = pd.read_excel(file_path)

# Assume the column with names is called 'Name' (case-insensitive check)
# Automatically find the name column if unsure of exact column name
name_col = next((col for col in df.columns if 'name' in col.lower()), None)

if name_col:
    # Convert to title case (First letter of each word capitalized)
    df[name_col] = df[name_col].astype(str).str.title()
    print(f"✅ Converted names in column: {name_col}")
else:
    print("❌ No column containing 'name' found.")

# Save the updated file
output_file = 'formatted_names3.xlsx'
df.to_excel(output_file, index=False)
print(f"📁 Saved formatted file as: {output_file}")
