DB_FILE ?= backend/app.db
DB_TABLES := player_relations recruitment_orders army_path_steps armies battle_participants battles buildings territories players worlds password_reset_tokens email_verification_tokens users

.PHONY: help clean-db db-clean seed-world

help:
	@echo "Available targets:"
	@echo "  clean-db    Remove application data from the SQLite database, keeping schema intact"
	@echo "  seed-world  Migrate and create a 30x30 development world with four players"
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

seed-world:
	cd backend && uv run alembic upgrade head && uv run python -m scripts.seed_dev_world
