import sys
from pypdf import PdfReader

CHUNK_SIZE = 1000
SEPARATORS = ["\n\n", "\n", " "]  # paragraph, line, word


def recursive_split(text, level):
    if len(text) <= CHUNK_SIZE:  # bag లో పడుతుంది
        return [text]
    if level == len(SEPARATORS):  # cut చేయడానికి ఇంకేం మిగల్లేదు
        return [text]

    separator = SEPARATORS[level]
    chunks = []
    current = ""

    for part in text.split(separator):
        if len(part) > CHUNK_SIZE:  # ఈ ముక్కే చాలా పెద్దది
            if current != "":
                chunks.append(current)
                current = ""
            chunks = chunks + recursive_split(part, level + 1)  # ⭐ ఇంకా చిన్న గుర్తుతో
        elif current == "":
            current = part
        elif len(current) + len(separator) + len(part) <= CHUNK_SIZE:
            current = current + separator + part
        else:
            chunks.append(current)
            current = part

    if current != "":
        chunks.append(current)
    return chunks


if __name__ == "__main__":
    reader = PdfReader(sys.argv[1])
    total = 0
    for i in range(len(reader.pages)):
        text = reader.pages[i].extract_text()
        for piece in recursive_split(text, 0):
            total = total + 1
            print("page", i + 1, "|", len(piece), "characters | starts:", piece[:50])
    print("Chunks:", total)
