// Evaluated on the integrated server. Each scenario gets its own arena.
function cls(name) { return Java.loadClass(name); }
function arm(name) { return cls("com.hantokei.chronos_armory." + name); }
function ability(name) { return cls("io.github.fatalitaya.combatnexus.combat.ability.api." + name); }
var server = AutoJS.server();
var p = server.getPlayerList().getPlayerByName("ArmoryTester");
var level = server.overworld();
var worldPath = server.getWorldPath(cls("net.minecraft.world.level.storage.LevelResource").ROOT);
if (String(worldPath.normalize().getFileName()) !== "ChronosValidation" || !server.isSameThread()) {
    throw new Error("Wrong world or thread");
}
var combat = arm("ArmoryCombat"), runtime = arm("ArmoryRuntime"), effects = arm("ArmoryEffects");
var attr = cls("net.minecraft.world.entity.ai.attributes.Attributes");
var slot = cls("net.minecraft.world.entity.EquipmentSlot");
var Stack = cls("net.minecraft.world.item.ItemStack"), UUID = cls("java.util.UUID");
var CombatOperation = cls("io.github.fatalitaya.combatnexus.combat.api.transaction.CombatOperation");
var skillSlot = new (ability("AbilityCooldownSlot$Skill"))(combat.id(weapon.toLowerCase() + "/skill"));
var type = arm("Weapon").valueOf(weapon);
function equip(player, hand, name) {
    player.setItemSlot(hand, name ? new Stack(arm("ArmoryItems")[name].get()) : Stack.EMPTY);
}
function prepare(index) {
    p.stopFallFlying();
    p.removeAllEffects();
    ["aurora", "dragon_blessing", "dragon_pressure", "return_star", "fall_guard", "formless"].forEach(function (id) {
        effects.remove(p, id);
    });
    p.setGameMode(cls("net.minecraft.world.level.GameType").CREATIVE);
    level.setDayTime(18000);
    p.connection.teleport(24 * index, -60, 0, 0, 0);
    equip(p, slot.OFFHAND, null);
    equip(p, slot.MAINHAND, weapon);
    runtime.addCharge(p, type, -type.charge);
    var command = new (ability("AbilityCooldownCommand"))(combat.world(p).issue(CombatOperation.ABILITY), p.getUUID(), combat.source(p, "test"),
        skillSlot, ability("AbilityCooldownCommand$Operation").CLEAR, 0);
    combat.world(p).abilities().cooldown(command);
    return true;
}
function spawn(distance, health, offset) {
    var z = cls("net.minecraft.world.entity.EntityType").HUSK.create(level);
    z.setPos(p.getX() + (offset || 0), -60, p.getZ() + distance);
    z.setNoAi(true);
    z.setPersistenceRequired();
    z.getAttribute(attr.ARMOR).setBaseValue(0);
    z.getAttribute(attr.MAX_HEALTH).setBaseValue(health);
    z.setHealth(health);
    level.addFreshEntity(z);
    return String(z.getUUID());
}
function entity(id) { return level.getEntity(UUID.fromString(id)); }
function charge() { return runtime.charge(p, type); }
function cd() { return combat.world(p).abilities().cooldown(p.getUUID(), skillSlot).remaining(); }
function grants() {
    return combat.world(p).abilities().grants(p.getUUID()).stream().filter(function (g) {
        return String(g.ability()).startsWith("chronos_armory:" + weapon.toLowerCase() + "/") &&
            g.source().instance().equals(combat.instance(combat.active(p)));
    }).count();
}
function team(ally) {
    var board = server.getScoreboard();
    var group = board.getPlayerTeam("armory_test") || board.addPlayerTeam("armory_test");
    board.addPlayerToTeam(p.getScoreboardName(), group);
    board.addPlayerToTeam(ally.getScoreboardName(), group);
    ally.connection.teleport(p.getX() + 2, -60, p.getZ(), 0, 0);
    equip(ally, slot.MAINHAND, "CYANFROST_VIOLETVOLT");
    runtime.addCharge(ally, arm("Weapon").CYANFROST_VIOLETVOLT, -600);
    return true;
}
function hit(t, amount) {
    combat.damage(p, t, type, "test_hit", amount, "physical", null);
    return true;
}
function growth() {
    var component = cls("net.minecraft.core.component.DataComponents").CUSTOM_DATA;
    return p.getMainHandItem().get(component).copyTag().getDouble("chronos_growth");
}
function hunt(n) {
    for (var i = 0; i < n; i++) {
        var mob = entity(spawn(2, 30));
        mob.setHealth(1);
        hit(mob, 10);
        if (mob.isAlive()) throw new Error("Expected a qualifying kill");
        mob.discard();
    }
    return growth();
}
function nativeLevel(t, id) {
    var all = combat.world(p).effects().snapshot(t.getUUID());
    return all.stream().filter(function (effect) {
        return String(effect.definition()) === "minecraft:" + id;
    }).mapToInt(function (effect) {return effect.level();}).max().orElse(-1);
}
function eatApple() {
    equip(p, slot.OFFHAND, null);
    p.setItemSlot(slot.OFFHAND, new Stack(cls("net.minecraft.world.item.Items").APPLE));
    p.getFoodData().setFoodLevel(12);
    p.startUsingItem(cls("net.minecraft.world.InteractionHand").OFF_HAND);
    return true;
}

// Observations are polled across game ticks while delayed hits and projectiles finish.
function skillOutcome(target, ultimate) {
    switch (weapon) {
        case "NULL":
            return target.getHealth() < (ultimate ? 900 : 985);
        case "ANTARES":
            return ultimate ? effects.has(target, "dissolve") && target.getHealth() < 900
                : effects.has(target, "rewind_slow");
        case "MOON_MARROW":
            return ultimate ? target.getHealth() < 1000 && nativeLevel(p, "strength") >= 0
                : p.getY() > -40 && p.isFallFlying() && charge() === 200;
        case "DRAGONSPINE_BREAKER":
            return ultimate ? effects.has(p, "dragon_pressure") && effects.has(p, "dragon_blessing")
                : effects.level(target, "armor_break") === 4;
        case "BIG_APPLE":
            return ultimate ? effects.level(target, "armor_break") === 2 && target.getHealth() <= 961
                : effects.has(p, "core_guard") && nativeLevel(target, "slowness") >= 0;
        case "EVERNIGHT_STAR":
            return target.getHealth() <= (ultimate ? 992 : 956) && effects.has(p, "return_star");
        case "CYANFROST_VIOLETVOLT":
            return ultimate ? effects.has(p, "aurora")
                : effects.level(target, "vulnerable") === 2 && effects.has(p, "fall_guard");
        default:
            throw new Error("Missing gameplay expectation for " + weapon);
    }
}
