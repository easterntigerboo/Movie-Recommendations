"""Launch with streamlit run app.py."""
from io import BytesIO
import os
import re
import requests
import streamlit as st
from build import SOURCE, build, recommend

st.set_page_config(page_title="Next Screening", page_icon="🎬", layout="wide")


@st.cache_resource(max_entries=3)
def catalog(raw):
    return build(BytesIO(raw))


@st.cache_data(ttl=86400, max_entries=1500, show_spinner=False)
def details(title, year, imdb, key):
    params = {"apikey": key, "plot": "short", "type": "movie"}
    if re.fullmatch(r"tt\d+", imdb):
        params["i"] = imdb
    else:
        params["t"] = title
        if year:
            params["y"] = year
    response = requests.get("https://www.omdbapi.com/", params=params, timeout=5)
    if response.status_code in (401, 403, 429):
        raise PermissionError
    response.raise_for_status()
    data = response.json()
    if data.get("Response") != "True":
        if "not found" in data.get("Error", "").lower():
            return {}
        raise PermissionError
    return {k: v for k, v in data.items() if v and v != "N/A"}


st.title("Next Screening")
st.write("Pick a film to discover others with similar genres, themes and stories.")
upload = None
if not SOURCE.exists():
    upload = st.file_uploader("Upload movies_data.csv", type="csv")
    st.caption("Required columns · title, genres, keywords, overview")
    if upload is None:
        st.stop()
try:
    movies, matrix = catalog(upload.getvalue() if upload else SOURCE.read_bytes())
except (ValueError, OSError) as exc:
    st.error(f"Could not build the movie catalogue. {exc}")
    st.stop()

key = os.getenv("OMDB_API_KEY", "")
if not key:
    try:
        key = st.secrets["OMDB_API_KEY"]
    except (FileNotFoundError, KeyError):
        pass
if not key:
    st.info("Showing CSV overviews. Add OMDB_API_KEY to Streamlit secrets for plots and posters.")

with st.form("search"):
    index = st.selectbox("Search by title", movies.sort_values("label").index.tolist(),
                         format_func=lambda i: movies.at[i, "label"])
    submitted = st.form_submit_button("Find similar movies", type="primary")
if not submitted:
    st.stop()

matches = recommend(matrix, index)
notice = st.empty()
for position, i in enumerate([index] + matches):
    row = movies.iloc[i]
    if position == 1:
        st.subheader("You might also like")
    info = {}
    if key:
        try:
            info = details(row.title, row.year, str(row.get("imdb_id", "")), key)
        except PermissionError:
            notice.warning("OMDb declined the request. Check your key and usage limit.")
            key = ""
        except (requests.RequestException, ValueError):
            notice.warning("OMDb is unavailable. Showing catalogue overviews.")
            key = ""
    with st.container(border=True):
        poster, copy = st.columns([1, 4])
        url = info.get("Poster", "")
        if url.startswith(("https://", "http://")):
            poster.image(url.replace("http://", "https://", 1), width=150)
        else:
            poster.caption("Poster unavailable")
        copy.caption("YOUR PICK" if not position else f"MATCH {position:02d}")
        copy.subheader(row.label)
        rating = info.get("imdbRating")
        copy.caption(" · ".join(filter(None, [info.get("Genre", row.genres),
                     info.get("Runtime"), f"IMDb {rating}/10" if rating else ""])))
        copy.write(info.get("Plot", row.overview))
        copy.caption("Plot via OMDb" if "Plot" in info else "Catalogue overview")
if not matches:
    st.info("No other movie shares indexed terms with this selection.")
