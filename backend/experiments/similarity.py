from sentence_transformers import SentenceTransformer

list_of_texts = [
    # 1. Same meaning, different words
    "fristlose Kündigung",
    "außerordentliche Kündigung aus wichtigem Grund",
    # 2. German vs. English
    "Kündigungsfrist",
    "notice period",
    # 3. Unrelated
    "Urlaubsanspruch",
    "Mord",
    # 4. Negation
    "Der Arbeitgeber darf kündigen.",
    "Der Arbeitgeber darf nicht kündigen.",
    # 5. Exact numbers
    "§ 626 BGB",
    "§ 623 BGB",
    # 6. Question vs. the actual law text (the real RAG case)
    "Wie lange habe ich Zeit, nach einem Vorfall fristlos zu kündigen?",
    "Die Kündigung kann nur innerhalb von zwei Wochen erfolgen. Die Frist beginnt mit dem Zeitpunkt, in dem der Kündigungsberechtigte von den für die Kündigung maßgebenden Tatsachen Kenntnis erlangt.",
]


model = SentenceTransformer("BAAI/bge-m3")

embeddings = model.encode(list_of_texts, normalize_embeddings=True)
print("shape:", embeddings.shape)  # (12, 1024) for bge-m3: one 1024-number vector per text

# Cosine similarity of every text with every other text -> 12x12 matrix
scores = model.similarity(embeddings, embeddings)

print("\nPairs:")
for i in range(0, len(list_of_texts), 2):
    print(f"{scores[i, i + 1].item():.3f}  {list_of_texts[i][:60]!r}  vs  {list_of_texts[i + 1][:60]!r}")

# Baseline: how similar are clearly unrelated texts?
print("\nBaseline (unrelated):")
for i, j in [(0, 5), (4, 8), (3, 7)]:
    print(f"{scores[i, j].item():.3f}  {list_of_texts[i]!r}  vs  {list_of_texts[j]!r}")