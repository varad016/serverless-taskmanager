import json
import boto3
import os
from datetime import datetime

dynamodb = boto3.resource('dynamodb')
TABLE_NAME = os.environ["TABLE_NAME"]
table = dynamodb.Table(TABLE_NAME)


def validate_task(body, require_all=True):
    if require_all:
        return body.get("title") and body.get("description")
    return "title" in body or "description" in body


def lambda_handler(event, context):
    try:
        method = event["requestContext"]["http"]["method"]
        path_params = event.get("pathParameters") or {}
        task_id = path_params.get("id")

        # CREATE
        if method == "POST":
            body = json.loads(event.get("body", "{}"))

            if not validate_task(body):
                return {
                    "statusCode": 400,
                    "body": json.dumps({"error": "title and description are required"})
                }

            item = {
                "taskId": str(int(datetime.utcnow().timestamp() * 1000)),
                "title": body["title"],
                "description": body["description"],
                "createdAt": datetime.utcnow().isoformat()
            }

            table.put_item(Item=item)

            return {
                "statusCode": 201,
                "body": json.dumps(item)
            }

        # READ ALL
        if method == "GET" and not task_id:
            response = table.scan()
            return {
                "statusCode": 200,
                "body": json.dumps(response.get("Items", []))
            }

        # READ ONE
        if method == "GET" and task_id:
            response = table.get_item(Key={"taskId": task_id})
            item = response.get("Item")

            if not item:
                return {
                    "statusCode": 404,
                    "body": json.dumps({"error": "Task not found"})
                }

            return {
                "statusCode": 200,
                "body": json.dumps(item)
            }

        # UPDATE
        if method == "PUT" and task_id:
            body = json.loads(event.get("body", "{}"))

            if not validate_task(body, require_all=False):
                return {
                    "statusCode": 400,
                    "body": json.dumps({"error": "Nothing to update"})
                }

            update_expr = []
            expr_attr_values = {}
            expr_attr_names = {}

            if "title" in body:
                update_expr.append("#t = :t")
                expr_attr_names["#t"] = "title"
                expr_attr_values[":t"] = body["title"]

            if "description" in body:
                update_expr.append("#d = :d")
                expr_attr_names["#d"] = "description"
                expr_attr_values[":d"] = body["description"]

            table.update_item(
                Key={"taskId": task_id},
                UpdateExpression="SET " + ", ".join(update_expr),
                ExpressionAttributeNames=expr_attr_names,
                ExpressionAttributeValues=expr_attr_values,
                ConditionExpression="attribute_exists(taskId)"
            )

            return {
                "statusCode": 200,
                "body": json.dumps({
                    "success": True,
                    "message": "Task updated"
                })
            }

        # DELETE
        if method == "DELETE" and task_id:
            table.delete_item(
                Key={"taskId": task_id},
                ConditionExpression="attribute_exists(taskId)"
            )

            return {
                "statusCode": 200,
                "body": json.dumps({
                    "success": True,
                    "message": "Task deleted"
                })
            }

        return {
            "statusCode": 400,
            "body": json.dumps({"error": "Unsupported route"})
        }

    except Exception as e:
        print("ERROR:", str(e))
        return {
            "statusCode": 500,
            "body": json.dumps({"error": str(e)})
        }
