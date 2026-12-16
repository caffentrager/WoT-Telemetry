# coding: utf-8
"""Publish current client-visible vehicle states."""
import json
import math
import time
import BigWorld
import Math
from debug_utils import LOG_NOTE, LOG_CURRENT_EXCEPTION

PATH = '__SNAPSHOT_PATH__'
hooks = []
timer = None
generation = 0
warned = set()


def report(key):
    if key not in warned:
        warned.add(key)
        LOG_NOTE('[Telemetry] ' + key)
        LOG_CURRENT_EXCEPTION()


def number(value):
    value = float(value)
    if not math.isinf(value) and not math.isnan(value):
        return round(value, 3)


def sample():
    p = BigWorld.player()
    if not p or not getattr(p, 'playerVehicleID', 0):
        return 'waiting', None
    if p.isObserver():
        return 'observer', None
    v = BigWorld.entity(p.playerVehicleID)
    if v is None or v.id != p.playerVehicleID or not v.isStarted:
        return 'waiting', None
    if not v.isAlive():
        return 'inactive', None
    own = read_vehicle(v)
    others = []
    for vid, info in p.arena.vehicles.items():
        try:
            if vid == v.id or not p.team or not info.get('team'):
                continue
            other = BigWorld.entity(vid)
            if other is None or other.id != vid or not other.isStarted or other.isHidden or not other.isAlive():
                continue
            item = read_vehicle(other)
            item.update(id=int(vid), side='ally' if info['team']==p.team else 'enemy',
                        distance_m=number((other.position-v.position).length))
            others.append(item)
        except Exception:
            report('vehicle skipped')
    return 'battle', own, others


def angle(obj, attr, matrix=None):
    try:
        if matrix:
            obj = Math.Matrix(getattr(obj, matrix))
        return number(math.degrees(getattr(obj, attr)))
    except Exception:
        return None


def body_pose(v):
    for owner, name in ((getattr(v, 'filter', None), 'bodyMatrix'), (v, 'matrix')):
        try:
            m = Math.Matrix(getattr(owner, name))
            axes = []
            for i in range(3):
                axis = m.applyToAxis(i)
                axis.normalise()
                axes.append([number(axis.x), number(axis.y), number(axis.z)])
            return m, axes, name
        except Exception:
            continue
    return v, None, 'entity'


def muzzle_positions(v, appearance):
    try:
        model = appearance.compoundModel
        gun = getattr(getattr(v, 'typeDescriptor', None), 'gun', None)
        guns = getattr(gun, 'multiGun', None)
        names = [g.gunFire for g in guns] if guns else ['HP_gunFire']
    except Exception:
        return [], []
    result, directions = [], []
    for name in names:
        point = direction = None
        try:
            node = model.node(name)
            if node is not None and not getattr(node, 'isDangling', False):
                m = Math.Matrix(node)
                pos = m.translation
                coords = [number(pos.x), number(pos.y), number(pos.z)]
                if None not in coords:
                    point = coords
                    axis = m.applyToAxis(2)
                    axis.normalise()
                    direction = [number(axis.x), number(axis.y), number(axis.z)]
        except Exception:
            pass
        result.append(point)
        directions.append(direction)
    return result, directions


def read_vehicle(v):
    appearance = getattr(v, 'appearance', None)
    pos = v.position
    speed = getattr(getattr(v, 'speedInfo', None), 'value', None)
    title = getattr(getattr(v, 'typeDescriptor', None), 'shortUserString', '') or ''
    if isinstance(title, str):
        title = title.decode('utf8', 'replace')
    body, axes, source = body_pose(v)
    points, directions = muzzle_positions(v, appearance)
    turret = angle(appearance, 'yaw', 'turretMatrix')
    pitch = angle(appearance, 'pitch', 'gunMatrix')
    if turret is None or pitch is None:
        try:
            yaw0, pitch0 = v.getServerGunAngles()
            if turret is None:
                turret = number(math.degrees(yaw0))
            if pitch is None:
                pitch = number(math.degrees(pitch0))
        except Exception:
            pass
    return dict(pitch_deg=angle(body, 'pitch'), roll_deg=angle(body, 'roll'),
                body_axes=axes, body_source=source, muzzle_directions=directions,
                turret_yaw_deg=turret,
                gun_pitch_deg=pitch,
                muzzle_positions=points,
                position=[number(pos.x), number(pos.y), number(pos.z)],
                speed_kmh=number(speed[0] * 3.6) if speed is not None else None,
                name=title[:64], yaw_deg=number(math.degrees(body.yaw)), hp=int(v.health))


last_pose = None
battle_key = None


def map_info():
    try:
        arena = BigWorld.player().arena.arenaType
        name = arena.geometryName
    except Exception:
        return None, None
    try:
        lo, hi = arena.boundingBox
        return name, [number(lo[0]), number(lo[1]), number(hi[0]), number(hi[1])]
    except Exception:
        return name, None


def publish(state, vehicle=None, others=None):
    try:
        name, bounds = map_info() if state == 'battle' else (None, None)
        payload = json.dumps(dict(schema=3, map_name=name, map_bounds=bounds,
                                  battle_key=battle_key, mod_version='0.4.0', timestamp=time.time(), state=state,
                                  vehicle=vehicle, others=others or []), allow_nan=False)
        global last_pose
        if state == 'battle':
            last_pose = payload
        elif last_pose and state in ('idle', 'offline'):
            with open(PATH + '.last-battle.json', 'wb') as saved:
                saved.write(last_pose)
            last_pose = None
        with open(PATH, 'wb') as output:
            output.write(payload)
    except Exception:
        report('snapshot write failed')


def tick(token):
    global timer
    if token != generation or not hooks:
        return
    timer = None
    try:
        publish(*sample())
    except Exception:
        report('sample failed')
        publish('unavailable')
    if token == generation and hooks:
        timer = BigWorld.callback(0.2, lambda: tick(token))


def reset():
    global generation, timer
    generation += 1
    if timer is not None:
        old, timer = timer, None
        try:
            BigWorld.cancelCallback(old)
        except Exception:
            report('cancel failed')


def hook(cls, name, entering):
    original = getattr(cls, name)
    def wrapper(*args, **kwargs):
        global battle_key
        if not entering and entry in hooks:
            reset()
            publish('idle')
        result = original(*args, **kwargs)
        if entering and entry in hooks:
            try:
                reset()
                battle_key = str(int(time.time() * 1000))
                warned.clear()
                tick(generation)
            except Exception:
                report('start failed')
        return result
    entry = (cls, name, original, wrapper, name in cls.__dict__)
    setattr(cls, name, wrapper)
    hooks.append(entry)


def init():
    if hooks:
        return
    try:
        from Avatar import PlayerAvatar
        hook(PlayerAvatar, '_PlayerAvatar__startGUI', True)
        hook(PlayerAvatar, '_PlayerAvatar__destroyGUI', False)
        publish('idle')
        LOG_NOTE('[Telemetry] loaded 0.4.0')
    except Exception:
        report('init failed')
        fini()


def fini():
    reset()
    publish('offline')
    while hooks:
        cls, name, original, wrapper, local = hooks.pop()
        current = getattr(cls, name, None)
        if getattr(current, 'im_func', current) is wrapper:
            if local:
                setattr(cls, name, getattr(original, 'im_func', original))
            else:
                delattr(cls, name)
