
import tensorflow as tf
import numpy as np
import re
pad_sequences = tf.keras.preprocessing.sequence.pad_sequences


class PickleableKeras:
    def __init__(self, model):
        # Save architecture & initial weights (after build/train)
        self._model_json = model.to_json()
        self._weights    = model.get_weights()
        # Capture compile config
        self._loss       = model.loss
        self._opt_name   = model.optimizer.__class__.__name__
        self._opt_config = model.optimizer.get_config()
        # Rebuild immediately so `self.model` is usable
        self._build()

    def _build(self):
        # Reconstruct model from JSON + weights
        self.model = tf.keras.models.model_from_json(self._model_json)
        self.model.set_weights(self._weights)
        # Reconstruct optimizer by name + config
        OptimizerClass = getattr(tf.keras.optimizers, self._opt_name)
        optimizer = OptimizerClass(**self._opt_config)
        self.model.compile(loss=self._loss, optimizer=optimizer)

    def __getstate__(self):
        # When pickling: capture up-to-date weights
        return {
            'model_json': self._model_json,
            'weights':    self.model.get_weights(),
            'loss':       self._loss,
            'opt_name':   self._opt_name,
            'opt_config': self._opt_config
        }

    def __setstate__(self, state):
        # On unpickle: restore and rebuild
        self._model_json = state['model_json']
        self._weights    = state['weights']
        self._loss       = state['loss']
        self._opt_name   = state['opt_name']
        self._opt_config = state['opt_config']
        self._build()

    def predict_on_batch(self, X):
        return self.model.predict_on_batch(X)

    def train_on_batch(self, X, y):
        return self.model.train_on_batch(X, y)


class FullPipeline:
    def __init__(self, keras_model, tokenizer, maxlen):
        # Pre‐compile regexes for cleaning
        self._re_url = re.compile(r'http\S+')
        self._re_non = re.compile(r'[^a-z0-9 ]+')
        # Wrap the trained Keras model
        self.keras     = PickleableKeras(keras_model)
        self.tokenizer = tokenizer
        self.maxlen    = maxlen

    def __setstate__(self, state):
        """Called when unpickling - restores instance attributes"""
        # Restore all pickled attributes
        self.__dict__.update(state)
        
        # Re-compile regex patterns (these don't pickle well)
        self._re_url = re.compile(r'http\S+')
        self._re_non = re.compile(r'[^a-z0-9 ]+')

    def _clean(self, text: str) -> str:
        t = text.lower()
        t = self._re_url.sub(' ', t)
        t = self._re_non.sub(' ', t)
        return re.sub(r'\s+', ' ', t).strip()

    def predict_one(self, text: str) -> int:
        clean = self._clean(text)
        seq   = self.tokenizer.texts_to_sequences([clean])
        X     = pad_sequences(seq, maxlen=self.maxlen)
        prob  = self.keras.predict_on_batch(X)[0][0]
        return int(prob > 0.5)

    def learn_one(self, text: str, y: int):
        clean = self._clean(text)
        seq   = self.tokenizer.texts_to_sequences([clean])
        X     = pad_sequences(seq, maxlen=self.maxlen)
        self.keras.train_on_batch(X, np.array([y]))
        return self
