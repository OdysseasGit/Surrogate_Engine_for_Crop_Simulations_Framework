.PHONY: all conda

all: conda

conda:
	conda env create --prefix ./plugin_env -f plugin-env.yml --force
