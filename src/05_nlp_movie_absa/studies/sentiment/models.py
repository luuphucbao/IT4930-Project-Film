# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/sentiment/models.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Cài đặt các mô hình cơ sở và có giám sát cho phân loại cảm xúc tag phim (VADER, Most-Frequent, TF-IDF LogReg, MiniLM LogReg) kèm kiểm tra tách tập chống rò rỉ.
# ==============================================================================
"""VADER, most-frequent and supervised sentiment models."""
from __future__ import annotations
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.dummy import DummyClassifier
from sklearn.metrics import accuracy_score, f1_score, confusion_matrix
from sklearn.model_selection import train_test_split
from ...shared.normalization import soft_normalize as normalize_tag, hard_normalize

LABELS = ["negative", "neutral", "positive"]


# Xác định trạng thái kiểm duyệt của tập nhãn (chỉ trả USER_REVIEWED khi mọi dòng đều đã được người dùng duyệt).
def annotation_reference_status(frame):
    """Only explicit review of every row marks a reference set as reviewed."""
    reviewed = (len(frame) > 0 and "review_status" in frame
                and frame.review_status.eq("user_reviewed").all())
    return "USER_REVIEWED" if reviewed else "PROVISIONAL_PENDING_USER_REVIEW"


# Chuyển điểm tổng hợp compound của VADER sang nhãn 3 lớp (positive/negative/neutral) theo ngưỡng ±0.05.
def _polarity_label(compound):
    """Ngưỡng VADER chuẩn; score trong (-0.05, 0.05) được xem là neutral."""
    if compound >= 0.05:
        return "positive"
    if compound <= -0.05:
        return "negative"
    return "neutral"


# Chạy VADER trên danh sách chuỗi tag và trả về mảng nhãn dự đoán kèm danh sách điểm compound.
def vader_predictions(strings):
    """Trả (nhãn dự đoán, compound scores); chưa phải đánh giá accuracy."""
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

    vader = SentimentIntensityAnalyzer()
    scores = [vader.polarity_scores(text)["compound"] for text in strings]
    labels = np.array([_polarity_label(score) for score in scores])
    return labels, scores


# Kiểm tra cột bắt buộc, chuẩn hóa tag mềm/cứng và phát hiện mâu thuẫn nhãn cùng hard key trước khi đánh giá.
def _validate_annotations(annotations):
    """Chuẩn hóa nhãn đầu vào và phát hiện nhãn mâu thuẫn cùng hard key."""
    if not {"tag", "label"}.issubset(annotations.columns):
        raise ValueError("Sentiment CSV requires tag,label and optionally split=train/test")
    frame = annotations.copy()
    if frame.tag.isna().any() or frame.label.isna().any():
        raise ValueError("Fill all annotation tags/labels before evaluation")
    frame["tag"] = frame.tag.map(normalize_tag)
    if frame.tag.eq("").any() or not set(frame.label).issubset(LABELS):
        raise ValueError("Labels must be negative/neutral/positive and tags must be nonempty")
    frame["tag_key"] = frame.tag.map(hard_normalize)
    if frame.tag_key.eq("").any():
        raise ValueError("Annotation tag has an empty hard-normalized key")
    if frame.groupby("tag_key").label.nunique().gt(1).any():
        raise ValueError("Conflicting human labels for the same hard-normalized tag key")
    return frame


