"""One gradient step of logistic regression in Keras (TensorFlow) and in JAX: same answer."""
import os

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

import jax
import jax.numpy as jnp
import keras
import numpy as np

X = np.array([[0.5, 1.0], [-1.0, -0.5], [1.5, 0.5], [-0.5, -1.5]], dtype="float32")
y = np.array([1, 0, 1, 0], dtype="float32")


def keras_step():                       # high level: describe the model, then call fit
    model = keras.Sequential([keras.Input((2,)),
                              keras.layers.Dense(1, activation="sigmoid",
                                                 kernel_initializer="zeros")])
    model.compile(optimizer=keras.optimizers.SGD(0.5), loss="binary_crossentropy")
    model.fit(X, y, batch_size=4, epochs=1, verbose=0, shuffle=False)
    w, b = model.get_weights()
    return w.ravel(), b


def jax_step():                         # low level: write a function, ask for its gradient
    def loss(params):
        z = X @ params["w"] + params["b"]
        return jnp.mean(jnp.logaddexp(0, z) - y * z)

    params = {"w": jnp.zeros(2), "b": jnp.zeros(1)}
    grads = jax.jit(jax.grad(loss))(params)
    new = jax.tree.map(lambda p, g: p - 0.5 * g, params, grads)
    return new["w"], new["b"]


if __name__ == "__main__":
    for name, step in [("keras/" + keras.backend.backend(), keras_step), ("jax", jax_step)]:
        w, b = step()
        print(f"{name:18} w={np.round(np.asarray(w), 4)} b={np.round(np.asarray(b), 4)}")
