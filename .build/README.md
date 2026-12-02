# Rebuild the public gem5 Lab demo

Run the builder against the checkout containing the relevant version of `student_lab`.

```sh
python3 -B .build/build.py /path/to/gem5 /path/to/empty/output
```

Copy `runtime/pyodide` from this branch into the new output before deployment. It contains the required browser files from the official [Pyodide 0.28.3 core release](https://github.com/pyodide/pyodide/releases/tag/0.28.3). The source archive is `pyodide-core-0.28.3.tar.bz2` and its SHA-256 is `46fd28bfacd5b78333d73f171412cc992a2cab2332b067e4d2181fd255cca730`.

The browser worker validates configurations and draws architecture views using the classroom catalogue. The fictional result files are generated at build time. The runtime has no simulation endpoint.
