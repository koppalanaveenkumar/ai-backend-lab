from fpdf import FPDF

pdf = FPDF()
pdf.set_font("Helvetica", size=12)
pdf.add_page()

with open("policy.md", encoding="utf-8") as file:
    for line in file:
        line = line.strip()
        if line == "## Laptop Warranty":
            pdf.add_page()  # ఇక్కడ page 2 మొదలు
        if line != "":
            pdf.multi_cell(0, 8, line, new_x="LMARGIN", new_y="NEXT")

pdf.output("policy.pdf")
print("policy.pdf created")
