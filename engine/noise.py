"""Measure how an average of random samples settles down.

If single samples have variance V, the average of N of them has variance V / N.
Its expected error is the square root of that. So four times as many samples
halve the error.
"""

import numpy as np


def convergence(samples, points=200):
    """How the average of the samples developed, as (counts, averages, errors).

    Looks after 1, 2, 3... samples, then in ever larger steps, so that a long
    history still gives a short list that is even on a logarithmic axis.
    """
    samples = np.asarray(samples, dtype=float)
    counts = np.unique(np.geomspace(1, len(samples), points).astype(int))
    average = np.cumsum(samples)[counts - 1] / counts
    average_of_squares = np.cumsum(samples**2)[counts - 1] / counts
    spread = np.maximum(average_of_squares - average**2, 0)
    error = np.sqrt(spread / np.maximum(counts - 1, 1))
    return counts, average, error
