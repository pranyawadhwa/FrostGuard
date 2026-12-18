"""Small repository interface for local development and DynamoDB."""
import os
import json
from threading import Lock

_records = {}
_lock = Lock()


class MemoryStore:
    def put(self, kind, item):
        with _lock:
            _records[(kind, item["id"])] = dict(item)

    def get(self, kind, item_id):
        with _lock:
            value = _records.get((kind, item_id))
            return dict(value) if value else None

    def list(self, kind):
        with _lock:
            return [dict(v) for (k, _), v in _records.items() if k == kind]


class DynamoStore:
    def __init__(self, table_name):
        import boto3
        self.table = boto3.resource("dynamodb").Table(table_name)

    def put(self, kind, item):
        self.table.put_item(Item={"kind": kind, "id": item["id"], "payload": json.dumps(item)})

    def get(self, kind, item_id):
        item = self.table.get_item(Key={"kind": kind, "id": item_id}).get("Item")
        return json.loads(item["payload"]) if item else None

    def list(self, kind):
        from boto3.dynamodb.conditions import Key
        result = []
        kwargs = {"KeyConditionExpression": Key("kind").eq(kind)}
        while True:
            page = self.table.query(**kwargs)
            result.extend(json.loads(i["payload"]) for i in page["Items"])
            if "LastEvaluatedKey" not in page:
                return result
            kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def make_store():
    table = os.getenv("FROSTGUARD_TABLE")
    return DynamoStore(table) if table else MemoryStore()


store = make_store()
