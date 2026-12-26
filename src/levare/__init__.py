import os

# The sums here are small and there are many at once: one thread each. Left alone, the algebra under
# numpy starts one for each core, and they burn all of them while they wait for work.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("DUCC0_NUM_THREADS", "1")  # the transforms of scipy, the same
