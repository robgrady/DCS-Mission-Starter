"""Coordinate metadata shared by chart and mission inspection."""
from functools import lru_cache
from .resolver import load_json


def projection(terrain):
    return vars(terrain.projection_parameters).copy()


@lru_cache(maxsize=1)
def _runways():
    return load_json("airfield_references")


def runway_references(key, field):
    return _runways().get(key, {}).get(str(field), [])


@lru_cache(maxsize=1200)
def street_frame(key, north, east):
    """Local ground-to-tile Jacobian. For contextual display near a field only."""
    import math
    from .map_bounds import _frame
    _, transform = _frame(key)

    def web(x, y):
        lat, lon = transform.transform(x, y, direction='INVERSE')
        return (lon+180)/360, (1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2

    u,v = web(north,east)
    a,c = web(north,east+100)
    b,d = web(north-100,east)
    return [east,-north,u,v,(a-u)/100,(b-u)/100,(c-v)/100,(d-v)/100]
