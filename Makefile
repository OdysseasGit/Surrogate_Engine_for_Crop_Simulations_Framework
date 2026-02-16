.PHONY: all conda

all: conda

conda:
	mamba env create --prefix ./plugin_env -f plugin-env.yml
