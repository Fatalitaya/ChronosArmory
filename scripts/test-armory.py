"""Run the AutoJS acceptance suite. Usage: python scripts/test-armory.py [--offline]."""
import argparse
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from contextlib import ExitStack, contextmanager

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "scripts/autojs"
SERVER = (JS / "gameplay.js").read_text()
CLIENT = (JS / "client.js").read_text()
WEAPONS = ["NULL", "ANTARES", "MOON_MARROW", "DRAGONSPINE_BREAKER", "BIG_APPLE",
           "EVERNIGHT_STAR", "CYANFROST_VIOLETVOLT"]


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait(read, predicate=bool, seconds=8):
    deadline = time.monotonic() + seconds
    while True:
        value = read()
        if predicate(value):
            return value
        if time.monotonic() >= deadline:
            raise AssertionError(f"Timed out after {seconds}s, last observation {value!r}")
        time.sleep(.075)


class Instance:
    def __init__(self, port, token):
        self.port = port
        self.token = token

    def eval(self, code, side="client"):
        request = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
            "name": "eval_js", "arguments": {"side": side, "code": code, "timeout_ms": 60000}}}
        headers = {"Authorization": "Bearer " + self.token, "Content-Type": "application/json"}
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/mcp", json.dumps(request).encode(), headers)
        with urllib.request.urlopen(req, timeout=65) as response:
            result = json.load(response)
        body = json.loads(result["result"]["content"][0]["text"])
        if not body.get("ok"):
            raise RuntimeError(body.get("message") or body.get("error") or str(body)[:900])
        return json.loads(body["value"])

    def client(self, expr):
        return self.eval(CLIENT + "\nJSON.stringify((" + expr + "))")

    def server(self, weapon, expr):
        return self.eval("var weapon=" + json.dumps(weapon) + ";\n" + SERVER +
                         "\nJSON.stringify((" + expr + "))", "server")


