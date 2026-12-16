"""Python 2.7 packaged collector + actual Python 3 stdio server."""
import sys,os,types,tempfile,shutil,json,time,subprocess
for n in ('BigWorld','Avatar','Math','debug_utils'):
    sys.modules[n]=types.ModuleType(n)
import BigWorld as b, Avatar, debug_utils
class Fake(object): pass
class PlayerAvatar(object):
    playerVehicleID=17
    observer=False
    def isObserver(self):return self.observer
    def __startGUI(self):return 3
    def __destroyGUI(self):return 4
Avatar.PlayerAvatar=PlayerAvatar
orig=PlayerAvatar._PlayerAvatar__startGUI.im_func
debug_utils.LOG_NOTE=lambda *args:None
def fail():raise
debug_utils.LOG_CURRENT_EXCEPTION=fail
p=PlayerAvatar()
v=Fake()
v.id=17;v.isStarted=True;v.alive=True;v.isAlive=lambda:v.alive
v.health=500;v.position=Fake();v.position.x=10;v.position.y=5;v.position.z=28
v.yaw=0;v.speedInfo=Fake();v.speedInfo.value=(-5,0)
import copy
class Point(object):
    def __sub__(self,other):
        o=Fake();o.length=abs(self.x-other.x);return o
v.position.__class__=Point
v.isHidden=False
p.team=1;p.arena=Fake();p.arena.vehicles={}
p.arena.arenaType=Fake()
p.arena.arenaType.geometryName='01_karelia'
p.arena.arenaType.boundingBox=((-500,-500),(500,500))
cars={17:v}
for i in range(18,50):
    c=cars[i]=copy.deepcopy(v)
    c.id=i;c.position.x=i
    p.arena.vehicles[i]=dict(team=1 if i==18 else 2)
cars[19].isHidden=True
cars[20].isStarted=False
cars[21].isAlive=lambda:False
cars[22].typeDescriptor=Fake()
cars[22].typeDescriptor.shortUserString='Demo'
import Math,math
Math.Matrix=lambda node:node
def axis(i):
    q=Fake();q.x,q.y,q.z=[(0,0,-1),(0,1,0),(1,0,0)][i]
    q.normalise=lambda:None
    return q
v.filter=Fake();v.filter.bodyMatrix=Fake()
v.filter.bodyMatrix.applyToAxis=axis
v.filter.bodyMatrix.yaw=math.pi/2
v.filter.bodyMatrix.roll=math.pi/6
v.filter.bodyMatrix.pitch=-math.pi/4
cars[23].getServerGunAngles=lambda:(math.pi/4,0)
class Model(object):
    def node(self,name):
        if name=='missing':return None
        node=Fake();node.translation=v.position;node.applyToAxis=lambda i:axis(i)
        return node
for car in (v,cars[18],cars[22]):
    car.roll=math.pi/6;car.pitch=-math.pi/4
    car.appearance=Fake();car.appearance.compoundModel=Model()
    car.appearance.turretMatrix=Fake();car.appearance.turretMatrix.yaw=math.pi/2
    car.appearance.gunMatrix=Fake();car.appearance.gunMatrix.pitch=0
    if not hasattr(car,'typeDescriptor'):car.typeDescriptor=Fake()
    car.typeDescriptor.gun=Fake()
first,second=Fake(),Fake()
first.gunFire='left';second.gunFire='missing'
cars[22].typeDescriptor.gun.multiGun=[first,second]
b.entity=cars.get
b.player=lambda:p
callbacks=[]
def schedule(dt,fn):
    assert dt==0.2
    callbacks.append(fn)
    return 0
b.callback=schedule
b.cancelCallback=lambda i:callbacks.pop()
sys.path.insert(0,os.path.normpath('dist/local.telemetry_0.4.0.wotmod/res/scripts/client/gui/mods'))
import mod_telemetry as m
root=tempfile.mkdtemp(dir='tools/.wot-local')
proc=None
try:
    os.makedirs(root+'/wot-mcp')
    os.makedirs(root+'/.wot-local/telemetry')
    shutil.copyfile('tools/wot-mcp/server.py',root+'/wot-mcp/server.py')
    m.PATH=root+'/.wot-local/telemetry/latest.json'
    proc=subprocess.Popen([os.environ.get('PYTHON3', 'python3'),'-IB',root+'/wot-mcp/server.py'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    def ask(method,**kwargs):
        proc.stdin.write(json.dumps(dict(jsonrpc='2.0',id=2,method=method,params=kwargs))+'\n')
        proc.stdin.flush()
        return json.loads(proc.stdout.readline())
    def status():
        return json.loads(ask('tools/call',name='get_status')['result']['content'][0]['text'])
    assert ask('initialize',protocolVersion='2025-03-26')['result']['protocolVersion']=='2025-03-26'
    proc.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
    assert [x['name'] for x in ask('tools/list')['result']['tools']]==['get_status']
    assert 'error' in ask('tools/call',name='move_forward')
    assert 'error' in ask('tools/call',name='get_status',arguments={'path':'other'})
    assert status()['state']=='unavailable'
    m.init();m.init()
    assert status()['state']=='idle'
    assert p._PlayerAvatar__startGUI()==3
    assert status()['vehicle']==dict(position=[10,5,28],speed_kmh=-18,hp=500,yaw_deg=90,body_axes=[[0,0,-1],[0,1,0],[1,0,0]],body_source="bodyMatrix",muzzle_directions=[[1,0,0]],name="",pitch_deg=-45,roll_deg=30,turret_yaw_deg=90,gun_pitch_deg=0,muzzle_positions=[[10,5,28]])
    assert status()['map_name']=='01_karelia' and status()['battle_key']
    assert status()['map_bounds']==[-500,-500,500,500]
    assert status()['mod_version']=='0.4.0'
    rows=status()['others']
    assert rows[0]['turret_yaw_deg']==90 and rows[1]['muzzle_positions']==[[10,5,28],None]
    assert rows[2]['turret_yaw_deg']==45
    assert rows[2]['pitch_deg'] is None and rows[2]['muzzle_positions']==[]
    assert len(rows)==29 and rows[0]['side']=='ally' and rows[1]['name']=='Demo'
    assert rows[1]['distance_m']==12 and rows[1]['side']=='enemy'
    cars[22].isHidden=True;callbacks.pop()()
    assert len(status()['others'])==28
    stale=callbacks[0]
    v.health=250;callbacks.pop()()
    assert status()['vehicle']['hp']==250
    p.observer=True;callbacks.pop()()
    assert not status()['others'] and status()['state']=='observer' and status()['vehicle'] is None
    p.observer=False;v.alive=False;callbacks.pop()()
    assert status()['state']=='inactive'
    assert p._PlayerAvatar__destroyGUI()==4
    assert json.load(open(m.PATH+".last-battle.json"))["vehicle"]["hp"]==250
    stale()
    assert not callbacks and status()['state']=='idle'
    m.fini()
    assert status()['state']=='offline' and PlayerAvatar._PlayerAvatar__startGUI.im_func is orig
    with open(m.PATH,'w') as f:json.dump(dict(schema=1,state='battle',timestamp=time.time()-5,vehicle={}),f)
    assert status()=={'state':'stale','vehicle':None,'others':[]}
    with open(m.PATH,'w') as f:f.write('{')
    assert status()['state']=='unavailable'
    print('PASS: package -> isolated snapshot -> MCP subprocess, lifecycle, read-only, invalid data')
finally:
    if proc:
        proc.stdin.close()
        proc.wait()
    shutil.rmtree(root)
