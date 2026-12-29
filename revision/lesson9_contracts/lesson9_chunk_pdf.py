import sys
from pypdf import PdfReader
from langchain_text_splitters import RecursiveCharacterTextSplitter

splitter = RecursiveCharacterTextSplitter(
    chunk_size=1000,  # bag size
    chunk_overlap=150,  # ముందు chunk చివరి భాగం repeat
)

filename = sys.argv[1]
reader = PdfReader(filename)

chunks = []
for i in range(len(reader.pages)):
    text = reader.pages[i].extract_text()
    for piece in splitter.split_text(text):
        chunks.append((i + 1, piece))  # (page number, text)

print("Pages:", len(reader.pages))
print("Chunks:", len(chunks))
print()


for page, piece in chunks[:3]:
    print("----- page", page, "|", len(piece), "characters -----")
    print(piece)
    print()
