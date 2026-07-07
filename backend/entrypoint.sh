#!/bin/bash
set -e

echo "Waiting for database..."
python3 - <<'PYEOF'
import time, sys
from sqlalchemy import create_engine
from app.core.config import settings

for i in range(30):
    try:
        create_engine(settings.DATABASE_URL).connect().close()
        print("Database is ready.")
        sys.exit(0)
    except Exception as e:
        print(f"  attempt {i+1}/30: {e}")
        time.sleep(2)
print("Database did not become ready in time.")
sys.exit(1)
PYEOF

echo "Ensuring tables exist..."
python3 -c "
from app.db.session import Base, engine
from app.models import models as m
Base.metadata.create_all(bind=engine)
"

NEEDS_SEED=$(python3 -c "
from app.db.session import SessionLocal
from app.models import models as m
db = SessionLocal()
count = db.query(m.Customer).count()
db.close()
print('yes' if count == 0 else 'no')
")

if [ "$NEEDS_SEED" = "yes" ]; then
    echo "Database is empty — generating and loading seed data (this takes a minute)..."
    python3 /app/scripts/generate_seed_data.py
    python3 /app/scripts/seed_db.py
else
    echo "Database already seeded, skipping."
fi

echo "Starting API server..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
