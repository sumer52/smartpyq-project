"""Memory-bounded TF-IDF for repeated-question analysis.

Matches the standard smoothed-IDF, L2-normalized unigram weighting used by
scikit-learn's TfidfVectorizer. Uses sparse Python dictionaries and evaluates
cosine on demand rather than allocating an N x N dense array or importing
NumPy/SciPy/scikit-learn into the production request worker.
"""
from collections import Counter
from math import log, sqrt
import re

# The standard English stop-word vocabulary from scikit-learn 1.5.2
# (BSD-3-Clause; https://github.com/scikit-learn/scikit-learn).
# Vocabulary retained to preserve the former vectorizer's matching behavior.
STOP_WORDS = frozenset("""
a about above across after afterwards again against all almost alone along already also
although always am among amongst amoungst amount an and another any anyhow anyone anything
anyway anywhere are around as at back be became because become becomes becoming been
before beforehand behind being below beside besides between beyond bill both bottom but by
call can cannot cant co con could couldnt cry de describe detail do done down due during
each eg eight either eleven else elsewhere empty enough etc even ever every everyone
everything everywhere except few fifteen fifty fill find fire first five for former
formerly forty found four from front full further get give go had has hasnt have he hence
her here hereafter hereby herein hereupon hers herself him himself his how however hundred
i ie if in inc indeed interest into is it its itself keep last latter latterly least less
ltd made many may me meanwhile might mill mine more moreover most mostly move much must my
myself name namely neither never nevertheless next nine no nobody none noone nor not
nothing now nowhere of off often on once one only onto or other others otherwise our ours
ourselves out over own part per perhaps please put rather re same see seem seemed seeming
seems serious several she should show side since sincere six sixty so some somehow someone
something sometime sometimes somewhere still such system take ten than that the their them
themselves then thence there thereafter thereby therefore therein thereupon these they
thick thin third this those though three through throughout thru thus to together too top
toward towards twelve twenty two un under until up upon us very via was we well were what
whatever when whence whenever where whereafter whereas whereby wherein whereupon wherever
whether which while whither who whoever whole whom whose why will with within without
would yet you your yours yourself yourselves
""".split())
TOKEN = re.compile(r"(?u)\b\w\w+\b")


class SparseTfidfIndex:
    """Fit a compact vocabulary once and transform queries in the same space."""
    def __init__(self, texts, max_features=5000):
        counts = []
        df = Counter()
        total = Counter()
        for text in texts:
            terms = self._tokens(text)
            counts.append(terms)
            df.update(terms.keys())
            total.update(terms)
        vocab = sorted(total, key=lambda t: (-total[t], t))[:max_features]
        self.idf = {t: 1 + log((1 + len(counts)) / (1 + df[t])) for t in vocab}
        self.vectors = [self._normalize(terms) for terms in counts]

    @staticmethod
    def _tokens(text):
        return Counter(t for t in TOKEN.findall(text.lower()) if t not in STOP_WORDS)

    def _normalize(self, terms):
        weights = {term: count * self.idf[term] for term, count in terms.items() if term in self.idf}
        norm = sqrt(sum(weight * weight for weight in weights.values()))
        return {term: weight / norm for term, weight in weights.items()} if norm else {}

    def transform(self, text):
        return self._normalize(self._tokens(text))


def normalized_vectors(texts, max_features=5000):
    return SparseTfidfIndex(texts, max_features).vectors


def cosine(a, b):
    if len(a) > len(b):
        a, b = b, a
    return sum(weight * b.get(term, 0.0) for term, weight in a.items())
