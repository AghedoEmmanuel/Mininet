📡 Mininet 6-Router Ring Topology (Dissertation Project)
Overview

This project implements a six-router ring topology using Mininet as part of a network emulation benchmarking dissertation.

The topology consists of:

6 Linux routers (r1 – r6)

6 Open vSwitch transit switches (net1 – net6)

Static IP addressing

Static routing between all subnets

Automatic Graphviz topology export (topology.dot + topology.png)

This emulated topology is used to evaluate:

Routing behaviour

Latency and reachability

Static vs dynamic routing complexity

Network scalability considerations

Comparison with EVE-NG and physical environments

🧱 Topology Architecture

The routers are connected in a ring:

r1 -- net1 -- r2 -- net2 -- r3 -- net3 -- r4 -- net4 -- r5 -- net5 -- r6
  \____________________________________________________________________/
                                net6

Each transit switch represents a /24 subnet:

Switch	Subnet
net1	10.0.12.0/24
net2	10.0.23.0/24
net3	10.0.34.0/24
net4	10.0.45.0/24
net5	10.0.56.0/24
net6	10.0.61.0/24

Routers use static routes to ensure full network reachability.

⚙️ Requirements

Ubuntu 20.04 (recommended)

Mininet

Open vSwitch

Python 3

Graphviz

Install Graphviz:

sudo apt update
sudo apt install -y graphviz

Clean Mininet before running:

sudo mn -c
🚀 Running the Topology

Run the script:

sudo python3 dissertation.py

When started:

The network is built

IP addresses are assigned

Static routes are configured

A topology diagram is generated:

topology.dot

topology.png

The Mininet CLI opens

🧪 Testing Connectivity

Inside the Mininet CLI:

r1 ping -c 2 10.0.23.3
r1 ping -c 2 10.0.56.6
r6 ping -c 2 10.0.12.2

Check routing tables:

r1 ip route
r3 ip route

Exit CLI:

exit
📊 Topology Export

The script automatically generates:

topology.dot

topology.png

You can manually regenerate the PNG using:

dot -Tpng topology.dot -o topology.png
🎓 Dissertation Context

This implementation supports a benchmarking study comparing:

Mininet (software emulation)

EVE-NG (virtualised network emulation)

Physical networking hardware

Hybrid configurations

The topology is intentionally configured with static routing to demonstrate:

Route scalability limitations

Configuration complexity

Fault tolerance characteristics in ring architectures

Future work may extend this to OSPF-based dynamic routing for comparison.

📂 Project Structure
.
├── dissertation.py
├── topology.dot
├── topology.png
└── README.md
👩🏽‍💻 Author

Emmanuel Aghedo
MSc Cybersecurity
Teesside University