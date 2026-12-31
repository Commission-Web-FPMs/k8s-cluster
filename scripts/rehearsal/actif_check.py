"""Run only against the isolated MySQL restore. No login, heartbeat or mail."""
import json
from sqlalchemy import inspect
from wsgi import app, db, OIDCIdentity, User


def check(condition):
    if not condition:
        raise ValueError("Actif rehearsal mismatch")


with app.app_context():
    check(not any(app.config[k] for k in ("FIREBASE_SYNC_ENABLED", "MAIL_ENABLED", "PC_INGEST_TOKEN")))
    table = OIDCIdentity.__tablename__
    schema = inspect(db.engine)
    check(schema.has_table(table))
    keys = schema.get_foreign_keys(table)
    check(any(k["referred_table"] == "users" and k["constrained_columns"] == ["user_id"] for k in keys))
    unique = {tuple(key["column_names"]) for key in schema.get_unique_constraints(table)}
    check({("issuer", "subject"), ("user_id",)} <= unique)
    check(db.session.query(OIDCIdentity).count() == 0)
    client = app.test_client()
    check(client.get("/api/ready").status_code == 200)
    check(client.get("/api/admin/pcs/stats").status_code in (401, 403))
    response = client.get("/api/pcs")
    check(response.status_code == 200 and not response.get_json().get("degraded"))
    pcs = response.get_json()["pcs"]
    check(all(pc["user"] == "---" for pc in pcs))
    print(json.dumps({"anonymous_masked_pcs": len(pcs), "users": db.session.query(User).count(), "links": 0}))
