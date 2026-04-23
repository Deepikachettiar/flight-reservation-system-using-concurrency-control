import socket
import json
import sys


def send_json(sock, data):
    message = json.dumps(data) + "\n"
    sock.sendall(message.encode("utf-8"))


def recv_json(sock_file):
    line = sock_file.readline()
    if not line:
        return None
    return json.loads(line.strip())


def print_help():
    print("\nAvailable commands:")
    print("  help")
    print("  flights")
    print("  seats <FLIGHT_ID>")
    print("  book <FLIGHT_ID> <SEAT_NO>")
    print("  cancel <FLIGHT_ID> <SEAT_NO>")
    print("  mine")
    print("  status")
    print("  ping")
    print("  quit\n")


def pretty_print_response(resp):
    if resp is None:
        print("Disconnected from server.")
        return

    if "message" in resp:
        print(resp["message"])

    if "flights" in resp:
        print("\nFlights:")
        for f in resp["flights"]:
            print(
                f"  {f['flight_id']} | {f['route']} | "
                f"Available: {f.get('available_seats', f.get('available'))} | "
                f"Booked: {f.get('booked_seats', f.get('booked'))}"
            )
        print()

    if "seats" in resp:
        print(f"\nSeats for {resp['flight_id']} ({resp['route']}):")
        for seat_no, booked_by in sorted(resp["seats"].items()):
            status = "AVAILABLE" if booked_by is None else f"BOOKED by {booked_by}"
            print(f"  {seat_no}: {status}")
        print()

    if "bookings" in resp:
        print(f"\nBookings for {resp['passenger']}:")
        if not resp["bookings"]:
            print("  No bookings found.")
        else:
            for b in resp["bookings"]:
                print(f"  {b['flight_id']} | {b['route']} | Seat {b['seat_no']}")
        print()

    if "total_flights" in resp:
        print("\nSystem Status:")
        print(f"  Total flights: {resp['total_flights']}")
        print(f"  Total booked seats: {resp['total_booked_seats']}")
        print(f"  Total available seats: {resp['total_available_seats']}")
        print()


def main():
    if len(sys.argv) != 4:
        print("Usage: python3 client.py <SERVER_IP> <PORT> <YOUR_NAME>")
        sys.exit(1)

    server_ip = sys.argv[1]
    port = int(sys.argv[2])
    passenger = sys.argv[3]

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.connect((server_ip, port))
    sock_file = sock.makefile("r", encoding="utf-8")

    print(f"\nConnected to flight reservation server as: {passenger}")
    print_help()

    try:
        while True:
            cmd = input(f"{passenger}> ").strip()
            if not cmd:
                continue

            parts = cmd.split()
            action = parts[0].lower()

            if action == "help":
                print_help()

            elif action == "flights":
                send_json(sock, {"action": "LIST_FLIGHTS"})
                pretty_print_response(recv_json(sock_file))

            elif action == "seats":
                if len(parts) != 2:
                    print("Usage: seats <FLIGHT_ID>")
                    continue
                send_json(sock, {"action": "VIEW_SEATS", "flight_id": parts[1]})
                pretty_print_response(recv_json(sock_file))

            elif action == "book":
                if len(parts) != 3:
                    print("Usage: book <FLIGHT_ID> <SEAT_NO>")
                    continue
                send_json(sock, {
                    "action": "BOOK",
                    "flight_id": parts[1],
                    "seat_no": parts[2],
                    "passenger": passenger
                })
                pretty_print_response(recv_json(sock_file))

            elif action == "cancel":
                if len(parts) != 3:
                    print("Usage: cancel <FLIGHT_ID> <SEAT_NO>")
                    continue
                send_json(sock, {
                    "action": "CANCEL",
                    "flight_id": parts[1],
                    "seat_no": parts[2],
                    "passenger": passenger
                })
                pretty_print_response(recv_json(sock_file))

            elif action == "mine":
                send_json(sock, {"action": "MY_BOOKINGS", "passenger": passenger})
                pretty_print_response(recv_json(sock_file))

            elif action == "status":
                send_json(sock, {"action": "STATUS"})
                pretty_print_response(recv_json(sock_file))

            elif action == "ping":
                send_json(sock, {"action": "PING"})
                pretty_print_response(recv_json(sock_file))

            elif action == "quit":
                print("Closing client.")
                break

            else:
                print("Unknown command. Type 'help'.")

    except KeyboardInterrupt:
        print("\nClient terminated.")
    finally:
        try:
            sock_file.close()
        except Exception:
            pass
        sock.close()


if __name__ == "__main__":
    main()