# Tách tập train/test theo hard key duy nhất (hoặc kiểm tra cột split sẵn có) để chống rò rỉ dữ liệu giữa các biến thể tag.
def _split_annotations(frame, seed):
    """Mỗi hard key chỉ xuất hiện ở một phần, dù cách viết tag khác nhau."""
    if "split" in frame:
        if not set(frame.split).issubset({"train", "test"}):
            raise ValueError("Annotation split must be train or test")
        train = frame[frame.split.eq("train")]
        test = frame[frame.split.eq("test")]
        if set(train.tag_key) & set(test.tag_key):
            raise ValueError("Hard-normalized tag key leakage between sentiment train/test")
        train = train.drop_duplicates("tag_key")
        test = test.drop_duplicates("tag_key")
    else:
        frame = frame.drop_duplicates("tag_key")
        counts = frame.label.value_counts()
        if len(counts) < 2 or counts.min() < 2:
            raise ValueError("Need at least two examples per observed class or provide explicit train/test splits")
        n_test = max(len(counts), int(np.ceil(0.25 * len(frame))))
        train, test = train_test_split(
            frame, test_size=n_test, random_state=seed, stratify=frame.label,
        )
    if not len(train) or not len(test):
        raise ValueError("Sentiment train and test must both be nonempty")
    return train, test


# Tính accuracy, macro-F1 và ma trận nhầm lẫn trên cùng thứ tự 3 lớp nhãn cho mọi mô hình.
def _score_predictions(expected, predicted):
    """Dùng cùng ba lớp và thứ tự confusion matrix cho mọi baseline."""
    return {
        "accuracy": float(accuracy_score(expected, predicted)),
        "macro_f1": float(f1_score(
            expected, predicted, labels=LABELS, average="macro", zero_division=0,
        )),
        "confusion_matrix": confusion_matrix(expected, predicted, labels=LABELS).tolist(),
    }


# Đánh giá nhanh so sánh VADER với mô hình đa số (most_frequent) trên tập nhãn kiểm định độc lập.
def evaluate_sentiment(annotations=None, seed=42):
    """So VADER với most-frequent trên cùng nhãn test độc lập."""
    if annotations is None:
        # Không lấy VADER prediction làm ground truth để tạo F1 giả.
        return {
            "status": "NOT_EVALUATED",
            "reason": "Independent human labels required; VADER predictions are not ground truth",
            "vader": {"macro_f1": None},
            "most_frequent": {"macro_f1": None},
        }
    frame = _validate_annotations(annotations)
    train, test = _split_annotations(frame, seed)
    result = {
        "status": "EVALUATED",
        "train_tags": len(train),
        "test_tags": len(test),
        "label_order": LABELS,
    }
    result["vader"] = _score_predictions(test.label, vader_predictions(test.tag.tolist())[0])

    # Baseline learns only the most frequent training label.
    dummy = DummyClassifier(strategy="most_frequent", random_state=seed)
    dummy.fit(np.zeros((len(train), 1)), train.label)
    result["most_frequent"] = _score_predictions(
        test.label, dummy.predict(np.zeros((len(test), 1))))
    return result




# Huấn luyện các mô hình cảm xúc trên tập train (Dummy, TF-IDF LogReg, MiniLM LogReg), dự đoán cùng VADER trên tập test và trả về đối tượng đã khớp.
def fit_predict(train, test, seed, embeddings=None):
    """Fit only train labels/features; retain fitted objects for reproducibility."""
    predictions = {'vader': vader_predictions(test.tag.tolist())[0]}
    model = DummyClassifier(strategy='most_frequent', random_state=seed)
    model.fit(np.zeros((len(train), 1)), train.label)
    predictions['most_frequent'] = model.predict(np.zeros((len(test), 1)))
    fitted = {'most_frequent': model}
    model = make_pipeline(TfidfVectorizer(ngram_range=(1,2)), LogisticRegression(
        class_weight='balanced', max_iter=1000, random_state=seed))
    model.fit(train.tag, train.label)
    predictions['tfidf_logreg'] = model.predict(test.tag)
    fitted['tfidf_logreg'] = model
    if embeddings is not None:
        model = LogisticRegression(class_weight='balanced', max_iter=1000, random_state=seed)
        model.fit(np.stack([embeddings[key] for key in train.tag_key]), train.label)
        predictions['minilm_logreg'] = model.predict(np.stack([embeddings[key] for key in test.tag_key]))
        fitted['minilm_logreg'] = model
    return predictions, fitted
