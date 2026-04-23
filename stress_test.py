import socket
import json
import threading
import sys


def send_json(sock, data):
    message = json.dumps(data) + "\n"
    sock.sendall(message.encode("utf-8"))


def recv_json(sock_file):
    line = sock_file.readline()
    if not line:
        return None
    return json.loads(line.strip())


results = []
results_lock = threading.Lock()


def worker(server_ip, port, passenger_name, flight_id, seat_no):
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.connect((server_ip, port))
        sock_file = sock.makefile("r", encoding="utf-8")

        send_json(sock, {
            "action": "BOOK",
            "flight_id": flight_id,
            "seat_no": seat_no,
            "passenger": passenger_name
        })
        resp = recv_json(sock_file)

        with results_lock:
            results.append((passenger_name, resp))

        sock_file.close()
        sock.close()

    except Exception as e:
        with results_lock:
            results.append((passenger_name, {"ok": False, "message": str(e)}))


def main():
    if len(sys.argv) != 6:
        print("Usage: python3 stress_test.py <SERVER_IP> <PORT> <FLIGHT_ID> <SEAT_NO> <NUM_CLIENTS>")
        sys.exit(1)

    server_ip = sys.argv[1]
    port = int(sys.argv[2])
    flight_id = sys.argv[3]
    seat_no = sys.argv[4]
    num_clients = int(sys.argv[5])

    threads = []

    print(f"\nStarting stress test: {num_clients} concurrent clients trying to book {flight_id} seat {seat_no}\n")

    for i in range(num_clients):
        passenger_name = f"User{i+1}"
        t = threading.Thread(target=worker, args=(server_ip, port, passenger_name, flight_id, seat_no))
        threads.append(t)
        t.start()

    for t in threads:
        t.join()

    success_count = 0
    fail_count = 0

    for passenger, resp in results:
        status = "SUCCESS" if resp.get("ok") else "FAIL"
        print(f"{passenger:10s} -> {status} -> {resp.get('message')}")
        if resp.get("ok"):
            success_count += 1
        else:
            fail_count += 1

    print("\nSummary:")
    print(f"  Successful bookings: {success_count}")
    print(f"  Failed bookings:     {fail_count}")
    print("  Expected result: only 1 success, others fail.")
    print()


if __name__ == "__main__":
    main()
