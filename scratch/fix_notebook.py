import json

notebook_path = r"c:\Users\RAJ\Desktop\PROJs\CREO\creo_stable_diffusion.ipynb"

# Load notebook
with open(notebook_path, "r", encoding="utf-8") as f:
    notebook = json.load(f)

modified = False
for cell in notebook.get("cells", []):
    if cell.get("cell_type") == "code":
        source = cell.get("source", [])
        # Check if this cell is Step 4 loading the SD pipeline
        is_step_4 = False
        for line in source:
            if "STEP 4:" in line or "Loading Stable Diffusion v1.5 pipeline..." in line:
                is_step_4 = True
                break
        
        if is_step_4:
            # Let's inspect the last few non-empty lines
            non_empty_lines = [line for line in source if line.strip()]
            if non_empty_lines:
                last_line = non_empty_lines[-1]
                if "except Exception as e:" not in "".join(source):
                    # Ensure the last line ends with a newline if it doesn't already
                    if not source[-1].endswith("\n"):
                        source[-1] += "\n"
                    # Append the missing except block
                    source.append("except Exception as e:\n")
                    source.append("    print(\"Error loading pipeline:\", e)\n")
                    modified = True
                    print("Appended missing except block to Step 4 cell.")

if modified:
    with open(notebook_path, "w", encoding="utf-8") as f:
        json.dump(notebook, f, indent=1, ensure_ascii=False)
    print("Notebook successfully fixed and saved.")
else:
    print("No changes needed or except block already present.")
