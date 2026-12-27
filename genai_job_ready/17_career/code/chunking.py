"""Two chunkers. Sizes are counted in words; in production count model tokens."""
import re


def fixed_chunks(text: str, size: int, overlap: int = 0) -> list[str]:
    if size <= 0 or not 0 <= overlap < size:
        raise ValueError("need size > 0 and 0 <= overlap < size")
    words = text.split()
    out = []
    for start in range(0, len(words), size - overlap):
        out.append(" ".join(words[start:start + size]))
        if start + size >= len(words):  # stop: the tail is already covered
            break
    return out


def structured_chunks(text: str, max_words: int) -> list[str]:
    """Pack whole paragraphs; split a long one by sentence, a long sentence by words."""
    if max_words <= 0:
        raise ValueError("max_words must be positive")
    pieces = []
    for para in re.split(r"\n\s*\n", text):
        if len(para.split()) <= max_words:
            pieces.append(para)
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", para):
            if len(sentence.split()) <= max_words:
                pieces.append(sentence)
            else:
                pieces.extend(fixed_chunks(sentence, max_words))
    chunks, current = [], []
    for piece in pieces:
        words = piece.split()
        if current and len(current) + len(words) > max_words:
            chunks.append(" ".join(current))
            current = []
        current.extend(words)
    if current:
        chunks.append(" ".join(current))
    return chunks
