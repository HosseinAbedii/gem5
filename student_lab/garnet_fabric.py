"""Classroom Garnet network topologies for gem5 configuration scripts."""

from m5.objects import (
    GarnetExtLink,
    GarnetIntLink,
    GarnetNetwork,
    GarnetNetworkInterface,
    GarnetRouter,
    NetworkBridge,
)


class ClassroomGarnetNetwork(GarnetNetwork):
    """Build a Garnet crossbar or a bidirectional one-dimensional line."""

    def __init__(self, ruby_system, topology="crossbar", link_cycles=1):
        if topology not in ("crossbar", "line"):
            raise ValueError("topology must be 'crossbar' or 'line'")
        if (
            isinstance(link_cycles, bool)
            or not isinstance(link_cycles, int)
            or link_cycles <= 0
        ):
            raise ValueError("link_cycles must be a positive integer")

        # GarnetNetwork.ni_flit_size is expressed in bytes. Sixteen bytes is
        # the default 128-bit link width used by gem5's Garnet configuration.
        super().__init__(
            ruby_system=ruby_system,
            topology=topology,
            routers=[],
            ext_links=[],
            int_links=[],
            netifs=[],
        )
        self._classroom_topology = topology
        self._classroom_link_cycles = link_cycles
        self.ni_flit_size = 16
        self.routing_algorithm = 0  # weight-based table routing
        self.num_rows = 0

    def connectControllers(self, controllers):
        """Create routers, links, and interfaces for the supplied endpoints."""
        controllers = list(controllers)
        if not controllers:
            raise ValueError("controllers must contain at least one endpoint")
        if self.routers or self.ext_links or self.int_links or self.netifs:
            raise RuntimeError("connectControllers may only be called once")

        endpoint_count = len(controllers)
        router_count = 1 if self._classroom_topology == "crossbar" else endpoint_count
        routers = [
            GarnetRouter(router_id=i, latency=1) for i in range(router_count)
        ]

        ext_links = []
        for endpoint_id, controller in enumerate(controllers):
            router_id = (
                0 if self._classroom_topology == "crossbar" else endpoint_id
            )
            ext_links.append(
                GarnetExtLink(
                    link_id=endpoint_id,
                    ext_node=controller,
                    int_node=routers[router_id],
                    latency=self._classroom_link_cycles,
                    weight=1,
                )
            )

        int_links = []
        if self._classroom_topology == "line":
            # GarnetIntLink is unidirectional: each direction needs its own
            # forward flit link (with a reverse credit link).
            for left_router in range(endpoint_count - 1):
                right_router = left_router + 1
                first_link_id = endpoint_count + 2 * left_router
                int_links.append(
                    GarnetIntLink(
                        link_id=first_link_id,
                        src_node=routers[left_router],
                        dst_node=routers[right_router],
                        src_outport="East",
                        dst_inport="West",
                        latency=self._classroom_link_cycles,
                        weight=1,
                    )
                )
                int_links.append(
                    GarnetIntLink(
                        link_id=first_link_id + 1,
                        src_node=routers[right_router],
                        dst_node=routers[left_router],
                        src_outport="West",
                        dst_inport="East",
                        latency=self._classroom_link_cycles,
                        weight=1,
                    )
                )

        # Assign vectors before building bridges so all child parameters have
        # their GarnetNetwork parent and can inherit the flit width.
        self.routers = routers
        self.ext_links = ext_links
        self.int_links = int_links
        self.netifs = [
            GarnetNetworkInterface(id=i) for i in range(endpoint_count)
        ]

        self._initialize_bridges()

    def _initialize_bridges(self):
        """Match gem5's Network.init_network bridge wiring."""
        for link in self.int_links:
            link.src_net_bridge = NetworkBridge(
                link=link.network_link,
                vtype="OBJECT_LINK",
                width=link.src_node.width,
            )
            link.src_cred_bridge = NetworkBridge(
                link=link.credit_link,
                vtype="LINK_OBJECT",
                width=link.src_node.width,
            )
            link.dst_net_bridge = NetworkBridge(
                link=link.network_link,
                vtype="LINK_OBJECT",
                width=link.dst_node.width,
            )
            link.dst_cred_bridge = NetworkBridge(
                link=link.credit_link,
                vtype="OBJECT_LINK",
                width=link.dst_node.width,
            )

        for link in self.ext_links:
            link.ext_net_bridge = [
                NetworkBridge(
                    link=link.network_links[0],
                    vtype="OBJECT_LINK",
                    width=link.width,
                ),
                NetworkBridge(
                    link=link.network_links[1],
                    vtype="LINK_OBJECT",
                    width=link.width,
                ),
            ]
            link.ext_cred_bridge = [
                NetworkBridge(
                    link=link.credit_links[0],
                    vtype="LINK_OBJECT",
                    width=link.width,
                ),
                NetworkBridge(
                    link=link.credit_links[1],
                    vtype="OBJECT_LINK",
                    width=link.width,
                ),
            ]
            link.int_net_bridge = [
                NetworkBridge(
                    link=link.network_links[0],
                    vtype="LINK_OBJECT",
                    width=link.int_node.width,
                ),
                NetworkBridge(
                    link=link.network_links[1],
                    vtype="OBJECT_LINK",
                    width=link.int_node.width,
                ),
            ]
            link.int_cred_bridge = [
                NetworkBridge(
                    link=link.credit_links[0],
                    vtype="OBJECT_LINK",
                    width=link.int_node.width,
                ),
                NetworkBridge(
                    link=link.credit_links[1],
                    vtype="LINK_OBJECT",
                    width=link.int_node.width,
                ),
            ]


__all__ = ["ClassroomGarnetNetwork"]
