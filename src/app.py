import pandas as pd
import streamlit as st

from demo import answer, source_label, create_client
from config import anthropic_model
from search import STRATEGY, load_access, load_search, search

st.set_page_config(page_title="Cardiometabolic guideline library", layout="wide")
st.title("Cardiometabolic guideline library")


@st.cache_resource  # load once, not on every click
def load_all():
    return load_search()


library, ask, results = st.tabs(["Library", "Ask", "Results"])

with library:
    docs = pd.read_csv("data/documents.csv")
    st.write(f"{len(docs)} documents, {(docs['status'] == 'current').sum()} current")
    st.dataframe(
        docs[["title", "publisher", "version", "status", "published", "last_updated", "downloaded", "page_url"]],
        column_config={"page_url": st.column_config.LinkColumn("source")},
        hide_index=True,
    )

    st.subheader("Source information and access")
    st.dataframe(pd.read_csv("data/sources_info.csv"), hide_index=True)
    st.write("Link-only sources: we keep the title and link, never the text")
    st.dataframe(pd.read_csv("data/links.csv"),
                 column_config={"page_url": st.column_config.LinkColumn("source")}, hide_index=True)

    st.subheader("Data quality")
    st.dataframe(pd.read_csv("reports/quality_report.csv"), hide_index=True)
    dups = pd.read_csv("reports/duplicates.csv")
    st.write(f"{len(dups)} near-duplicate passage pairs, "
             f"{(~dups['same_document']).sum()} of them between different documents")
    st.dataframe(dups, hide_index=True)

with ask:
    st.caption(f"Answers use Anthropic {anthropic_model()}. Clicking Ask sends a request billed to your Anthropic API account.")
    tests = pd.read_csv("data/eval/questions.csv")
    picked = st.selectbox("Pick one of our test questions, or write your own below",
                          ["(my own question)"] + list(tests["question"].unique()))
    question = st.text_input("Question", "" if picked == "(my own question)" else picked)
    roles = list(load_access()[1])
    role = st.radio("Ask as", roles, horizontal=True,
                    help="Each role only sees the documents it is allowed to (configs/access.yaml)")
    # languages come from the data, a new language shows up by itself
    languages = sorted(pd.read_csv("data/sources_info.csv")["language"].unique())
    language = st.radio("Language", ["all"] + languages, horizontal=True,
                        help="Search only passages in this language")

    if st.button("Ask") and question:
        try:
            client = create_client()
        except ValueError as exc:
            st.error(str(exc))
            st.stop()
        model, chunks, index = load_all()
        top = search(question, model, chunks, index, role=role,
                     language=None if language == "all" else language)
        if not top:
            st.warning(f"No documents a {role} user may see in this language match this question.")
            st.stop()

        # for a test question, show the sentence the answer should come from
        # (pages in questions.csv are from the first pdf versions, newer versions moved them)
        expected = tests[tests["question"] == question]
        for d, evidence in zip(expected["doc_id"], expected["evidence"]):
            st.info(f"Test question. Expected answer from {d.replace('_', ' ').upper()}: \"{evidence}\"")

        with st.spinner("Writing answer..."):
            try:
                with client:
                    st.markdown(answer(question, top, client))
            except RuntimeError as exc:
                st.error(str(exc))
        st.subheader("Sources")
        for n, c in enumerate(top, start=1):
            with st.expander(f"[{n}] {source_label(c)}"):
                st.write(c["text"])
        st.caption(f"Chunks: {STRATEGY}. Superseded versions are filtered out. Searched as: {role}, language: {language}.")

        # link-only sources on the same topics, never searched, only pointed to
        links = pd.read_csv("data/links.csv")
        related = links[links["topic"].isin({c["topic"] for c in top})]
        if len(related):
            st.subheader("See also")
            for _, link in related.iterrows():
                st.markdown(f"- [{link['title']}]({link['page_url']}) ({link['publisher']}, link only)")

with results:
    st.caption("Text-based evaluation: a passage counts as the answer if it is from the right document and holds at least 80% of the words of the evidence sentence.")
    st.subheader("Chunking methods")
    scores = pd.read_csv("reports/retrieval_results.csv")
    st.write(f"{scores['questions'][0]} test questions, top 5 results per question")
    st.dataframe(scores, hide_index=True)
    metric = st.radio("Metric", ["Hit@5", "R@5", "MRR", "nDCG@5", "P@5"], horizontal=True)
    st.bar_chart(scores, x="strategy", y=metric)

    st.subheader("Version safety")
    st.write("Same questions with an outdated NG136 (2019) in the library, version filter off and on")
    versions = pd.read_csv("reports/version_results.csv")
    st.dataframe(versions, hide_index=True)
    # with the filter on every bar is 0, so only "off" is drawn
    st.write("Share of questions that got outdated text without the filter (with the filter it is 0 for every method)")
    st.bar_chart(versions[versions["version_filter"] == "off"], x="strategy", y="questions_with_outdated")

    st.subheader("Metadata filter")
    st.write("Vector search alone vs. using MeSH labels of the question to filter or boost passages (version filter on)")
    meta = pd.read_csv("reports/metadata_results.csv")
    st.dataframe(meta, hide_index=True)
    st.write(f"Hit@5 for the chunks the app uses ({STRATEGY})")
    st.bar_chart(meta[meta["strategy"] == STRATEGY], x="method", y="Hit@5")