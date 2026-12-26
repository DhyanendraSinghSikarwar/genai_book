"""Token embeddings are fixed; hidden states depend on context. Sentence embeddings compare meaning."""
import torch

from models import EMBED, SMALL, load

tok, model = load(SMALL)
table = model.get_input_embeddings().weight
print("embedding table shape (vocabulary, width):", tuple(table.shape))


def word_vector(sentence, word=" bank"):
    ids = tok(sentence, return_tensors="pt")["input_ids"]
    target = tok.encode(word)[0]
    pos = ids[0].tolist().index(target)
    with torch.no_grad():
        hidden = model(ids, output_hidden_states=True).hidden_states
    return table[target].detach(), hidden[len(hidden) // 2][0, pos]


cos = torch.nn.functional.cosine_similarity
sentences = ["He sat on the grassy river bank", "She opened an account at the bank",
             "He fished from the muddy bank", "The loan was approved by the bank"]
pairs = [word_vector(s) for s in sentences]
print("table vector identical in all sentences:", all(torch.equal(pairs[0][0], p[0]) for p in pairs))
print("middle-layer similarity of 'bank' (0 river, 1 account, 2 river, 3 loan):")
for i, j in [(0, 2), (1, 3), (0, 1), (2, 3)]:
    print(f"  {i} vs {j}: {cos(pairs[i][1], pairs[j][1], dim=0).item():.3f}")

from sentence_transformers import SentenceTransformer

emb = SentenceTransformer(EMBED)
query = "How many days off do I get each year?"
docs = ["Staff receive 24 days of paid annual leave.",
        "The office is closed on public holidays.",
        "Each year, sales targets are set in days of April."]
v = emb.encode([query] + docs, normalize_embeddings=True)
print("\nsentence similarity to:", query)
for doc, score in zip(docs, v[1:] @ v[0]):
    print(f"  {score:.3f}  {doc}")
