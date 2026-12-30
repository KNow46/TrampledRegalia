DB_FILE ?= backend/app.db
DB_TABLES := password_reset_tokens email_verification_tokens users

.PHONY: help clean-db db-clean

help:
	@echo "Available targets:"
	@echo "  clean-db    Remove application data from the SQLite database, keeping schema intact"
	@echo ""
	@echo "Options:"
	@echo "  DB_FILE     SQLite database file path (default: $(DB_FILE))"
	@echo ""
	@echo "Examples:"
	@echo "  make clean-db"
	@echo "  make clean-db DB_FILE=backend/app.db"

clean-db: db-clean

db-clean:
	@python3 backend/scripts/clean_db.py "$(DB_FILE)" $(DB_TABLES)
