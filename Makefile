.PHONY: hooks secrets

hooks: ## Turn on secret-scanning Git hooks
	git config core.hooksPath .githooks

secrets: ## Scan history and working files
	gitleaks git --redact --no-banner .
	gitleaks dir --redact --no-banner .