@contextmanager
def launch(folder, user, offline):
    port, token = free_port(), secrets.token_urlsafe(24)
    instance = Instance(port, token)
    folder.mkdir()
    (folder / "config").mkdir()
    (folder / "config/autojs.json").write_text(json.dumps({
        "port": port, "bindAddress": "127.0.0.1", "token": token, "logEval": False}))
    wrapper = ROOT / ("gradlew.bat" if os.name == "nt" else "gradlew")
    args = [str(wrapper), "runClient", "--console=plain", f"-PgameplayRun={folder}", f"-PgameplayUser={user}"]
    if offline:
        args.append("--offline")
    with (folder / "gradle.log").open("w", encoding="utf-8") as log:
        proc = subprocess.Popen(args, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                                env={**os.environ, "AUTOJS_PORT": str(port)},
                                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        def ready():
            if proc.poll() is not None:
                raise RuntimeError(f"Client exited ({proc.returncode}), see {folder}/gradle.log")
            try:
                return instance.eval("JSON.stringify(true)")
            except OSError:
                return False
        try:
            wait(ready, seconds=180)
            yield instance
        finally:
            if proc.poll() is None:
                try:
                    instance.client("(mc.stop(), true)")
                except (OSError, RuntimeError):
                    pass
                try:
                    proc.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    proc.terminate()


class Suite:
    def __init__(self, host):
        self.host = host
        self.arena = 0
        self.weapon = WEAPONS[0]

    def read(self, expr):
        return self.host.server(self.weapon, expr)

    def until(self, expr):
        try:
            return wait(lambda: self.read(expr))
        except AssertionError as error:
            raise AssertionError(expr) from error

    def ticks(self, count):
        start = self.read("level.getGameTime()")
        self.until(f"level.getGameTime() >= {start + count}")

    def setup(self, weapon):
        self.weapon = weapon
        self.arena += 1
        self.read(f"prepare({self.arena})")
        self.until("grants() === 2 && p.onGround()")
        wait(lambda: self.host.client("mc.player !== null && mc.screen === null && "
                                     "String(mc.player.getMainHandItem().getDescriptionId()) === " +
                                     json.dumps("item.chronos_armory." + weapon.lower())))

    def target(self, distance=2, health=1000):
        return "entity(" + json.dumps(self.read(f"spawn({distance},{health})")) + ")"

    def key(self, ultimate=False, hold=3):
        if ultimate:
            self.host.client('key("ultimate",true)')
            return
        self.host.client('key("skill",true)')
        try:
            self.ticks(hold)
        finally:
            self.host.client('key("skill",false)')
        self.ticks(2)

    def presses(self, weapon, ultimate):
        self.setup(weapon)
        self.host.client("inspectWeapon(" + json.dumps(weapon) + ")")
        z = self.target()
        if ultimate:
            self.read("runtime.addCharge(p,type,type.charge), true")
        self.key(ultimate, hold=22 if weapon == "EVERNIGHT_STAR" else 3)
        self.until(f"skillOutcome({z},{json.dumps(ultimate)})")
        if weapon == "CYANFROST_VIOLETVOLT" and not ultimate:
            pos = self.read("p.getZ()")
            self.key()
            self.until(f"p.getZ() > {pos + 4}")
        self.until("charge()===0" if ultimate else "cd()>0")

    def natural_charge(self):
        self.setup("MOON_MARROW")
        self.key()
        self.until("charge()===200")
        self.key(True)
        self.ticks(5)
        self.until("charge()===200")
        self.key()
        self.ticks(5)
        self.until("charge()===200 && cd()>0")
        # Wait for the real 15-second cooldown, with no cooldown or charge writes.
        wait(lambda: self.read("cd()===0 && p.onGround()"), seconds=30)
        self.key()
        self.until("charge()===type.charge")
        self.key(True)
        self.until("charge()===0")

    def daylight(self):
        self.setup("MOON_MARROW")
        self.read("level.setDayTime(1000), true")
        self.key()
        self.ticks(5)
        self.until("charge()===0 && cd()===0 && p.onGround()")
        self.read("level.setDayTime(18000), true")
        self.key()
        self.until("charge()===200")

    def offhand(self):
        self.setup("EVERNIGHT_STAR")
        self.read('equip(p,slot.MAINHAND,null), equip(p,slot.OFFHAND,weapon), true')
        z = self.target()
        self.until(f"{z}.getHealth() < 1000")
        self.until("charge()===0")

    def melee(self):
        self.setup("NULL")
        z = self.target(2, 15)
        target_id = self.read(f"{z}.getId()")
        wait(lambda: self.host.client(f"mc.level.getEntity({target_id})!==null"))
        for _ in range(4):
            self.host.client(f"(mc.gameMode.attack(mc.player,mc.level.getEntity({target_id})),true)")
            self.ticks(12)
            if self.read(f"!{z} || !{z}.isAlive()"):
                break
        self.until(f"(!{z} || !{z}.isAlive()) && charge()>0")

    def party(self):
        self.setup("BIG_APPLE")
        ally = 'server.getPlayerList().getPlayerByName("ArmoryAlly")'
        self.read(f"team({ally})")
        self.key()
        self.until(f'effects.has({ally},"core_guard")')
        self.read("runtime.addCharge(p,type,type.charge),true")
        self.key(True)
        self.until(f'runtime.charge({ally},arm("Weapon").CYANFROST_VIOLETVOLT)===200')

    def black_flame(self):
        self.setup("ANTARES")
        z = self.target()
        self.read(f"hit({z},80)")
        self.until(f'effects.has({z},"black_flame")')
        hp = self.read(f"{z}.getHealth()")
        self.until(f"{z}.getHealth() < {hp}")
        self.key()
        self.until(f'{z}.getHealth() < {hp - 35} && effects.has({z},"rewind_slow")')
        self.read(f"{z}.setHealth(4), hit({z},1)")
        self.until(f'!{z}.isAlive() && effects.has(p,"formless")')

    def moon_growth(self):
        self.setup("MOON_MARROW")
        z = self.target(2, 100)
        self.read(f"p.setHealth(12),hit({z},3),hit({z},3),hit({z},3)")
        self.until(f'effects.level({z},"vulnerable")===3 && p.getHealth()>=15')
        self.read(f'{z}.setHealth(1),runtime.addCharge(p,type,type.charge),true')
        self.key(True)
        self.until('Math.abs(growth()-0.1)<0.0001 && nativeLevel(p,"regeneration")>=0')

    def dragon_hunt(self):
        self.setup("DRAGONSPINE_BREAKER")
        for count in (10, 10, 10, 10, 9):
            if self.read(f"hunt({count})") != 0:
                raise AssertionError("Growth before kill 50")
        self.read("hunt(1)")
        self.until('Math.abs(growth()-0.1)<0.0001 && effects.has(p,"hunt_armor")')
        targets = [self.target(3) for _ in range(5)]
        self.key()
        self.until("cd()===0 && " + " && ".join(f'effects.level({z},"armor_break")===4' for z in targets))

    def apple_food(self):
        self.setup("BIG_APPLE")
        self.read('p.setGameMode(cls("net.minecraft.world.level.GameType").SURVIVAL),eatApple()')
        self.until('!p.isUsingItem() && p.getOffhandItem().isEmpty()')
        ids = ["speed", "haste", "strength", "jump_boost", "regeneration", "resistance",
               "slowness", "mining_fatigue", "weakness"]
        levels = self.read(json.dumps(ids) + ".map(function(id){return nativeLevel(p,id);})")
        if sum(i >= 0 for i in levels) != 5 or sum(i >= 0 for i in levels[:6]) < 3:
            raise AssertionError(f"Unexpected apple effects {levels}")

    def apple_survival(self):
        self.setup("BIG_APPLE")
        z = self.target()
        self.read('p.setGameMode(cls("net.minecraft.world.level.GameType").SURVIVAL),p.setHealth(20),true')
        self.until('effects.has(p,"apple_guard")')
        self.ticks(21)
        self.read(f'p.hurt(p.damageSources().mobAttack({z}),18)')
        self.until('effects.has(p,"immune") && !combat.world(p).shields().snapshot(p.getUUID()).isEmpty()')

    def frost(self):
        self.setup("CYANFROST_VIOLETVOLT")
        self.until('p.getAbsorptionAmount()>=p.getMaxHealth()*0.2')
        z = self.target()
        self.read(f"hit({z},10)")
        boosted = self.read(f"{z}.getHealth()")
        self.read(f"hit({z},10)")
        normal = boosted - self.read(f"{z}.getHealth()")
        if 1000 - boosted <= normal:
            raise AssertionError(f"First hit {1000-boosted}, second hit {normal}")
        self.read("runtime.addCharge(p,type,type.charge),true")
        self.key(True)
        self.until('effects.has(p,"aurora") && p.getAbsorptionAmount()>=p.getMaxHealth()*0.3')

    def star_timing(self):
        self.setup("EVERNIGHT_STAR")
        z = self.target()
        self.host.client('key("skill",true)')
        try:
            self.ticks(5)
            self.until(f"{z}.getHealth()===1000 && cd()===0")
        finally:
            self.host.client('key("skill",false)')
        self.until(f'{z}.getHealth()<1000 && {z}.getHealth()>960 && effects.has(p,"return_star")')

    def null_execute(self):
        self.setup("NULL")
        z = self.target(2, 50)
        self.read("runtime.addCharge(p,type,type.charge),true")
        self.key(True)
        self.until(f"(!{z} || !{z}.isAlive()) && charge()===0")

    def dragon_guard(self):
        self.setup("DRAGONSPINE_BREAKER")
        z = self.target()
        self.read('p.setGameMode(cls("net.minecraft.world.level.GameType").SURVIVAL),p.setHealth(20),true')
        self.ticks(22)
        hurt = f'p.hurt(p.damageSources().mobAttack({z}),6)'
        self.read(hurt)
        self.until('p.getHealth()===20 && nativeLevel(p,"speed")>=0')
        self.ticks(21)
        self.read(hurt)
        self.until("p.getHealth()<20")

    def no_targets(self):
        self.setup("ANTARES")
        self.key()
        self.until("cd()===0")
        self.setup("EVERNIGHT_STAR")
        self.read("runtime.addCharge(p,type,type.charge),true")
        self.key(True)
        self.ticks(6)
        self.until("charge()===type.charge")
        self.target(4)
        self.key(True)
        self.until("charge()===0")

    def lifecycle(self):
        self.setup("NULL")
        self.read("runtime.addCharge(p,type,123),true")
        command = 'server.getCommands().performPrefixedCommand(server.createCommandSourceStack(),'
        for dimension in ("the_nether", "overworld"):
            self.read(command + json.dumps(f"execute in minecraft:{dimension} run tp ArmoryTester 0 80 0") + "),true")
            self.until(f'String(p.level().dimension().location())==="minecraft:{dimension}" && charge()===123')
        self.read('p.connection.teleport(0,-60,0,0,0),p.setGameMode(cls("net.minecraft.world.level.GameType").SURVIVAL),true')
        wait(lambda: self.host.client('mc.screen===null && mc.player.onGround() && !mc.player.isCreative()'))
        self.ticks(65)
        self.read(command + '"kill ArmoryTester"),true')
        self.until("p.isDeadOrDying() && charge()===0")
        wait(lambda: self.host.client("mc.player.isDeadOrDying()"))
        self.host.client("(mc.player.respawn(),true)")
        self.until("p.isAlive() && charge()===0")

    def grounded_dash(self):
        self.setup("NULL")
        self.host.client('key("skill",true)')
        try:
            camera_z = "mc.gameRenderer.getMainCamera().getPosition().z"
            wait(lambda: self.host.client(f"mc.player.getZ()>15 && {camera_z}>0 && {camera_z}<15"))
            wait(lambda: self.host.client(f"Math.abs({camera_z}-mc.player.getZ())<0.01"))
        finally:
            self.host.client('key("skill",false)')
        self.ticks(2)

        self.setup("NULL")
        target = self.target(8)
        self.read("p.connection.teleport(p.getX(),p.getY(),p.getZ(),0,25),true")
        wait(lambda: self.host.client("mc.player.getXRot()===25 && mc.player.onGround()"))
        self.key()
        self.until(f"p.getZ()>7 && p.getZ()<8 && {target}.getHealth()<1000")
        wait(lambda: self.host.client("mc.player.getZ()>7 && mc.player.getZ()<8"))

        self.setup("NULL")
        target = self.target(8)
        self.read('level.setBlockAndUpdate(p.blockPosition().offset(0,0,3),'
                  'cls("net.minecraft.world.level.block.Blocks").STONE.defaultBlockState())')
        self.key()
        self.until("cd()>0")
        self.ticks(4)
        self.until(f"p.getZ()>2 && p.getZ()<3 && {target}.getHealth()===1000")

    def frost_fall(self):
        self.setup("CYANFROST_VIOLETVOLT")
        self.read('p.setGameMode(cls("net.minecraft.world.level.GameType").SURVIVAL),p.setHealth(20),true')
        self.key(True)  # Below the ultimate threshold, V opens the dash window.
        self.until('effects.has(p,"fall_guard") && p.getZ()>4 && cd()===0')
        self.ticks(42)
        self.until("cd()>0")
        self.read("p.hurt(p.damageSources().fall(),10)")
        self.until("p.getHealth()===20")
        self.ticks(21)
        self.read("p.hurt(p.damageSources().fall(),10)")
        self.until("p.getHealth()<20")

    def dragon_stacks(self):
        self.setup("DRAGONSPINE_BREAKER")
        z = self.target()
        self.read("runtime.addCharge(p,type,type.charge),true")
        self.key(True)
        self.until('effects.level(p,"dragon_blessing")===1')
        for _ in range(5):
            self.read(f"hit({z},1)")
        self.until('effects.level(p,"dragon_pressure")===5 && effects.level(p,"dragon_blessing")===5')

    def star_chain(self):
        self.setup("EVERNIGHT_STAR")
        first, second = self.target(3), self.target(8)
        self.read("runtime.addCharge(p,type,type.charge),true")
        self.key(True)
        self.until(f'{first}.getHealth()===992 && {second}.getHealth()===992 && effects.has(p,"return_star")')
        self.key(hold=22)
        self.until(f"{first}.getHealth() <= 939 && {second}.getHealth() <= 939")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    (ROOT / "build").mkdir(exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="gameplay-", dir=ROOT / "build"))
    results = []
    def case(name, test):
        try:
            test()
            result = {"case": name, "passed": True}
        except Exception as error:
            result = {"case": name, "passed": False, "error": repr(error)}
            try:
                result["player"] = suite.read("({health:p.getHealth(), alive:p.isAlive(), charge:charge(),"
                                            "cooldown:cd(), held:String(p.getMainHandItem()),"
                                            "dimension:String(p.level().dimension().location())})")
            except (OSError, RuntimeError, ValueError):
                pass
        results.append(result)
        print(result, flush=True)
        (folder / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")

    print(folder, flush=True)
    with ExitStack() as stack:
        host = stack.enter_context(launch(folder / "host", "ArmoryTester", args.offline))
        host.eval((JS / "create-world.js").read_text())
        wait(lambda: host.client("mc.player !== null && mc.screen === null"), seconds=90)
        suite = Suite(host)
        suite.read('server.getCommands().performPrefixedCommand(server.createCommandSourceStack(),"gamerule doMobSpawning false"),true')
        def baseline():
            subprocess.run([sys.executable, str(ROOT / "scripts/verify-gameplay.py")], check=True,
                           env={**os.environ, "AUTOJS_PORT": str(host.port), "AUTOJS_TOKEN": host.token})
        case("original attributes, ability grants and executions", baseline)
        for weapon in WEAPONS:
            for ultimate in (False, True):
                case(weapon + (" V" if ultimate else " R"), lambda: suite.presses(weapon, ultimate))
        for name in ("natural_charge", "daylight", "offhand", "melee", "black_flame", "moon_growth",
                     "dragon_hunt", "apple_food", "apple_survival", "frost", "star_timing", "null_execute",
                     "dragon_guard", "no_targets", "grounded_dash", "frost_fall", "dragon_stacks", "star_chain", "lifecycle"):
            case(name, getattr(suite, name))
        def multiplayer():
            port = free_port()
            suite.read(f'server.setUsesAuthentication(false),server.getConnection().startTcpServerListener(cls("java.net.InetAddress").getByName("127.0.0.1"),{port}),true')
            ally = stack.enter_context(launch(folder / "ally", "ArmoryAlly", args.offline))
            ally.client(f"connect({port})")
            wait(lambda: ally.client("mc.player!==null"), seconds=60)
            suite.party()
        case("two connected players: friendly field and allied ultimate charge", multiplayer)
    passed = sum(result["passed"] for result in results)
    print(f"{passed}/{len(results)} groups passed. Report: {folder / 'results.json'}", flush=True)
    return int(passed != len(results))


if __name__ == "__main__":
    sys.exit(main())
