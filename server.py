import socket
import threading
import json
import os
import tempfile
from datetime import datetime

HOST = "0.0.0.0"
PORT = 5000
DB_FILE = "flights_db.json"

state_lock = threading.RLock()


def log(message):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{now}] {message}")


def create_default_db():
    return {
        "flights": {
            "AI101": {
                "route": "Chennai -> Delhi",
                "seats": {
                    "1A": None, "1B": None, "1C": None,
                    "2A": None, "2B": None, "2C": None,
                    "3A": None, "3B": None, "3C": None
                }
            },
            "AI202": {
                "route": "Bengaluru -> Mumbai",
                "seats": {
                    "1A": None, "1B": None, "1C": None,
                    "2A": None, "2B": None, "2C": None,
                    "3A": None, "3B": None, "3C": None
                }
            },
            "AI303": {
                "route": "Hyderabad -> Kolkata",
                "seats": {
                    "1A": None, "1B": None, "1C": None,
                    "2A": None, "2B": None, "2C": None,
                    "3A": None, "3B": None, "3C": None
                }
            }
        }
    }


def load_db():
    with state_lock:
        if not os.path.exists(DB_FILE):
            db = create_default_db()
            save_db(db)
            return db

        try:
            with open(DB_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            log("Database file corrupted or unreadable. Recreating fresh database.")
            db = create_default_db()
            save_db(db)
            return db


def save_db(db):
    with state_lock:
        fd, temp_path = tempfile.mkstemp(prefix="flights_", suffix=".json", dir=".")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as tmp:
                json.dump(db, tmp, indent=4)
            os.replace(temp_path, DB_FILE)
        finally:
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except OSError:
                    pass


db = load_db()


def send_json(conn, data):
    message = json.dumps(data) + "\n"
    conn.sendall(message.encode("utf-8"))


def recv_json(conn_file):
    line = conn_file.readline()
    if not line:
        return None
    return json.loads(line.strip())


def list_flights():
    with state_lock:
        result = []
        for flight_id, info in db["flights"].items():
            total = len(info["seats"])
            booked = sum(1 for v in info["seats"].values() if v is not None)
            available = total - booked
            result.append({
                "flight_id": flight_id,
                "route": info["route"],
                "total_seats": total,
                "available_seats": available,
                "booked_seats": booked
            })
        return result


def view_seats(flight_id):
    with state_lock:
        flights = db["flights"]
        if flight_id not in flights:
            return {"ok": False, "message": "Invalid flight ID"}

        seats = flights[flight_id]["seats"]
        return {
            "ok": True,
            "flight_id": flight_id,
            "route": flights[flight_id]["route"],
            "seats": seats
        }


def book_seat(flight_id, seat_no, passenger):
    with state_lock:
        flights = db["flights"]

        if flight_id not in flights:
            return {"ok": False, "message": "Invalid flight ID"}

        seats = flights[flight_id]["seats"]

        if seat_no not in seats:
            return {"ok": False, "message": "Invalid seat number"}

        # Critical section begins:
        # check + update happen atomically under the same lock
        if seats[seat_no] is None:
            seats[seat_no] = passenger
            save_db(db)
            log(f"BOOK SUCCESS: {passenger} booked {flight_id} seat {seat_no}")
            return {
                "ok": True,
                "message": f"Seat {seat_no} booked successfully on {flight_id}",
                "flight_id": flight_id,
                "seat_no": seat_no,
                "passenger": passenger
            }
        else:
            log(f"BOOK FAIL: {passenger} tried {flight_id} seat {seat_no}, already booked by {seats[seat_no]}")
            return {
                "ok": False,
                "message": f"Seat {seat_no} is already booked by {seats[seat_no]}",
                "flight_id": flight_id,
                "seat_no": seat_no
            }


def cancel_seat(flight_id, seat_no, passenger):
    with state_lock:
        flights = db["flights"]

        if flight_id not in flights:
            return {"ok": False, "message": "Invalid flight ID"}

        seats = flights[flight_id]["seats"]

        if seat_no not in seats:
            return {"ok": False, "message": "Invalid seat number"}

        if seats[seat_no] is None:
            return {"ok": False, "message": f"Seat {seat_no} is not booked"}

        if seats[seat_no] != passenger:
            return {
                "ok": False,
                "message": f"Seat {seat_no} is booked by {seats[seat_no]}, not by {passenger}"
            }

        seats[seat_no] = None
        save_db(db)
        log(f"CANCEL SUCCESS: {passenger} cancelled {flight_id} seat {seat_no}")
        return {
            "ok": True,
            "message": f"Seat {seat_no} cancelled successfully on {flight_id}",
            "flight_id": flight_id,
            "seat_no": seat_no
        }


def my_bookings(passenger):
    with state_lock:
        result = []
        for flight_id, info in db["flights"].items():
            for seat_no, booked_by in info["seats"].items():
                if booked_by == passenger:
                    result.append({
                        "flight_id": flight_id,
                        "route": info["route"],
                        "seat_no": seat_no
                    })
        return {
            "ok": True,
            "passenger": passenger,
            "bookings": result
        }


def system_status():
    with state_lock:
        flights_summary = []
        total_booked = 0
        total_available = 0

        for flight_id, info in db["flights"].items():
            booked = sum(1 for v in info["seats"].values() if v is not None)
            available = sum(1 for v in info["seats"].values() if v is None)
            total_booked += booked
            total_available += available

            flights_summary.append({
                "flight_id": flight_id,
                "route": info["route"],
                "booked": booked,
                "available": available
            })

        return {
            "ok": True,
            "total_flights": len(db["flights"]),
            "total_booked_seats": total_booked,
            "total_available_seats": total_available,
            "flights": flights_summary
        }


def handle_request(request):
    action = request.get("action", "").upper()

    if action == "PING":
        return {"ok": True, "message": "Server is alive"}

    elif action == "LIST_FLIGHTS":
        return {"ok": True, "flights": list_flights()}

    elif action == "VIEW_SEATS":
        flight_id = request.get("flight_id")
        return view_seats(flight_id)

    elif action == "BOOK":
        flight_id = request.get("flight_id")
        seat_no = request.get("seat_no")
        passenger = request.get("passenger")

        if not flight_id or not seat_no or not passenger:
            return {"ok": False, "message": "Missing flight_id, seat_no, or passenger"}

        return book_seat(flight_id, seat_no, passenger)

    elif action == "CANCEL":
        flight_id = request.get("flight_id")
        seat_no = request.get("seat_no")
        passenger = request.get("passenger")

        if not flight_id or not seat_no or not passenger:
            return {"ok": False, "message": "Missing flight_id, seat_no, or passenger"}

        return cancel_seat(flight_id, seat_no, passenger)

    elif action == "MY_BOOKINGS":
        passenger = request.get("passenger")
        if not passenger:
            return {"ok": False, "message": "Missing passenger"}
        return my_bookings(passenger)

    elif action == "STATUS":
        return system_status()

    else:
        return {"ok": False, "message": f"Unknown action: {action}"}


def client_thread(conn, addr):
    log(f"Client connected: {addr}")
    conn_file = conn.makefile("r", encoding="utf-8")

    try:
        while True:
            request = recv_json(conn_file)
            if request is None:
                log(f"Client disconnected: {addr}")
                break

            response = handle_request(request)
            send_json(conn, response)

    except json.JSONDecodeError:
        send_json(conn, {"ok": False, "message": "Invalid JSON request"})
        log(f"Invalid JSON from client {addr}")
    except Exception as e:
        log(f"Error handling client {addr}: {e}")
    finally:
        try:
            conn_file.close()
        except Exception:
            pass
        conn.close()


def start_server():
    log(f"Starting Flight Reservation Server on {HOST}:{PORT}")

    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_sock.bind((HOST, PORT))
    server_sock.listen(50)

    log("Server is listening for incoming client connections...")

    try:
        while True:
            conn, addr = server_sock.accept()
            t = threading.Thread(target=client_thread, args=(conn, addr), daemon=True)
            t.start()
    except KeyboardInterrupt:
        log("Server shutting down...")
    finally:
        server_sock.close()


if __name__ == "__main__":
    start_server()

