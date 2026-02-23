#!/usr/bin/env python3

from mininet.net import Mininet
from mininet.node import Node, OVSSwitch
from mininet.link import TCLink
from mininet.cli import CLI
from mininet.log import setLogLevel, info
import subprocess


class LinuxRouter(Node):
    """A Node with IP forwarding enabled."""
    def config(self, **params):
        super().config(**params)
        self.cmd('sysctl -w net.ipv4.ip_forward=1')

    def terminate(self):
        self.cmd('sysctl -w net.ipv4.ip_forward=0')
        super().terminate()


def ip_flush(node, intf):
    node.cmd(f'ip addr flush dev {intf}')

def ip_add(node, cidr, intf):
    node.cmd(f'ip addr add {cidr} dev {intf}')

def link_up(node, intf):
    node.cmd(f'ip link set {intf} up')

def add_route(node, prefix, via):
    node.cmd(f'ip route replace {prefix} via {via}')

def export_topology_dot(net,filename='topology.dot'):

	switch_subnet = {
	     'net1':'10.0.12.0/24',
	     'net2':'10.0.23.0/24',
	     'net3':'10.0.34.0/24',
	     'net4':'10.0.45.0/24',
	     'net5':'10.0.56.0/24',
	     'net6':'10.0.61.0/24',
	}

def node_attrs(name: str) -> str:
        if name.startswith("r"):
            return 'shape=box, style="rounded,filled", fillcolor=lightblue'
        if name.startswith("net"):
            return 'shape=ellipse, style="filled", fillcolor=lightgray'
        return 'shape=oval'

    with open(filename, "w") as f:
        f.write("graph G {\n")
        f.write("  rankdir=LR;\n")
        f.write("  overlap=false;\n")
        f.write('  labelloc="t";\n')
        f.write('  label="Mininet Topology (6-Router Ring)";\n')
        f.write("  node [fontname=Helvetica];\n")
        f.write("  edge [fontname=Helvetica];\n\n")

        # Declare nodes
        all_nodes = [n.name for n in (net.hosts + net.switches)]
        for name in sorted(all_nodes):
            label = name
            if name in switch_subnet:
                label = f"{name}\\n{switch_subnet[name]}"
            f.write(f'  "{name}" [{node_attrs(name)}, label="{label}"];\n')

        f.write("\n")
        # Declare edges with interface labels
        for link in net.links:
            n1 = link.intf1.node.name
            n2 = link.intf2.node.name
            i1 = link.intf1.name
            i2 = link.intf2.name
            f.write(f'  "{n1}" -- "{n2}" [label="{i1} ↔ {i2}"];\n')

        f.write("}\n")

    # Convert DOT -> PNG (requires graphviz package)
    try:
        subprocess.run(["dot", "-Tpng", filename, "-o", "topology.png"], check=True)
        info("*** Exported topology.dot and topology.png\n")
    except Exception as e:
        info(f"*** Wrote {filename} but could not render PNG: {e}\n")
        info("*** You can run: dot -Tpng topology.dot -o topology.png\n")

