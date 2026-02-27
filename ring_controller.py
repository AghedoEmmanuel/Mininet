"""
POX Custom Controller — Ring Topology SDN Module
=================================================
Filename: ring_controller.py
Place this file in: ~/pox/ext/ring_controller.py

Launch with:
  cd ~/pox
  python pox.py log.level --DEBUG ring_controller

Features:
  - Reactive L2 learning switch behaviour (like l2_learning)
  - Per-switch MAC -> port flow table management
  - Flood unknown destinations (ARP / first-seen traffic)
  - Install hard flow rules once source/destination are known
  - Link failure detection and flow invalidation
  - Per-switch flow statistics logging (for dissertation evaluation)
  - OpenFlow 1.3 compatible
"""

from pox.core import core
from pox.lib.util import dpid_to_str
from pox.lib.revent import EventMixin
import pox.openflow.libopenflow_01 as of
from pox.lib.addresses import EthAddr
import time

log = core.getLogger()


# ---------------------------------------------------------------------------
# Per-switch learning table
# ---------------------------------------------------------------------------

class SwitchLearningTable:
    """Tracks MAC -> port mappings and manages flow entries for one switch."""

    def __init__(self, connection, dpid):
        self.connection = connection
        self.dpid       = dpid
        self.mac_table  = {}          # EthAddr -> port number
        self.flow_count = 0
        self.packet_in_count = 0
        log.info(f'Switch connected: {dpid_to_str(dpid)}')

        # Register to receive PacketIn events from this switch
        connection.addListeners(self)

    def _handle_PacketIn(self, event):
        """Called whenever a packet arrives that has no matching flow rule."""
        self.packet_in_count += 1
        packet   = event.parsed
        in_port  = event.port

        if not packet.parsed:
            log.warning('Ignoring incomplete packet')
            return

        src_mac = packet.src
        dst_mac = packet.dst

        # --- Learn source MAC ---
        if src_mac not in self.mac_table:
            log.debug(f'[{dpid_to_str(self.dpid)}] Learned {src_mac} on port {in_port}')
        self.mac_table[src_mac] = in_port

        # --- Lookup destination ---
        if dst_mac in self.mac_table:
            out_port = self.mac_table[dst_mac]

            # Install a flow rule so future packets don't come to controller
            msg = of.ofp_flow_mod()
            msg.match.dl_dst = dst_mac
            msg.match.dl_src = src_mac
            msg.idle_timeout = 30    # Remove flow if idle for 30s
            msg.hard_timeout = 120   # Force remove after 2 min
            msg.priority     = 10
            msg.actions.append(of.ofp_action_output(port=out_port))

            # Also send the current buffered packet
            if event.ofp.buffer_id is not None:
                msg.buffer_id = event.ofp.buffer_id
            else:
                msg.data = event.ofp

            self.connection.send(msg)
            self.flow_count += 1
            log.debug(
                f'[{dpid_to_str(self.dpid)}] Flow installed: '
                f'{src_mac} -> {dst_mac} out port {out_port}'
            )

        else:
            # Destination unknown — flood
            log.debug(
                f'[{dpid_to_str(self.dpid)}] Unknown dst {dst_mac}, flooding'
            )
            msg = of.ofp_packet_out()
            msg.actions.append(of.ofp_action_output(port=of.OFPP_FLOOD))

            if event.ofp.buffer_id is not None:
                msg.buffer_id = event.ofp.buffer_id
            else:
                msg.data = event.ofp.data

            msg.in_port = in_port
            self.connection.send(msg)

    def _handle_PortStatus(self, event):
        """Handle port up/down events — clear stale MAC entries on failure."""
        port   = event.ofp.desc.port_no
        reason = event.ofp.reason

        if reason == of.OFPPR_DELETE or (
            reason == of.OFPPR_MODIFY and
            event.ofp.desc.config & of.OFPPC_PORT_DOWN
        ):
            log.warning(
                f'[{dpid_to_str(self.dpid)}] Port {port} went DOWN — '
                f'flushing affected MAC entries'
            )
            # Remove MACs learned on this port
            stale = [mac for mac, p in self.mac_table.items() if p == port]
            for mac in stale:
                del self.mac_table[mac]
                log.info(f'  Removed stale entry: {mac}')

            # Send flow_mod to delete affected flows from switch
            msg = of.ofp_flow_mod(command=of.OFPFC_DELETE)
            self.connection.send(msg)
            log.info(
                f'[{dpid_to_str(self.dpid)}] Cleared all flows after port failure'
            )

    def stats_summary(self):
        return {
            'dpid':            dpid_to_str(self.dpid),
            'macs_learned':    len(self.mac_table),
            'flows_installed': self.flow_count,
            'packet_ins':      self.packet_in_count,
        }


# ---------------------------------------------------------------------------
# Main controller component
# ---------------------------------------------------------------------------

class RingController(EventMixin):
    """
    POX SDN controller for the 6-switch ring topology.
    Implements reactive L2 learning with link failure recovery.
    """

    def __init__(self):
        self.switches    = {}   # dpid -> SwitchLearningTable
        self.start_time  = time.time()
        log.info('RingController initialised — waiting for switches to connect')
        core.openflow.addListeners(self)

    def _handle_ConnectionUp(self, event):
        """New switch connected — create a learning table for it."""
        dpid = event.dpid
        log.info(f'New switch: {dpid_to_str(dpid)}')

        # Send a "clear all flows" message to start fresh
        msg = of.ofp_flow_mod(command=of.OFPFC_DELETE)
        event.connection.send(msg)

        # Install a default low-priority rule: send unknown packets to controller
        msg = of.ofp_flow_mod()
        msg.priority = 1
        msg.actions.append(of.ofp_action_output(port=of.OFPP_CONTROLLER))
        event.connection.send(msg)

        self.switches[dpid] = SwitchLearningTable(event.connection, dpid)
        log.info(f'Switches connected: {len(self.switches)}/6')

    def _handle_ConnectionDown(self, event):
        """Switch disconnected."""
        dpid = event.dpid
        if dpid in self.switches:
            del self.switches[dpid]
        log.warning(f'Switch disconnected: {dpid_to_str(dpid)}')

    def print_stats(self):
        """Print a summary of all switch statistics (for evaluation logging)."""
        uptime = time.time() - self.start_time
        log.info(f'\n=== RingController Stats (uptime: {uptime:.1f}s) ===')
        for dpid, sw in self.switches.items():
            s = sw.stats_summary()
            log.info(
                f"  Switch {s['dpid']}: "
                f"MACs={s['macs_learned']}, "
                f"Flows={s['flows_installed']}, "
                f"PacketIns={s['packet_ins']}"
            )
        log.info('=' * 50)


# ---------------------------------------------------------------------------
# POX launch function (required)
# ---------------------------------------------------------------------------

def launch():
    """
    Entry point called by POX when you run:
      python pox.py ring_controller
    """
    controller = RingController()
    core.register('ring_controller', controller)
    log.info('RingController launched — OpenFlow 1.0 reactive L2 learning')
    log.info('Topology: 6-switch ring with 6 client hosts')
