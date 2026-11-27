#!/usr/bin/env bash

HOLOSOMA_DEPS_DIR=${HOLOSOMA_DEPS_DIR:-$PWD/.holosoma_deps} # or $HOME/.holosoma_deps
WORKSPACE_DIR=$HOLOSOMA_DEPS_DIR
CONDA_ROOT=$(conda info --base) # If you don't have Anaconda/Miniconda, use CONDA_ROOT=$HOLOSOMA_DEPS_DIR/miniconda3
