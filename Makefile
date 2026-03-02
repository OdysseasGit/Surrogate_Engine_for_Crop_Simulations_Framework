.PHONY: all env env-update clean

ENV_PREFIX := ./plugin_env
ENV_FILE   := plugin-env.yml
MAMBA ?= mamba

all: env

env:
	$(MAMBA) env create --prefix $(ENV_PREFIX) -f $(ENV_FILE)

env-update:
	$(MAMBA) env update --prefix $(ENV_PREFIX) -f $(ENV_FILE) --prune

clean:
	rm -rf $(ENV_PREFIX)