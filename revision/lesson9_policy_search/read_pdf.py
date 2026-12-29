from pypdf import PdfReader

reader = PdfReader("policy.pdf")
print("Pages:", len(reader.pages))

for i in range(len(reader.pages)):
    text = reader.pages[i].extract_text()
    print("----- PAGE", i + 1, "-----")
    print(text)
