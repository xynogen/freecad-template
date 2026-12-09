"""The assembly: which parts sit where. Parts not listed here are still built, checked and exported on their own."""

from component import Placed
from helper.dims import Vec3
from parts.socket_screw import SocketScrew

ASSEMBLY: tuple[Placed, ...] = (Placed(SocketScrew, Vec3(0, 0, 0)),)
