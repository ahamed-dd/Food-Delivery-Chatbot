from flask import Flask, jsonify, request
import mysql.connector
import generic_helper
from decimal import Decimal

app = Flask(__name__)

def get_db_connection():
    conn = mysql.connector.connect(
        host="localhost",
        user= "root",
        password= "Ahamed@@122",
        database= "pandeyji_eatery"
    )

    return conn

inprogress_order = {}


def track_order(request, session_id):
    order_id = request.get("queryResult", {}).get("parameters", {}).get("number")
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT status from order_tracking WHERE order_id=%s", (order_id,))
        row = cursor.fetchone()
        cursor.close()
        conn.close()
    except Exception as e:
        return jsonify({"fulfillmentText":f"Database Error: {str(e)}"})
    if row:
        status = row[0]
        response_text = f"Your order {int(order_id)} is currently {status}"
    else:
        response_text = f"No order found with id {order_id}"

    return response_text


def add_order(request, session_id):
    food_item = request.get("queryResult", {}).get("parameters", {}).get("food-item")
    qty = request.get("queryResult", {}).get("parameters", {}).get("number")

    if len(food_item) != len(qty):
        response_text = "Please Enter the Quantities Clearly"
    else:
        new_food_dict = dict(zip(food_item, qty))
        if session_id in inprogress_order:
            current_food_dict = inprogress_order[session_id]
            current_food_dict.update(new_food_dict)
            inprogress_order[session_id] = current_food_dict
        else:
            inprogress_order[session_id] = new_food_dict
        output_st = generic_helper.convert_to_string(inprogress_order[session_id])
        response_text = f"Currently you have {output_st}"
        return response_text

def complete_order(request, session_id):
    if session_id not in inprogress_order:
        response_text = "I have trouble finding your order, please input the food items again."
    else:
        order = inprogress_order[session_id]
        order_id = save_to_db(order)
        
        if order_id == -1:
            response_text = "Sorry I couldn't process your order due to backend error."
        else:
            order_total = get_total_order_price(order_id)
            response_text = f"Successfully placed your order, Here is ur order id {order_id}, here is ur total {order_total} RS"
        del inprogress_order[session_id]
        return response_text

def save_to_db(order):
    next_order_id = get_next_order_id()
    if next_order_id == -1:
        print("❌ Failed to get next order id")
        return -1
    for food_item, qty in order.items():
        success =insert_order_item(
            food_item,
            qty,
            next_order_id
        )
        if not success:
            print(f"❌ Failed to insert {food_item} (qty={qty}) into DB")
            return -1
        
    insert_order_tracking(next_order_id, "in Progress")
    return next_order_id
        

def get_next_order_id():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT MAX(order_id) FROM orders")
        result = cursor.fetchone()[0]
        cursor.close()
        conn.close()

        if result is None:
            return 1
        return result + 1
    except Exception as e:
        print(f"DB Error in get_next_order_id: {e}")
        return -1
    
def insert_order_item(food_item, quantity, order_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # get item_id from food_items table
        cursor.execute("SELECT item_id, price FROM food_items WHERE name=%s", (food_item,))
        row = cursor.fetchone()
        if not row:
            print(f"Food item {food_item} not found in DB")
            return False
        item_id, price = row
        total_price = price * Decimal(str(quantity))

        # insert into orders
        cursor.execute(
            "INSERT INTO orders (order_id, item_id, quantity, total_price) VALUES (%s, %s, %s, %s)",
            (order_id, item_id, quantity, total_price)  # total_price handled later by your MySQL function
        )

        conn.commit()
        cursor.close()
        conn.close()
        return True
    except Exception as e:
        print(f"DB Error in insert_order_item: {e}")
        return False

def get_total_order_price(order_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        query = "SELECT SUM(total_price) FROM orders WHERE order_id=%s"
        cursor.execute(query, (order_id,))
        result = cursor.fetchone()[0]

        cursor.close()
        conn.close()

        return float(result) if result else 0
    except Exception as e:
        print(f"DB Error in get_total_order_price: {e}")
        return 0
    
def insert_order_tracking(order_id, status):
    conn = get_db_connection()
    cursor = conn.cursor()

    query = "INSERT into order_tracking (order_id, status) VALUES (%s, %s)"
    cursor.execute(query, (order_id, status))
    
    conn.commit()
    cursor.close()
    conn.close()

def remove_order(request, session_id):
    current_order = inprogress_order[session_id]
    food_item = request.get("queryResult", {}).get("parameters", {}).get("food-item")
    removed_list = []
    not_there = []
    for item in food_item:
        if item in current_order:
            del current_order[item]
            removed_list.append(item)
        else:
            not_there.append(item)

    if len(removed_list) > 0:
        response_text = f"Successfully removed {" ".join(removed_list)} from your order"
    
    if len(not_there) > 0:
        response_text = f"Successfully removed {" ".join(not_there)} from your order"

    return response_text



    
intent_handler = {
    "track.order -context:ongoing-tracking": track_order,
    "add.order - context:ongoing-order": add_order,
    "complete.order -context:ongoing-order": complete_order,
    "remove.order -context:ongoing-order": remove_order
}


@app.route("/", methods=["POST"])
def webhook():
    req = request.get_json(silent=True, force=True)
    
    intent = req.get("queryResult", {}).get("intent", {}).get("displayName", "")
    output_contexts = req.get("queryResult", {}).get("outputContexts")
    session_id = generic_helper.extract_session(output_contexts[0]["name"])
    handler = intent_handler.get(intent)

    if handler:
        response_text = handler(req, session_id)
    else:
        response_text = "I didn’t understand that."

    return jsonify({"fulfillmentText":response_text})
        





if __name__ == "__main__":
    app.run(port=5000, debug=True)



