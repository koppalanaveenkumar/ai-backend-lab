import shutil
from pathlib import Path
from pypdf import PdfReader

# download చేసిన folder లో అన్ని PDFs వెతుకు
all_pdfs = []
for path in Path("CUAD_v1").rglob("*"):
    if path.suffix.lower() == ".pdf":
        all_pdfs.append(path)
print("PDFs found:", len(all_pdfs))

# చిన్న files ముందు, వాటిలో మొదటి 10
all_pdfs.sort(key=lambda path: path.stat().st_size)
Path("docs").mkdir(exist_ok=True)

number = 1
for path in all_pdfs[:10]:
    new_path = "docs/contract_" + str(number) + ".pdf"
    shutil.copy(path, new_path)

    reader = PdfReader(new_path)
    characters = 0
    for page in reader.pages:
        characters = characters + len(page.extract_text())

    print(new_path, "| pages:", len(reader.pages), "| characters:", characters)
    print("   original:", path.name)
    number = number + 1
