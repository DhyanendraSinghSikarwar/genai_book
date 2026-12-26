"""BPE written by hand, then real tokenizers."""
import io
from collections import Counter

CORPUS = ("low low low low low lower lower newest newest newest newest newest newest "
          "widest widest widest")
END = "</w>"                                           # marks the end of a word


def merge(symbols, pair):
    out, i = [], 0
    while i < len(symbols):
        if i + 1 < len(symbols) and (symbols[i], symbols[i + 1]) == pair:
            out.append(symbols[i] + symbols[i + 1])
            i += 2
        else:
            out.append(symbols[i])
            i += 1
    return out


def train_bpe(text, merges):
    words = {w: list(w) + [END] for w in text.split()}
    freq = Counter(text.split())
    rules = []
    for _ in range(merges):
        pairs = Counter()
        for w, symbols in words.items():
            for pair in zip(symbols, symbols[1:]):
                pairs[pair] += freq[w]
        if not pairs:
            break
        best = max(pairs, key=pairs.get)               # ties: first pair seen wins
        rules.append((best, pairs[best]))
        words = {w: merge(s, best) for w, s in words.items()}
    return rules


def encode(word, rules):
    symbols = list(word) + [END]
    for pair, _ in rules:                              # apply merges in the order learned
        symbols = merge(symbols, pair)
    return symbols


if __name__ == "__main__":
    rules = train_bpe(CORPUS, 8)
    for i, (pair, count) in enumerate(rules, 1):
        print(f"merge {i}: {pair[0]!r} + {pair[1]!r} (seen {count} times)")
    for w in ("lowest", "newer", "zebra"):
        print(w, "->", encode(w, rules))

    from transformers import AutoTokenizer
    from models import EMBED, OTHER, SMALL
    samples = {
        "english": "The employee can claim travel expenses within thirty days.",
        "hindi": "कर्मचारी तीस दिनों के भीतर यात्रा खर्च का दावा कर सकता है।",
        "code": "for i in range(10):\n    total += prices[i] * 1.18",
        "number": "Invoice 4839201745 total 1234567.89",
    }
    names = {"Qwen2.5": SMALL, "SmolLM2": OTHER, "bge (WordPiece)": EMBED}
    toks = {k: AutoTokenizer.from_pretrained(v) for k, v in names.items()}
    print(f"\n{'text':8} {'chars':>5} " + " ".join(f"{k:>16}" for k in toks))
    for label, text in samples.items():
        counts = [len(t.encode(text, add_special_tokens=False)) for t in toks.values()]
        print(f"{label:8} {len(text):5d} " + " ".join(f"{c:16d}" for c in counts))
    q = toks["Qwen2.5"]
    print("\nQwen pieces:", q.tokenize("Unbelievably, the chatbot tokenized it."))
    for k, t in toks.items():
        ids = t.encode(samples["hindi"], add_special_tokens=False)
        print(f"{k}: Hindi round trip exact = {t.decode(ids) == samples['hindi']}")

    # The same idea with two widely used training libraries.
    from tokenizers import Tokenizer, decoders, models, pre_tokenizers, trainers
    hf = Tokenizer(models.BPE(unk_token="[UNK]", end_of_word_suffix=END))
    hf.pre_tokenizer = pre_tokenizers.Whitespace()
    hf.train_from_iterator([CORPUS], trainers.BpeTrainer(vocab_size=19, special_tokens=["[UNK]"],
                                                         end_of_word_suffix=END, show_progress=False))
    print("\nHugging Face tokenizers, lowest ->", hf.encode("lowest").tokens)
    try:
        import sentencepiece as spm
    except ImportError:
        print("sentencepiece not installed: skipped")
    else:
        buf = io.BytesIO()
        spm.SentencePieceTrainer.train(sentence_iterator=iter([CORPUS] * 20), model_writer=buf,
                                       vocab_size=25, model_type="bpe", hard_vocab_limit=False,
                                       minloglevel=2)
        sp = spm.SentencePieceProcessor(model_proto=buf.getvalue())
        print("SentencePiece, lowest ->", sp.encode("lowest", out_type=str))
