"""Logistic regression with gradient descent, in NumPy."""
import numpy as np


def sigmoid(z: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-np.clip(z, -500, 500)))  # clip avoids overflow


def fit(x: np.ndarray, y: np.ndarray, lr: float = 0.1, steps: int = 2000, l2: float = 0.01):
    w, b = np.zeros(x.shape[1]), 0.0
    for _ in range(steps):
        error = sigmoid(x @ w + b) - y  # gradient of log loss wrt the logit
        w -= lr * (x.T @ error / len(y) + l2 * w)
        b -= lr * error.mean()          # the bias is not penalised
    return w, b


def predict(x: np.ndarray, w: np.ndarray, b: float) -> np.ndarray:
    return (sigmoid(x @ w + b) >= 0.5).astype(int)
