
import os
import pickle
import sys
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
from river import metrics
from app.model_pipeline import FullPipeline, PickleableKeras

sys.modules['__main__'].FullPipeline = FullPipeline
sys.modules['__main__'].PickleableKeras = PickleableKeras

class SentimentModel:
    def __init__(self, pipeline_path="model_pipeline.pkl"):
        self.pipeline_path = pipeline_path
        if not os.path.exists(pipeline_path):
            raise FileNotFoundError(f"No pipeline found at {pipeline_path}")
        # Load your pickled FullPipeline
        with open(pipeline_path, "rb") as f:
            self.pipeline = pickle.load(f)
        # Instantiate VADER once for pseudo-labeling
        self.vader = SentimentIntensityAnalyzer()

    def predict_batch(self, texts):
        """
        Return a list of 0/1 predictions for raw input texts.
        """
        return [self.pipeline.predict_one(t) for t in texts]

    def retrain(self, texts, verbose=False):
        """
        Incrementally update the pipeline on unlabeled `texts`:
        - Auto-label each via VADER (compound ≥0.05 → 1, ≤-0.05 → 0)
        - Skip neutral texts
        - Update rolling F1 and retrain one sample at a time
        - Re-pickle the updated pipeline
        """
        # 1) Pseudo-label via VADER
        data = []
        for t in texts:
            score = self.vader.polarity_scores(t)["compound"]
            if score >=  0.05:
                data.append((t, 1))
            elif score <= -0.05:
                data.append((t, 0))

        # 2) Incremental train & track rolling F1
        f1 = metrics.F1()
        for text, label in data:
            y_pred = self.pipeline.predict_one(text)
            f1.update(label, y_pred)
            self.pipeline.learn_one(text, label)
        if verbose:
            print(f"Retrained on {len(data)} examples — rolling F1: {f1.get():.3f}")

        # 3) Persist the updated pipeline
        with open(self.pipeline_path, "wb") as f:
            pickle.dump(self.pipeline, f)
        if verbose:
            print(f"Pipeline re-saved to {self.pipeline_path}")
