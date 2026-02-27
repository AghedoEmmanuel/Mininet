# SDN Ring Topology — Mininet + POX Controller

> Dissertation project comparing **Software Defined Networking (SDN)** using Mininet + POX against **traditional routing** using Cisco IOSv in EVE-NG.

---

## Overview

This project implements a **6-switch ring topology** in Mininet controlled by a custom POX SDN controller. It forms one half of a network performance evaluation — the other half being an equivalent topology built in EVE-NG using Cisco IOSv with OSPF.

The core research question is:

> *How does SDN-controlled networking (Mininet + POX) compare against traditional distributed routing (Cisco IOSv + OSPF) in terms of latency, throughput, and convergence time?*

---

## Topology

```
        [h1]              [h6]
          |                 |
        [net1] ─────── [net6]
          |                 |
        [net2]           [net5]
          |                 |
        [net3] ─────── [net4]
          |                 |
        [h2]  ...      [h5]
```

- **6 OpenFlow switches** (net1–net6) forming a ring
- **6 client hosts** (h1–h6), one attached per switch
- **POX RemoteController** managing all forwarding decisions centrally
- **OpenFlow 1.3** protocol between switches and controller

### IP Addressing

| Segment | Subnet | Hosts |
|---|---|---|
| net1 | 10.0.11.0/24 | h1 = 10.0.11.2 |
| net2 | 10.0.12.0/24 | h2 = 10.0.12.2 |
| net3 | 10.0.13.0/24 | h3 = 10.0.13.2 |
| net4 | 10.0.14.0/24 | h4 = 10.0.14.2 |
| net5 | 10.0.15.0/24 | h5 = 10.0.15.2 |
| net6 | 10.0.16.0/24 | h6 = 10.0.16.2 |

---

## Repository Structure

```
├── mininet_pox_topology.py   # Mininet network topology
├── ring_controller.py        # Custom POX SDN controller module
├── dissertation_with_clients.py  # Original static routing version (no POX)
└── README.md
```

---

## Requirements

### System
- Ubuntu 20.04 / 22.04
- Python 3.8+
- 4GB RAM minimum (16GB recommended)

### Dependencies
```bash
# Mininet
sudo apt install mininet

# Open vSwitch
sudo apt install openvswitch-switch

# POX Controller
git clone https://github.com/noxrepo/pox.git ~/pox

# Graphviz (for topology export)
sudo apt install graphviz
```

---

## How to Run

### Step 1 — Install POX controller module

```bash
cp ring_controller.py ~/pox/ext/
```

### Step 2 — Start POX (Terminal 1)

```bash
cd ~/pox
python pox.py log.level --DEBUG ring_controller
```

Wait until you see:
```
INFO:ring_controller:RingController initialised — waiting for switches to connect
```

### Step 3 — Start Mininet (Terminal 2)

```bash
sudo python3 mininet_pox_topology.py
```

You should see all 6 switches connect to POX and the Mininet CLI appear.

### Step 4 — Test connectivity

```bash
# Inside Mininet CLI:
mininet> h1 ping h6
mininet> h1 ping 10.0.16.2

# Throughput test
mininet> h6 iperf -s &
mininet> h1 iperf -c 10.0.16.2 -t 30

# View POX flow rules installed on a switch
mininet> sh ovs-ofctl dump-flows net1

# Simulate link failure
mininet> link net1 net2 down
mininet> link net1 net2 up
```

### Step 5 — Clean up

```bash
# In Mininet terminal:
mininet> exit
sudo mn -c

# In POX terminal:
Ctrl + C
```

> ⚠️ Always run `sudo mn -c` after stopping Mininet to clear virtual interfaces.

---

## POX Controller — How it Works

The `ring_controller.py` module implements **reactive L2 learning**:

1. When a packet arrives with no matching flow rule, it is sent to POX (PacketIn)
2. POX records the source MAC and which port it came from
3. If the destination MAC is known, POX installs a **flow rule** on the switch
4. Future packets matching that rule are forwarded directly — no controller involvement
5. If the destination is unknown, the packet is **flooded** to all ports
6. On link failure, POX detects the port going down and **flushes stale flow entries**

```
Host sends packet
      │
      ▼
 Switch has flow rule? ──Yes──► Forward directly (fast path)
      │
      No
      │
      ▼
 Send to POX (PacketIn)
      │
      ▼
 POX learns src MAC + port
      │
      ▼
 Dst MAC known? ──Yes──► Install flow rule + forward
      │
      No
      │
      ▼
 Flood to all ports
```

---

## Evaluation Metrics

These tests are run on both Mininet+POX and EVE-NG (Cisco IOSv) for comparison:

| Test | Command | Metric |
|---|---|---|
| Latency | `ping -c 100` | Average RTT (ms) |
| Throughput | `iperf -t 30` | Mbps |
| Packet loss | `ping -f -c 1000` | % lost |
| Convergence | Link down → first successful ping | Time (ms) |
| Flow setup time | First ping RTT vs subsequent | ms difference |

---

## EVE-NG Comparison

The equivalent topology in EVE-NG uses:
- **Cisco IOSv 15.6(2)T** — 6 router instances
- **OSPF Area 0** — dynamic routing replacing POX's centralised control
- Same IP addressing scheme
- Same iperf/ping test methodology

| Feature | Mininet + POX | EVE-NG + Cisco IOSv |
|---|---|---|
| Control plane | Centralised (POX) | Distributed (OSPF per router) |
| Forwarding | OpenFlow flow rules | Cisco CEF / FIB |
| Failure recovery | POX flushes flows | OSPF reconvergence |
| Configuration | Python code | IOS CLI |
| Protocol | OpenFlow 1.3 | OSPF (RFC 2328) |

---

## Emmanuel Odianose Aghedo

**Dissertation Project**
Teesside University 
MSc CyberSecurity 

---

## License

This project is for academic research purposes.