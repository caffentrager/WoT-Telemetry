"""Local read-only MCP stdio server. Run with the repository Python 3 runtime."""
from pathlib import Path
import json
import math
import sys
import time

FILE = Path(__file__).resolve().parents[1] / '.wot-local/telemetry/latest.json'
VERSIONS = ('2025-11-25', '2025-06-18', '2025-03-26', '2024-11-05')
TOOL = dict(name='get_status', description='Own and client-visible vehicles. Position is x,y,z in game meters. No controls.',
            inputSchema=dict(type='object', properties={}, additionalProperties=False),
            annotations=dict(readOnlyHint=True, destructiveHint=False, openWorldHint=False))


def finite(v):
    return type(v) in (int, float) and math.isfinite(v)


def vehicle(row):
    pos = row['position']
    if not isinstance(pos, list) or len(pos)!=3 or not all(map(finite,pos)):
        raise ValueError
    if not finite(row['hp']) or not finite(row['yaw_deg']):
        raise ValueError
    if row['speed_kmh'] is not None and not finite(row['speed_kmh']):
        raise ValueError
    name = row.get('name','')
    if not isinstance(name,str):
        raise ValueError
    optional = {k: row.get(k) if finite(row.get(k)) else None
                for k in ('pitch_deg','roll_deg','turret_yaw_deg','gun_pitch_deg')}
    for key in ('muzzle_positions', 'muzzle_directions', 'body_axes'):
        points = row.get(key)
        optional[key] = [
            p if isinstance(p,list) and len(p)==3 and all(map(finite,p)) else None
            for p in (points if isinstance(points,list) else [])]
    if row.get('body_source') in ('entity','bodyMatrix','matrix'):
        optional['body_source'] = row['body_source']
    return dict(position=pos,hp=row['hp'],speed_kmh=row['speed_kmh'],
                yaw_deg=row['yaw_deg'],name=name[:64], **optional)


def snapshot(path=None):
    path = path or FILE
    for attempt in range(3):
        try:
            with path.open('rb') as f:
                data = json.loads(f.read(131072))
            stamp = data['timestamp']
            if data['schema'] not in (1,2,3) or not finite(stamp):
                raise ValueError
            age = time.time() - stamp
            if age < -0.25 or age > 2:
                return dict(state='stale', vehicle=None, others=[])
            state = data['state']
            if state not in ('waiting','observer','inactive','battle','unavailable','idle','offline'):
                raise ValueError
            result = dict(state=state, age_ms=max(0, round(age*1000)), vehicle=None, others=[])
            for key in ('map_name', 'battle_key', 'mod_version'):
                value = data.get(key)
                if isinstance(value, str) and len(value) <= 128:
                    result[key] = value
            bounds = data.get('map_bounds')
            if isinstance(bounds, list) and len(bounds)==4 and all(map(finite,bounds)):
                result['map_bounds'] = bounds
            if state == 'battle':
                result['vehicle'] = vehicle(data['vehicle'])
                for row in data.get('others', []):
                    try:
                        if row['side'] not in ('ally','enemy') or type(row['id']) is not int:
                            continue
                        if not finite(row['distance_m']) or row['distance_m'] < 0:
                            continue
                        result['others'].append(dict(vehicle(row), side=row['side'],
                            id=row['id'], distance_m=row['distance_m']))
                    except (ValueError, TypeError, KeyError, OverflowError):
                        continue
                result['others'].sort(key=lambda item:item['distance_m'])
            return result
        except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError):
            if attempt < 2:
                time.sleep(0.01)
    return dict(state='unavailable', vehicle=None, others=[])


def handle(req):
    if not isinstance(req, dict) or req.get('jsonrpc') != '2.0' or not isinstance(req.get('method'), str):
        return dict(id=None, error=dict(code=-32600, message='Invalid request'))
    if 'id' not in req:
        return
    method = req['method']
    params = req.get('params', {})
    reply = dict(id=req['id'])
    if not isinstance(params, dict):
        reply['error'] = dict(code=-32602, message='Invalid parameters')
    elif method == 'initialize':
        version = params.get('protocolVersion')
        reply['result'] = dict(protocolVersion=version if version in VERSIONS else VERSIONS[0],
                               capabilities=dict(tools={}), serverInfo=dict(name='wot-status', version='0.2.0'))
    elif method == 'ping':
        reply['result'] = {}
    elif method == 'tools/list':
        reply['result'] = dict(tools=[TOOL])
    elif method == 'tools/call':
        if params.get('name') != TOOL['name'] or params.get('arguments', {}) != {}:
            reply['error'] = dict(code=-32602, message='Only get_status with no arguments is supported')
        else:
            reply['result'] = dict(content=[dict(type='text', text=json.dumps(snapshot()))])
    else:
        reply['error'] = dict(code=-32601, message='Unknown method')
    return reply


if __name__ == '__main__':
    if sys.argv[1:] == ['--status']:
        print(json.dumps(snapshot(), indent=2))
    else:
        for line in sys.stdin.buffer:
            try:
                reply = handle(json.loads(line))
            except (ValueError, RecursionError):
                reply = dict(id=None, error=dict(code=-32700, message='Parse error'))
            if reply is not None:
                print(json.dumps(dict(reply, jsonrpc='2.0')), flush=True)
