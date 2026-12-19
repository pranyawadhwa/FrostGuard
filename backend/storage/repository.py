"""Storage adapters for FrostGuard.

Without FROSTGUARD_TABLE this module intentionally uses volatile memory. It is
useful for demos and tests, but never presents itself as DynamoDB.
"""
import json
import os
from threading import Lock

_records: dict[tuple[str, str], dict] = {}
_lock = Lock()


class MemoryStore:
    mode = "local"

    def put(self, kind, item):
        with _lock:
            _records[(kind, item["id"])] = dict(item)

    def claim(self, kind, item):
        with _lock:
            key = (kind, item["id"])
            if key in _records:
                return False
            _records[key] = dict(item)
            return True

    def get(self, kind, item_id):
        with _lock:
            value = _records.get((kind, item_id))
            return dict(value) if value else None

    def list(self, kind):
        with _lock:
            return [dict(v) for (record_kind, _), v in _records.items() if record_kind == kind]


class DynamoStore:
    mode = "dynamodb"

    def __init__(self, table_name, resource=None):
        if resource is None:
            import boto3
            resource = boto3.resource("dynamodb", region_name=os.getenv("AWS_REGION"))
        self.table = resource.Table(table_name)

    def put(self, kind, item):
        self.table.put_item(Item={"kind": kind, "id": item["id"], "created_at": item.get("created_at", ""),
                                  "payload": json.dumps(item, ensure_ascii=False)})

    def claim(self, kind, item):
        try:
            self.table.put_item(Item={"kind": kind, "id": item["id"], "created_at": item.get("created_at", ""),
                                      "payload": json.dumps(item, ensure_ascii=False)},
                                ConditionExpression="attribute_not_exists(id)")
            return True
        except Exception as exc:
            if getattr(exc, "response", {}).get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                return False
            raise

    def get(self, kind, item_id):
        item = self.table.get_item(Key={"kind": kind, "id": item_id}).get("Item")
        return json.loads(item["payload"]) if item else None

    def list(self, kind):
        from boto3.dynamodb.conditions import Key
        result, kwargs = [], {"KeyConditionExpression": Key("kind").eq(kind)}
        while True:
            page = self.table.query(**kwargs)
            result.extend(json.loads(item["payload"]) for item in page.get("Items", []))
            if "LastEvaluatedKey" not in page:
                return result
            kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def make_store():
    table = os.getenv("FROSTGUARD_TABLE")
    return DynamoStore(table) if table else MemoryStore()


store = make_store()


def create_farmer(item):
    store.put("farmer", item)
    return item


def get_farmer(farmer_id):
    return store.get("farmer", farmer_id)


def list_farmers():
    return store.list("farmer")


def save_assessment(item):
    store.put("assessment", item)
    return item


def get_alerts():
    return store.list("alert")


def save_feedback(item):
    store.put("feedback", item)
    return item


def save_village(item):
    """Persist the configured village record when a deployment needs a village catalogue."""
    store.put("village", item)
    return item
