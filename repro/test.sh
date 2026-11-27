#!/bin/sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLCONFIGDIR=/tmp/mpl
python repro/materialize.py
python -m unittest discover -s tests -v
python -m unittest discover -s results/25.11.26 -p 'test_*.py' -v
python -m unittest discover -s results/26.11.26 -p 'test_bonus.py' -v
python -m unittest discover -s results/26.11.26/05_front_primary_gemma -p 'test_rules.py' -v
