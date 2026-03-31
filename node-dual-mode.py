from flask import Flask, request, jsonify
import sys
import threading
import time
import requests

port = int(sys.argv[1])

self_addr = f"http://localhost:{port}"

cluster = [
    "http://localhost:5001",
    "http://localhost:5002",
    "http://localhost:5003"
]

# initial leader (only for bootstrap)
leader_addr = "http://localhost:5001"

def is_leader():
    return self_addr == leader_addr

app = Flask(__name__)

store = {}

import time

@app.route('/put', methods=['POST'])
def put():
    data = request.json
    key = data['key']
    value = data['value']

    if not is_leader():
        return jsonify({"error": "not leader", "leader": leader_addr}), 403

    version = time.time()

    store[key] = {
        "value": value,
        "version": version
    }

    print(f"[LEADER] PUT {key}={value} v={version}")

    # replicate WITH version
    payload = {
        "key": key,
        "value": value,
        "version": version
    }

    for node in cluster:
        if node != self_addr:
            try:
                requests.post(f"{node}/replicate", json=payload, timeout=2)
            except:
                print(f"Failed to replicate to {node}")

    return jsonify({"status": "replicated", "version": version})

@app.route('/get', methods=['GET'])
def get():
    key = request.args.get('key')
    consistency = request.args.get('consistency', 'eventual')

    if not key:
        return jsonify({"error": "key required"}), 400

    if consistency == "eventual":
        if key in store:
            return jsonify(store[key])
        else:
            return jsonify({"error": "key not found"}), 404

    elif consistency == "strong":
        results = []

        # include self
        if key in store:
            results.append(store[key])

        # ask other nodes
        for node in cluster:
            if node != self_addr:
                try:
                    response = requests.get(
                        f"{node}/get?key={key}&consistency=eventual",
                        timeout=2
                    )
                    res = response.json()

                    if "value" in res and "version" in res:
                        results.append(res)

                except:
                    continue

        print(f"[{port}] STRONG READ {key} → {len(results)} nodes responded")

        if not results:
            return jsonify({"error": "key not found"}), 404

        # pick latest version
        latest = max(results, key=lambda x: x["version"])

        if key in store:
            if latest["version"] > store[key]["version"]:
                store[key] = latest
        else:
            store[key] = latest

        return jsonify({
            "value": latest["value"],
            "version": latest["version"],
            "mode": "strong",
            "nodes_contacted": len(results)
        })

@app.route('/replicate', methods=['POST'])
def replicate():
    data = request.json

    key = data['key']
    value = data['value']
    version = data['version']

    incoming = {
        "value": value,
        "version": version
    }

    # Apply only if newer
    if key not in store:
        store[key] = incoming
        print(f"[FOLLOWER] new key {key}={value} v={version}")

    else:
        current_version = store[key]["version"]

        if version > current_version:
            store[key] = incoming
            print(f"[FOLLOWER] updated {key}={value} v={version}")
        else:
            print(f"[FOLLOWER] ignored stale update for {key}")

    return jsonify({"status": "ok"})

@app.route('/promote', methods=['POST'])
def promote():
    global leader_addr

    leader_addr = self_addr  # becomes leader

    print(f"[INFO] I am the new LEADER: {self_addr}")

    # inform all other nodes
    for node in cluster:
        if node != self_addr:
            try:
                requests.post(
                    f"{node}/update_leader",
                    json={"leader": self_addr},
                    timeout=2
                )
            except:
                print(f"Failed to notify {node}")

    return jsonify({"status": "promoted"})

@app.route('/update_leader', methods=['POST'])
def update_leader():
    global leader_addr

    new_leader = request.json['leader']
    leader_addr = new_leader

    print(f"[INFO] Updated leader → {leader_addr}")

    return jsonify({"status": "ok"})

@app.route('/status', methods=['GET'])
def status():
    return jsonify({
        "self": self_addr,
        "leader": leader_addr,
        "role": "leader" if is_leader() else "follower"
    })

@app.route('/dump', methods=['GET'])
def dump():
    return jsonify(store)


## continuously checking if leader is alive
def check_leader():
    global leader_addr

    while True:
        if not is_leader():
            try:
                requests.get(f"{leader_addr}/status", timeout=2)
            except:
                print("[WARNING] Leader is down!")

                trigger_election()

        time.sleep(2)

def trigger_election():
    global leader_addr

    alive_nodes = []

    for node in cluster:
        try:
            requests.get(f"{node}/status", timeout=2)
            alive_nodes.append(node)
        except:
            continue

    if not alive_nodes:
        return

    # simple rule: smallest address wins
    new_leader = sorted(alive_nodes)[0]

    print(f"[ELECTION] New leader should be {new_leader}")

    # if I am the new leader → promote myself
    if self_addr == new_leader:
        promote_self(new_leader)

def promote_self(new_leader):
    global leader_addr

    leader_addr = new_leader

    print(f"[INFO] I became leader: {self_addr}")

    # notify others
    for node in cluster:
        if node != self_addr:
            try:
                requests.post(
                    f"{node}/update_leader",
                    json={"leader": self_addr},
                    timeout=2
                )
            except:
                pass


if __name__ == '__main__':
    threading.Thread(target=check_leader, daemon=True).start()
    app.run(port=port, threaded=True, debug=False)