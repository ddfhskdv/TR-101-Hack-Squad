"""
data_processing.py
Handles text vectorization (TF-IDF), feature fusion with system metrics,
and keyword extraction for explainability.
"""

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import StandardScaler
import scipy.sparse as sp


class DataProcessor:
    def __init__(self):
        self.tfidf  = TfidfVectorizer(max_features=150, stop_words="english", ngram_range=(1, 2))
        self.scaler = StandardScaler()
        self.fitted = False

    def fit_transform(self, df: pd.DataFrame):
        text_features   = self.tfidf.fit_transform(df["complaint"])
        metric_features = self.scaler.fit_transform(
            df[["cpu_usage", "memory_usage", "error_count"]].values
        )
        self.fitted = True
        return self._fuse(text_features, metric_features)

    def transform(self, df: pd.DataFrame):
        if not self.fitted:
            raise RuntimeError("DataProcessor must be fitted before transform.")
        text_features   = self.tfidf.transform(df["complaint"])
        metric_features = self.scaler.transform(
            df[["cpu_usage", "memory_usage", "error_count"]].values
        )
        return self._fuse(text_features, metric_features)

    def _fuse(self, text_features, metric_features):
        return sp.hstack([text_features, sp.csr_matrix(metric_features)]).tocsr()

    def transform_single(self, complaint: str, cpu: float, memory: float, errors: int):
        df = pd.DataFrame([{
            "complaint":    complaint,
            "cpu_usage":    cpu,
            "memory_usage": memory,
            "error_count":  errors,
        }])
        return self.transform(df)

    def extract_keywords(self, complaint: str, top_n: int = 4) -> list:
        """Return top TF-IDF keywords from a single complaint string."""
        if not self.fitted:
            return []
        vec = self.tfidf.transform([complaint])
        feature_names = self.tfidf.get_feature_names_out()
        scores = vec.toarray()[0]
        top_indices = scores.argsort()[::-1][:top_n]
        return [feature_names[i] for i in top_indices if scores[i] > 0]
