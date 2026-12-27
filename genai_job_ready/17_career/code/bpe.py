"""Teaching byte-pair encoding (characters, not bytes, to keep it readable)."""
from collections import Counter


def merge(symbols: tuple, pair: tuple) -> tuple:
    out, i = [], 0
    while i < len(symbols):
        if symbols[i:i + 2] == pair:
            out.append(symbols[i] + symbols[i + 1])
            i += 2
        else:
            out.append(symbols[i])
            i += 1
    return tuple(out)


def train_bpe(text: str, merges: int) -> list[tuple]:
    words = Counter(tuple(w) for w in text.split())
    rules = []
    for _ in range(merges):
        pairs = Counter()
        for symbols, count in words.items():
            for pair in zip(symbols, symbols[1:]):
                pairs[pair] += count
        if not pairs:
            break
        best = max(pairs, key=lambda p: (pairs[p], p))  # fixed tie break
        rules.append(best)
        merged = Counter()
        for symbols, count in words.items():
            merged[merge(symbols, best)] += count
        words = merged
    return rules


def encode(word: str, rules: list[tuple]) -> list[str]:
    symbols = tuple(word)
    for pair in rules:  # apply in the order learned
        symbols = merge(symbols, pair)
    return list(symbols)
