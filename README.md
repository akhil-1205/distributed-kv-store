# Distributed Key-Value Store

A lightweight distributed key-value store built with Python, implementing **leader-based replication, automatic failover, and tunable consistency (eventual vs strong reads)** using REST APIs.

---

## Key Features

* **Leader–Follower Architecture** for coordinated writes
* **Asynchronous Replication** across nodes
* **Automatic Leader Election** on failure
* **Versioned Storage (Last-Write-Wins)** for conflict resolution
* **Tunable Consistency**

  * Eventual (low latency)
  * Strong (multi-node reconciliation + read repair)

---

## System Architecture

```text
Client → Leader → Followers
            ↓
       Replication
```

* **Leader**: Handles all write operations
* **Followers**: Maintain replicated state
* **Reads**: Served from any node with configurable consistency

---

## Installation

```bash
pip install -r requirements.txt
```

Dependencies include Flask and Requests 

---

## Running the Cluster

Start three nodes in separate terminals:

```bash
python node.py 5001
python node.py 5002
python node.py 5003
```

---

## API Usage

### Write (Leader Only)

```bash
curl -X POST http://localhost:5001/put \
-H "Content-Type: application/json" \
-d '{"key": "x", "value": "10"}'
```

---

### Read (Eventual Consistency)

```bash
curl "http://localhost:5002/get?key=x"
```

---

### Strong Read (Quorum-style)

```bash
curl "http://localhost:5002/get?key=x&consistency=strong"
```

* Queries multiple replicas
* Returns latest version
* Performs read repair

---

### Node Status

```bash
curl http://localhost:5001/status
```

---

### Dump Node State

```bash
curl http://localhost:5002/dump
```

---

### Manual Leader Promotion

```bash
curl -X POST http://localhost:5002/promote
```

---

## Failure Handling

Simulate leader failure:

```bash
CTRL + C
```

System behavior:

* Followers detect leader failure
* Election triggered automatically
* New leader selected (deterministic rule)
* Writes resume without manual intervention

---

## Core Concepts

### Replication

Leader propagates writes to all followers asynchronously.

### Last-Write-Wins (LWW)

Each value is timestamped; newer versions override older ones.

### Eventual Consistency

Fast reads with possible temporary staleness.

### Strong Consistency (Simulated)

Aggregates responses across nodes and selects the latest version.

### Read Repair

Outdated replicas are automatically updated during strong reads.

---

## Limitations

* In-memory storage (no persistence)
* Simplified leader election (not Raft)
* No quorum-based writes
* No strict ordering guarantees

---

## Future Improvements

* Quorum-based R/W tuning
* Persistent storage (WAL / snapshots)
* Raft consensus integration
* Multi-leader replication
* Anti-entropy synchronization

---

## Tech Stack

* Python
* Flask
* Requests

---

## Summary

This project demonstrates practical distributed systems fundamentals:

* Fault tolerance via leader election
* Data replication across nodes
* Trade-offs between consistency and latency
* Self-healing behavior under failures