def main():
    setLogLevel('info')

    # No controller needed for pure L3 routing; switches are just L2 transit segments
    net = Mininet(
        controller=None,
        switch=OVSSwitch,
        link=TCLink,
        autoSetMacs=True,
        autoStaticArp=True,
        build=False
    )

    info("*** Creating routers\n")
    r1 = net.addHost('r1', cls=LinuxRouter)
    r2 = net.addHost('r2', cls=LinuxRouter)
    r3 = net.addHost('r3', cls=LinuxRouter)
    r4 = net.addHost('r4', cls=LinuxRouter)
    r5 = net.addHost('r5', cls=LinuxRouter)
    r6 = net.addHost('r6', cls=LinuxRouter)

    info("*** Creating transit switches (net1..net6)\n")
    net1 = net.addSwitch('net1', cls=OVSSwitch, failMode='standalone')  # r1 <-> r2
    net2 = net.addSwitch('net2',cls=OVSSwitch, failMode='standalone')  # r2 <-> r3
    net3 = net.addSwitch('net3', cls=OVSSwitch, failMode='standalone')  # r3 <-> r4
    net4 = net.addSwitch('net4', cls=OVSSwitch, failMode='standalone')  # r4 <-> r5
    net5 = net.addSwitch('net5', cls=OVSSwitch, failMode='standalone')  # r5 <-> r6
    net6 = net.addSwitch('net6', cls=OVSSwitch, failMode='standalone')  # r6 <-> r1 (ring closure)

    info("*** Wiring ring/chain\n")
    # Important: link order determines interface numbers.
    # We'll wire in a predictable order:
    net.addLink(r1, net1)  # r1-eth0
    net.addLink(r2, net1)  # r2-eth0

    net.addLink(r2, net2)  # r2-eth1
    net.addLink(r3, net2)  # r3-eth0

    net.addLink(r3, net3)  # r3-eth1
    net.addLink(r4, net3)  # r4-eth0

    net.addLink(r4, net4)  # r4-eth1
    net.addLink(r5, net4)  # r5-eth0

    net.addLink(r5, net5)  # r5-eth1
    net.addLink(r6, net5)  # r6-eth0

    net.addLink(r6, net6)  # r6-eth1
    net.addLink(r1, net6)  # r1-eth1

    info("*** Building + starting network\n")
    net.build()
    net.start()

    try:
        info("*** Assigning IPs to router interfaces\n")

        # Flush first (avoids leftovers if you re-run without mn -c)
        for r in (r1, r2, r3, r4, r5, r6):
            for intf in r.intfNames():
                ip_flush(r, intf)
                link_up(r, intf)

        # Transit subnets:
        # net1 (r1-r2): 10.0.12.0/24
        ip_add(r1, '10.0.12.1/24', 'r1-eth0')
        ip_add(r2, '10.0.12.2/24', 'r2-eth0')

        # net2 (r2-r3): 10.0.23.0/24
        ip_add(r2, '10.0.23.2/24', 'r2-eth1')
        ip_add(r3, '10.0.23.3/24', 'r3-eth0')

        # net3 (r3-r4): 10.0.34.0/24
        ip_add(r3, '10.0.34.3/24', 'r3-eth1')
        ip_add(r4, '10.0.34.4/24', 'r4-eth0')

        # net4 (r4-r5): 10.0.45.0/24
        ip_add(r4, '10.0.45.4/24', 'r4-eth1')
        ip_add(r5, '10.0.45.5/24', 'r5-eth0')

        # net5 (r5-r6): 10.0.56.0/24
        ip_add(r5, '10.0.56.5/24', 'r5-eth1')
        ip_add(r6, '10.0.56.6/24', 'r6-eth0')

        # net6 (r6-r1): 10.0.61.0/24
        ip_add(r6, '10.0.61.6/24', 'r6-eth1')
        ip_add(r1, '10.0.61.1/24', 'r1-eth1')

        info("*** Adding static routes (so every router can reach every transit subnet)\n")

        # r1 directly has: 10.0.12.0/24, 10.0.61.0/24
        add_route(r1, '10.0.23.0/24', '10.0.12.2')
        add_route(r1, '10.0.34.0/24', '10.0.12.2')
        add_route(r1, '10.0.45.0/24', '10.0.12.2')
        add_route(r1, '10.0.56.0/24', '10.0.61.6')  # can also go via r2, but ring gives an alternate

        # r2 directly has: 10.0.12.0/24, 10.0.23.0/24
        add_route(r2, '10.0.34.0/24', '10.0.23.3')
        add_route(r2, '10.0.45.0/24', '10.0.23.3')
        add_route(r2, '10.0.56.0/24', '10.0.23.3')
        add_route(r2, '10.0.61.0/24', '10.0.12.1')  # reach r1/r6 side via r1

        # r3 directly has: 10.0.23.0/24, 10.0.34.0/24
        add_route(r3, '10.0.12.0/24', '10.0.23.2')
        add_route(r3, '10.0.45.0/24', '10.0.34.4')
        add_route(r3, '10.0.56.0/24', '10.0.34.4')
        add_route(r3, '10.0.61.0/24', '10.0.23.2')  # go “back” via r2->r1->r6

        # r4 directly has: 10.0.34.0/24, 10.0.45.0/24
        add_route(r4, '10.0.23.0/24', '10.0.34.3')
        add_route(r4, '10.0.12.0/24', '10.0.34.3')
        add_route(r4, '10.0.56.0/24', '10.0.45.5')
        add_route(r4, '10.0.61.0/24', '10.0.45.5')  # go forward via r5->r6

        # r5 directly has: 10.0.45.0/24, 10.0.56.0/24
        add_route(r5, '10.0.34.0/24', '10.0.45.4')
        add_route(r5, '10.0.23.0/24', '10.0.45.4')
        add_route(r5, '10.0.12.0/24', '10.0.56.6')  # can go via r6->r1
        add_route(r5, '10.0.61.0/24', '10.0.56.6')

        # r6 directly has: 10.0.56.0/24, 10.0.61.0/24
        add_route(r6, '10.0.45.0/24', '10.0.56.5')
        add_route(r6, '10.0.34.0/24', '10.0.56.5')
        add_route(r6, '10.0.23.0/24', '10.0.61.1')  # go via r1->r2->r3
        add_route(r6, '10.0.12.0/24', '10.0.61.1')

        info("\n*** Quick checks (you can re-run these in CLI)\n")
        info(r1.cmd('ip -br addr') + '\n')
        info(r1.cmd('ip route') + '\n')

        info("*** Dropping you into the Mininet CLI (it should NOT exit now)\n")
        CLI(net)

    finally:
        info("*** Stopping network\n")
        net.stop()


if __name__ == '__main__':
    main()
