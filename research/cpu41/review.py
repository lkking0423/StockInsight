"""CPU-only blind audit sample and optional local frozen BERT comparison."""

import os
import sys
from pathlib import Path

import pandas as pd

from archive import OUT


def select():
    df = pd.read_parquet(OUT / "events.parquet")
    frame = pd.concat(
        [
            df[df.source == src].sample(100, random_state=776 + i)
            for i, src in enumerate(["news", "sina", "notice"])
        ]
    ).reset_index(drop=True)
    frame.index.name = "id"
    if (OUT / "review_blind.csv").exists():
        existing = pd.read_csv(OUT / "review_blind.csv")
        if existing.key.tolist() != frame.key.tolist():
            raise ValueError(
                "Archive changed. Preserve the previous review and work in a new directory."
            )
        return frame
    frame[["code", "name", "time", "title", "url", "source", "key"]].assign(
        relevance="", direction="", notes=""
    ).to_csv(OUT / "review_blind.csv", encoding="utf-8-sig")
    return frame


def infer(sample):
    import torch

    torch.set_num_threads(4)
    from transformers import BertForSequenceClassification, BertTokenizerFast

    d = Path(os.getenv("SENTIMENT_DIR", "../models/sentiment"))
    tok = BertTokenizerFast.from_pretrained(d, local_files_only=True)
    model = (
        BertForSequenceClassification.from_pretrained(d, local_files_only=True, use_safetensors=True)
        .to("cpu")
        .eval()
    )
    assert all(p.device.type == "cpu" for p in model.parameters())
    ix = model.config.label2id
    scores = []
    with torch.inference_mode():
        for n in range(0, len(sample), 12):
            inputs = tok(
                sample.title.tolist()[n : n + 12],
                return_tensors="pt",
                truncation=True,
                max_length=112,
                padding=True,
            )
            prob = model(**inputs).logits.softmax(-1)
            scores.extend((prob[:, ix["positive"]] - prob[:, ix["negative"]]).tolist())
    sample["bert"] = scores
    sample["bert_class"] = (sample.bert > 0.25).astype(int) - (sample.bert < -0.25).astype(int)
    sample.to_parquet(OUT / "review.parquet")
    print("CPU", sample.groupby("source").bert_class.value_counts())


if __name__ == "__main__":
    a = select()
    if "--bert" in sys.argv:
        infer(a)
