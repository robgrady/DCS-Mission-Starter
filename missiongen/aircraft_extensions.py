"""Aircraft released after the vendored PyDCS snapshot."""

from dcs import planes, task
from dcs.weapons_data import Weapons


# DCS 2.9.33.31054.1, F-104G plane database export.
# https://github.com/Quaggles/dcs-lua-datamine/blob/master/_G/db/Units/Planes/Plane/F-104G.lua
_AIR_TO_AIR = (Weapons.AIM_9B_Sidewinder_IR_AAM, Weapons.AIM_9J_Sidewinder_IR_AAM)
_GENERAL_PURPOSE = (
    Weapons.Mk_82___500lb_GP_Bomb_LD,
    Weapons.Mk_82_Snakeye___500lb_GP_Bomb_HD,
    Weapons.SAMP_250___250_kg_GP_Bomb_LD,
    Weapons.SAMP_250___250_kg_GP_Chute_Retarded_Bomb_HD,
)
_TIP_TANK_LEFT = {"clsid": "LEFT_TIP_TANK_F104", "name": "Left wingtip fuel tank"}
_TIP_TANK_RIGHT = {"clsid": "RIGHT_TIP_TANK_F104", "name": "Right wingtip fuel tank"}
_UNDERWING_TANK = {"clsid": "PYLON_TANK_F104", "name": "Underwing fuel tank"}


def _station(number, stores):
    return type(f"Pylon{number}", (), {
        f"Store{index}": (number, store)
        for index, store in enumerate(stores, 1)
    })


class F_104G(planes.PlaneType):
    id = "F-104G"
    flyable = True
    store_source = "DCS 2.9.33.31054.1 F-104G aircraft database export"
    livery_name = id
    height = 4.5
    width = 6.69
    length = 16.66
    fuel_max = 2709
    max_speed = 2134.8
    chaff_charge_size = 1
    flare_charge_size = 2
    charge_total = 60
    category = "Interceptor"
    tacan = True
    radio_frequency = 127.5
    radio_bands_mhz = ((225.0, 399.95), (242.0, 244.0))

    # The TR-3 is limited to 242–244 MHz. Keep its factory preset channels.
    mission_radio_ids = (1,)
    panel_radio = {
        1: {"channels": dict(enumerate((
            225, 226, 227, 229.5, 230, 232, 235, 237, 240, 245.5, 247, 250,
            251, 255, 257, 261, 262, 263, 267, 270, 272, 275, 276, 280, 281, 283, 285,
        ), 1))},
        2: {"channels": {1: 242, 2: 244}},
    }

    # Conventional ramp/runway/air starts use the seven normal stations.
    # Keep the dedicated ZELL attachment out of the generic loadout composer.
    Pylon1 = _station(1, (*_AIR_TO_AIR, _TIP_TANK_LEFT))
    Pylon2 = _station(2, (*_AIR_TO_AIR, *_GENERAL_PURPOSE, _UNDERWING_TANK))
    Pylon3 = _station(3, _AIR_TO_AIR)
    Pylon4 = _station(4, _GENERAL_PURPOSE)
    Pylon5 = _station(5, _AIR_TO_AIR)
    Pylon6 = _station(6, (*_AIR_TO_AIR, *_GENERAL_PURPOSE, _UNDERWING_TANK))
    Pylon7 = _station(7, (*_AIR_TO_AIR, _TIP_TANK_RIGHT))
    pylons = {1, 2, 3, 4, 5, 6, 7}

    tasks = [task.GroundAttack, task.RunwayAttack, task.PinpointStrike,
             task.CAS, task.AFAC, task.CAP, task.Escort, task.FighterSweep,
             task.Intercept]
    task_default = task.CAP


AIRCRAFT = (F_104G,)


def install():
    """Expose the aircraft through PyDCS's resolver and mission decoder."""
    for extension in AIRCRAFT:
        aircraft = planes.plane_map.setdefault(extension.id, extension)
        if not hasattr(planes, extension.__name__):
            setattr(planes, extension.__name__, aircraft)
