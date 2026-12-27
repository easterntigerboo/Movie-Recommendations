"""Run python build.py for a local check. Streamlit builds the index in memory."""
from pathlib import Path
import re
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

SOURCE = Path(__file__).with_name("movies_data.csv")
FIELDS = ["title", "genres", "keywords", "overview"]
# English stop words kept locally so cloud startup needs no NLTK downloads.
STOP = set("""i me my myself we our ours ourselves you your yours yourself yourselves
he him his himself she her hers herself it its itself they them their theirs
themselves what which who whom this that these those am is are was were be been
being have has had having do does did doing a an the and but if or because as
until while of at by for with about against between into through during before
after above below to from up down in out on off over under again further then
once here there when where why how all any both each few more most other some
such no nor not only own same so than too very can will just don should now
ll re ve ain aren couldn didn doesn hadn hasn haven isn ma mightn mustn needn
shan shouldn wasn weren won wouldn""".split())


def clean(text):
    words = re.sub(r"[^a-zA-Z\s]", "", text).lower().split()
    return " ".join(w for w in words if w not in STOP)


def build(source=SOURCE):
    df = pd.read_csv(source, dtype=str)
    df.columns = df.columns.str.strip().str.lower()
    missing = sorted(set(FIELDS) - set(df.columns))
    if missing:
        raise ValueError("Missing columns: " + ", ".join(missing))
    for field in FIELDS:
        df[field] = df[field].str.strip().replace("", pd.NA)
    df = df.dropna(subset=FIELDS).reset_index(drop=True)
    if len(df) < 2:
        raise ValueError("Include at least two movies with all four fields filled.")
    date = next((c for c in ("release_date", "year", "release_year") if c in df), None)
    df["year"] = (df[date].str.extract(r"((?:18|19|20)\d{2})", expand=False)
                  .fillna("") if date else "")
    df["label"] = df.title + df.year.map(lambda y: f" ({y})" if y else "")
    text = (df.genres + " " + df.keywords + " " + df.overview).map(clean)
    matrix = TfidfVectorizer(max_features=5000).fit_transform(text)
    return df, matrix


def recommend(matrix, index, count=5):
    scores = cosine_similarity(matrix[index], matrix).ravel()
    return [int(i) for i in (-scores).argsort(kind="stable")
            if i != index and scores[i] > 0][:count]


if __name__ == "__main__":
    movies, vectors = build()
    print("Movies and TF-IDF features:", vectors.shape)
    print("Matches for", movies.label.iloc[0])
    print(movies.label.iloc[recommend(vectors, 0)].to_string(index=False))
